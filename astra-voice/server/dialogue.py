"""KYC confirmation call as a small state machine.

Flow: privacy notice + consent -> "is anyone helping you?" -> date of birth
(-> PAN last 4 on mismatch) -> SMS call-code read-back -> read back name ->
read back address (-> capture + repeat back corrections) -> closing.

Why the SMS code: date of birth and PAN last 4 are known to family members, so
knowledge alone is weak. Reading back a one-time code sent to the registered
mobile proves the person on the call holds the customer's phone.

Error handling on every step:
  * unclear / irrelevant answer -> rephrase more simply (1st), yes/no or example
    options (2nd), hand off to a human (3rd)
  * silence -> "couldn't hear you" (1st), end and mark No answer (2nd)
  * "talk to a person" in any language -> immediate handoff
  * "stop" in any language -> end immediately (customer can stop any time)
  * "call me later" / "I'm busy" -> end and schedule a callback
  * "slowly please" -> slower speech for the rest of the call
  * reply in another language, or "speak in Hindi" -> switch language
  * numbers, dates, digits and corrections are always repeated back

Natural turn-taking (barge-in, side conversations, resume):
  * every utterance is a list of sentence-sized clauses; the last one spoken is
    kept in state["last_say"]. If the customer talks over Astra, the client
    stops speaking at once and sends `interrupted_at` = the clause it was on.
  * noise (VAD fired, nothing said) or a backchannel ("mm-hmm", "okay") while
    Astra is speaking -> carry on from the start of the cut clause
  * a side remark ("wait", "who are you?", "will you call me tomorrow?") ->
    push the paused KYC utterance + cut point on a digression stack, answer it,
    and keep answering side remarks for as many turns as needed.
  * after answering a side QUESTION (fraud? why? who? what?) Astra adds a short
    "to pick up where I left off" bridge and asks the paused question again,
    from the clause where it was cut, so the customer's next words answer it.
    Only "wait / hold on" gets "Shall we continue?", and there only an explicit
    yes / "go on" resumes. Complete clauses only, so every statement the
    customer hears is whole (audit trail).
  * consent can't be given by talking over the privacy notice: "yes" before
    the consent question is a backchannel, and the notice is finished first.
  * a yes/no answers the paused KYC question only when that question was the
    last thing Astra asked (never after "Shall we continue?" or a callback
    offer), and a bare "okay" there just acknowledges the side answer. A date
    or 4 digits always answers the paused date / PAN / code question.

`start()` and `handle()` are pure apart from the optional `otp_sender`, which
the server passes in to send the SMS. Tests pass a fake.
"""

import hashlib
import hmac
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Callable

from . import brain, guardrails, nlu
from . import langs as _langs
from .prompts import LANGS, free, from_clauses, join, line

STATUS_IN_PROGRESS = "In progress"
STATUS_COMPLETED = "Completed"
STATUS_NEEDS_HUMAN = "Needs human"
STATUS_NO_ANSWER = "No answer"
STATUS_REFUSED = "Refused"
STATUS_CALLBACK = "Callback requested"
STATUS_DIAL_FAILED = "Dial failed"   # the phone provider refused to place the call; the reason is in ended_reason

YES_NO_STEPS = {"consent", "helper_check", "confirm_name", "confirm_address", "confirm_correction"}
LOW_CONFIDENCE = 0.4
MAX_FAILS = 3
MAX_REPEATS = 3          # "say that again?" requests before they count as unclear
MAX_TEXT = 500           # ignore anything beyond this many characters of one answer
OTP_TTL_SECONDS = 300
OTP_MAX_TRIES = 2
ASTRA_ID_MAX_TRIES = 2
MAX_SIDE_TURNS = 6       # side-conversation turns before Astra gently offers choices (the call stays open)
MAX_SILENCES = 3         # a dead line: "couldn't hear you", "are you still there?", then end
FALSE_BARGE_LIMIT = 3    # noise-only interruptions in a row before barge-in is switched off
TOPICS = ("which_details", "why_kyc", "if_not_done", "cost", "number_source", "branch", "data_safety",
          "sms_code", "how_are_you", "thanks", "time")
SIDE_ANSWERS = {"identity": "side_identity", "future_call": "side_future_call", "purpose": "side_purpose",
                "how_long": "side_how_long", "wait": "side_wait", **{t: f"kb_{t}" for t in TOPICS}}
EMPATHY = {"angry", "worried", "confused", "busy"}   # "sad" changes the plan instead (offer to call back)
CHECKINS = ("continue_check", "continue_check_2", "continue_check_3")
# preface lines that are not replayed when resuming an interrupted utterance
_PREFACES = {"resume_bridge", "lang_switched", "slower_ok", "finish_notice_first", "unclear", "sorry_hear",
             "still_there", "options_offer", "take_your_time", "resume_declined", "_free"}


def _resumable(key: str) -> bool:
    """Is this line part of the KYC utterance itself (replayed on resume), not a preface or side remark?"""
    return key not in _PREFACES and not key.startswith(("emp_", "kb_", "side_", "continue_check"))

# otp_sender(state) -> bool. It must set state["otp_hash"] (see otp_hash()) and
# state["otp_expires"], and return False if the SMS could not be sent.
OtpSender = Callable[[dict], bool]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def otp_hash(call_salt: str, code: str) -> str:
    return hashlib.sha256(f"{call_salt}:{code}".encode()).hexdigest()


def otp_expiry() -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=OTP_TTL_SECONDS)).isoformat(timespec="seconds")


def new_state(lang: str) -> dict:
    return {
        "step": "consent",
        "lang": lang if lang in LANGS else "en",
        "fails": 0,
        "silences": 0,
        "corr_tries": 0,
        "repeats": 0,
        "pending_field": None,
        "pending_value": None,
        "consent_at": None,
        "verification": "not reached",
        "dob_heard": None,
        "pan_heard": None,
        "otp": {"status": "not reached", "tries": 0},
        "assisted": None,          # {"helper": "son"|"unspecified", "at": ...} when someone is helping
        "slow": False,
        "callback": False,
        "fields": {"name": "not reached", "address": "not reached"},
        "corrections": [],
        "redactions": [],
        "status": STATUS_IN_PROGRESS,
        "ended": False,
        "ended_reason": None,
        **_turn_taking_defaults(),
    }


def _turn_taking_defaults() -> dict:
    return {
        "last_say": None,          # what Astra last said, as clauses (see prompts.line)
        "digression": {"active": False, "stack": [], "awaiting": None, "turns": 0, "unclear": 0, "last_side": None},
        "barge_ins": 0,            # times the customer talked over Astra
        "false_barge_ins": 0,      # consecutive interruptions that turned out to be noise
        "barge_in_ok": True,       # client may keep listening while Astra speaks
        "side_turns_total": 0,
        "turn_kind": "kyc",        # kyc | digression | backchannel | noise  (for the record)
        "checkins": 0,             # "shall we continue?" asked so far (phrasing varies)
        "mood": None,              # how the customer sounded last: angry | worried | confused | busy | sad
        "moods": [],               # mood timeline for staff
        "last_empathy": None,
        "model_turns": 0,          # turns answered by the conversation model
        "history": [],             # last few turns, redacted, for the conversation model only
    }


log = logging.getLogger("astra")
MAX_GUARD_NOTES = 20


def model_reply_allowed(state: dict, data: dict, form: bool = False) -> bool:
    """The output guardrail on a conversation-model reply (guardrails.py). A blocked reply is never spoken: the
    caller hears the offline answer instead, and the call record keeps which checks stopped it (never its text)."""
    reasons = guardrails.check_reply(data, state.get("lang", "en"), form=form)
    if not reasons:
        return True
    notes = state.setdefault("guardrail_blocks", [])
    notes.append({"step": state.get("step"), "reasons": reasons})
    del notes[:-MAX_GUARD_NOTES]
    log.warning("Conversation model reply blocked by the guardrail (%s) at step %s; offline answer used",
                ", ".join(reasons), state.get("step"))
    return False


# Branch-issued Astra ID: a 4-digit number the bank gives the customer in person (slip / passbook stamp), never by
# SMS. "mismatch": asked only when the birth date does not match; "always": asked after every identity match too.
ASTRA_ID_MODES = ("off", "mismatch", "always")
# Steps where the customer speaks a secret code: no model, no mood reading, no side-conversation shortcuts.
CODE_STEPS = ("otp", "astra_id")
_NO_ASTRA_ID = re.compile(r"\b(don'?t|do not|dont|didn'?t|never)\s+(have|got|get|know|remember)|\b(lost|forgot|forgotten|"
                          r"not with me|no slip|no id)\b|नहीं (है|मिली|मिला|पता)|ಗೊತ್ತಿಲ್ಲ|ಇಲ್ಲ|தெரியாது|இல்லை|తెలియదు|లేదు",
                          re.IGNORECASE)


def _cfg(business) -> dict:
    """`business` may be a plain name (tests, old callers) or a config dict."""
    if isinstance(business, dict):
        return {"name": business.get("name", "Astra Finance"), "retention": business.get("retention_days", 180),
                "grievance": business.get("grievance", "the number in our SMS"),
                "otp": business.get("otp", True), "helper_check": business.get("helper_check", True),
                "astra_id": business.get("astra_id", "off") if business.get("astra_id") in ASTRA_ID_MODES else "off"}
    return {"name": business, "retention": 180, "grievance": "the number in our SMS", "otp": True, "helper_check": True,
            "astra_id": "off"}


class Call:
    """Wraps a state dict plus the customer record for one turn of processing."""

    def __init__(self, state: dict, customer: dict, business, otp_sender: OtpSender | None = None,
                 model=None):
        self.model = model          # optional conversation model (llm.ClaudeBrain); None = offline only
        self._mood = None
        self._model_used = False
        self.s = state
        self.c = customer
        self.cfg = _cfg(business)
        self.business = self.cfg["name"]
        self.otp_sender = otp_sender
        # older stored states
        self.s.setdefault("otp", {"status": "not reached", "tries": 0})
        for k, v in (("assisted", None), ("slow", False), ("callback", False), ("redactions", []), ("repeats", 0)):
            self.s.setdefault(k, v)
        for k, v in _turn_taking_defaults().items():
            self.s.setdefault(k, v)

    # ------------------------------------------------------------ helpers
    def L(self, key: str, **kw) -> dict:
        return line(key, self.s["lang"], name=self.c["name"], business=self.business,
                    retention=self.cfg["retention"], grievance=self.cfg["grievance"], **kw)

    def ask(self) -> dict:
        step = self.s["step"]
        simple = {"consent": "consent_ask", "helper_check": "helper_ask", "dob": "dob_ask", "pan": "pan_ask",
                  "otp": "otp_rephrase", "astra_id": "astra_id_ask", "capture_name": "ask_correct_name", "capture_address": "ask_correct_address"}
        if step in simple:
            return self.L(simple[step])
        if step == "confirm_name":
            return self.L("confirm_name", value=self.c["name"])
        if step == "confirm_address":
            return self.L("confirm_address", value=self.c["address"])
        if step == "confirm_correction":
            return self.L("correction_repeat", value=self.s["pending_value"])
        return self.L("thanks")

    def goto(self, step: str) -> None:
        self.s["step"] = step
        self.s["fails"] = 0

    def end(self, status: str, utterance: dict, reason: str) -> dict:
        self.s.update(status=status, ended=True, ended_reason=reason, step="ended")
        return utterance

    def unclear(self) -> dict:
        self.s["fails"] += 1
        fails, step = self.s["fails"], self.s["step"]
        if fails >= MAX_FAILS:
            # Never hang up on someone who is still talking: offer them a choice instead.
            self.s["fails"] = 0
            return self._digress("options", None)[0]
        if fails == 1:
            simpler = {"consent": "consent_ask", "dob": "dob_rephrase", "pan": "pan_rephrase", "otp": "otp_rephrase",
                       "astra_id": "astra_id_rephrase"}
            if step in simpler:
                return join(self.L("unclear"), self.L(simpler[step]))
            if step in YES_NO_STEPS:
                # "Please say yes or no" is said once, with consent; after that only on retries like this one
                return join(self.L("unclear"), self.ask(), self.L("yesno_only"))
            return join(self.L("unclear"), self.ask())
        # second failure: offer closed options
        if step in YES_NO_STEPS:
            return join(self.ask(), self.L("yesno_only"))
        if step == "dob":
            return self.L("dob_options")
        if step in ("pan", "otp", "astra_id"):
            return {"pan": self.L("pan_options"), "otp": self.L("otp_rephrase")}.get(step) or self.L("astra_id_rephrase")
        return join(self.L("unclear"), self.ask())

    # ------------------------------------------------------------ steps
    def on_consent(self, text: str) -> tuple[dict, str]:
        yn = nlu.yes_no(text)
        if yn == "yes":
            self.s["consent_at"] = _now()
            # tell the customer the shape of the call before the first check
            if self.cfg["helper_check"]:
                self.goto("helper_check")
                return join(self.L("thanks"), self.L("progress_start"), self.L("helper_ask")), "Consent given"
            self.goto("dob")
            return join(self.L("thanks"), self.L("progress_start"), self.L("dob_ask")), "Consent given"
        if yn == "no":
            return self.end(STATUS_REFUSED, self.L("refused"), "Customer declined consent"), "Consent refused"
        return self.unclear(), "Unclear"

    def on_helper(self, text: str) -> tuple[dict, str]:
        relation = nlu.helper_relation(text)
        yn = nlu.yes_no(text)
        if (yn == "no" or nlu.says_alone(text)) and not relation:
            self.goto("dob")
            return self.L("dob_ask"), "No helper on the call"
        if yn == "yes" or relation:
            self.s["assisted"] = {"helper": relation or "unspecified", "at": _now()}
            self.goto("dob")
            return join(self.L("helper_noted"), self.L("dob_ask")), f"Assisted call (helper: {relation or 'unspecified'})"
        return self.unclear(), "Unclear"

    def _has_astra_id(self) -> bool:
        return self.cfg["astra_id"] != "off" and len(nlu.digit_string(self.c.get("astra_id") or "")) == 4

    def _identity_passed(self, said: dict, how: str, lead: dict | None = None) -> tuple[dict, str]:
        """DOB or PAN matched. Next: Astra ID if the bank asks for it on every call, then the SMS call code if
        enabled, else name read-back. `lead` replaces the plain "that matches" line."""
        lead = lead or self.L("match")
        check = self.s.get("astra_id_check") or {}
        if self.cfg["astra_id"] == "always" and check.get("status") != "matched":
            if self._has_astra_id():
                self.s["astra_id_check"] = {"why": "assurance", "tries": 0, "status": "asked", "how": how}
                self.goto("astra_id")
                return join(said, lead, self.L("astra_id_ask_extra")), "Astra ID asked (extra assurance)"
            how += "; no Astra ID on record"
        self.s["verification"] = f"Passed ({how})"
        if self.cfg["otp"]:
            sent = False
            if self.otp_sender:
                try:
                    sent = bool(self.otp_sender(self.s))
                except Exception:  # an SMS outage must never crash the call
                    sent = False
            if sent:
                self.s["otp"].update(status="sent", tries=0)
                self.goto("otp")
                return join(said, lead, self.L("otp_ask")), "SMS call code sent"
            if self.s.pop("otp_limited", False):
                # too many codes for this person lately: fail closed, never complete the call without the code
                self.s["otp"]["status"] = "not sent (limit reached)"
                self.s["verification"] += "; SMS code limit reached"
                return self.end(STATUS_NEEDS_HUMAN, join(said, self.L("verify_failed")),
                                "SMS code limit reached for this person"), "SMS code limit reached: handed to staff"
            self.s["otp"]["status"] = "not sent (SMS unavailable)"
            self.s["verification"] += "; SMS code not sent, staff to double-check"
            self.goto("confirm_name")
            self.s["fields"]["name"] = "pending"
            return join(said, lead, self.L("otp_unavailable"), self.ask()), "SMS code could not be sent"
        self.goto("confirm_name")
        self.s["fields"]["name"] = "pending"
        return join(said, lead, self.ask()), "Identity passed"

    def on_dob(self, text: str) -> tuple[dict, str]:
        result, heard = nlu.check_dob(text, self.c["date_of_birth"])
        if result == "unclear" or heard is None:
            return self.unclear(), "Date of birth unclear"
        self.s["dob_heard"] = heard["en"] if isinstance(heard, dict) else heard
        said = self.L("heard", value=heard)
        if result == "match":
            utt, note = self._identity_passed(said, "date of birth")
            return utt, f"DOB heard {self.s['dob_heard']}: match. {note}"
        if self._has_astra_id():
            # a second, offline proof from the branch slip, instead of the PAN digits
            self.s["astra_id_check"] = {"why": "mismatch", "tries": 0, "status": "asked"}
            self.goto("astra_id")
            return (join(said, self.L("no_match"), self.L("astra_id_ask")),
                    f"DOB heard {self.s['dob_heard']}: mismatch; Astra ID asked")
        self.goto("pan")
        return join(said, self.L("no_match"), self.L("pan_ask")), f"DOB heard {self.s['dob_heard']}: mismatch"

    def on_astra_id(self, text: str) -> tuple[dict, str]:
        """The branch-issued Astra ID. The digits are compared in constant time and never stored or read back."""
        check = self.s.setdefault("astra_id_check", {"why": "mismatch", "tries": 0, "status": "asked"})
        digits = nlu.digit_string(text)
        if len(digits) != 4:
            if not digits and (nlu.yes_no(text) == "no" or _NO_ASTRA_ID.search(text)):
                check["status"] = "not given"
                if check["why"] == "mismatch":
                    self.goto("pan")
                    return join(self.L("astra_id_none"), self.L("pan_ask")), "Customer has no Astra ID at hand; PAN asked"
                self.s["verification"] = f"Needs staff ({check.get('how', 'identity')} matched; Astra ID not given)"
                return self.end(STATUS_NEEDS_HUMAN, join(self.L("astra_id_none"), self.L("verify_failed")),
                                "Astra ID not given"), "Customer has no Astra ID at hand: handed to staff"
            return self.unclear(), "Astra ID unclear"
        record = nlu.digit_string(self.c.get("astra_id") or "")
        if len(record) == 4 and hmac.compare_digest(digits.encode(), record.encode()):
            check["status"] = "matched"
            how = ("Astra ID, after DOB mismatch" if check["why"] == "mismatch"
                   else f"{check.get('how', 'identity')} + Astra ID")
            utt, note = self._identity_passed({}, how, lead=self.L("astra_id_ok"))
            return utt, f"Astra ID matched. {note}"
        check["tries"] += 1
        if check["tries"] >= ASTRA_ID_MAX_TRIES:
            check["status"] = "failed"
            self.s["verification"] = "Failed (Astra ID mismatch)"
            return self.end(STATUS_NEEDS_HUMAN, self.L("verify_failed"),
                            "Astra ID wrong twice"), "Astra ID mismatch (final)"
        return self.L("astra_id_wrong"), "Astra ID mismatch"

    def on_pan(self, text: str) -> tuple[dict, str]:
        result, heard = nlu.check_pan_last4(text, self.c["pan_last4"])
        if result == "unclear" or heard is None:
            return self.unclear(), "PAN digits unclear"
        self.s["pan_heard"] = heard
        said = self.L("heard", value=heard)
        if result == "match":
            utt, note = self._identity_passed(said, "PAN last 4, after DOB mismatch")
            return utt, f"PAN heard {heard}: match. {note}"
        self.s["verification"] = "Failed (DOB and PAN mismatch)"
        utt = self.end(STATUS_NEEDS_HUMAN, join(said, self.L("verify_failed")), "Identity check failed twice")
        return utt, f"PAN heard {heard}: mismatch"

    def on_otp(self, text: str) -> tuple[dict, str]:
        digits = nlu.digit_string(text)
        if len(digits) != 4:
            return self.unclear(), "Call code unclear"
        otp = self.s["otp"]
        expired = datetime.fromisoformat(self.s.get("otp_expires", "1970-01-01T00:00:00+00:00")) < datetime.now(timezone.utc)
        good = (not expired and self.s.get("otp_hash")
                and hmac.compare_digest(otp_hash(self.s.get("otp_salt", ""), digits), self.s["otp_hash"]))
        if good:
            otp["status"] = "matched"
            self.s["verification"] += " + SMS code"
            self.s.pop("otp_hash", None)   # single use
            self.goto("confirm_name")
            self.s["fields"]["name"] = "pending"
            return join(self.L("otp_ok"), self.ask()), "SMS call code matched"
        otp["tries"] += 1
        if otp["tries"] >= OTP_MAX_TRIES:
            otp["status"] = "failed"
            self.s["verification"] = "Failed (SMS call code mismatch)"
            self.s.pop("otp_hash", None)
            return self.end(STATUS_NEEDS_HUMAN, join(self.L("otp_wrong"), self.L("verify_failed")),
                            "SMS call code wrong twice"), "SMS call code mismatch (final)"
        return join(self.L("otp_wrong"), self.L("otp_rephrase")), "SMS call code mismatch" + (" (expired)" if expired else "")

    def on_confirm_field(self, field: str, text: str) -> tuple[dict, str]:
        yn = nlu.yes_no(text)
        if yn is None and nlu.same_as_record(text, self.c[field]):
            yn = "yes"  # customer repeated the value on record
        if yn == "yes":
            self.s["fields"][field] = "confirmed"
            return self.next_field(field), f"{field.title()} confirmed"
        if yn == "no":
            content = nlu.correction_content(text)
            if len(content) >= 3:
                return self.propose_correction(field, content), f"{field.title()} correction offered: {content}"
            self.goto(f"capture_{field}")
            return self.ask(), f"{field.title()} marked wrong"
        return self.unclear(), "Unclear"

    def on_capture(self, field: str, text: str) -> tuple[dict, str]:
        content = nlu.correction_content(text)
        if len(content) < 2:
            return self.unclear(), "Correction unclear"
        return self.propose_correction(field, content), f"{field.title()} correction offered: {content}"

    def propose_correction(self, field: str, value: str) -> dict:
        value = nlu.redact(value)[0]   # an Aadhaar or card number said with an address never reaches the record
        self.s["corr_tries"] += 1
        if self.s["corr_tries"] > MAX_FAILS:
            self.s["corr_tries"] = 0
            return self._digress("options", None)[0]
        self.s["pending_field"], self.s["pending_value"] = field, value
        self.goto("confirm_correction")
        return self.ask()

    def on_confirm_correction(self, text: str) -> tuple[dict, str]:
        field = self.s["pending_field"]
        yn = nlu.yes_no(text)
        if yn == "yes":
            self.s["corrections"].append({
                "field": field,
                "old": self.c[field],
                "new": self.s["pending_value"],
                "at": _now(),
                "status": "Flagged for staff review",
            })
            self.s["fields"][field] = "corrected"
            value = self.s["pending_value"]
            self.s.update(pending_field=None, pending_value=None)
            return join(self.L("correction_saved"), self.next_field(field)), f"Correction confirmed: {value}"
        if yn == "no":
            content = nlu.correction_content(text)
            if len(content) >= 3:
                return self.propose_correction(field, content), f"Correction re-stated: {content}"
            self.goto(f"capture_{field}")
            return self.ask(), "Repeat-back rejected"
        return self.unclear(), "Unclear"

    def next_field(self, field: str) -> dict:
        self.s["corr_tries"] = 0
        if field == "name":
            self.goto("confirm_address")
            self.s["fields"]["address"] = "pending"
            return join(self.L("last_one"), self.ask())
        key = "closing_corrections" if self.s["corrections"] else "closing_ok"
        return self.end(STATUS_COMPLETED, self.L(key), "All steps completed")

    # ------------------------------------------------------------ turn-taking helpers
    def remember(self, utt: dict) -> None:
        """Keep what Astra is about to say, clause by clause, so an interruption can resume it."""
        clauses = utt.get("clauses") or []
        src = utt.get("src") or []
        q_from = 0
        if clauses:
            last = clauses[-1]["src"]
            q_from = next(i for i, c in enumerate(clauses) if c["src"] == last)
        self.s["last_say"] = {"clauses": clauses, "src": src, "q_from": q_from, "lang": self.s["lang"]}

    def _cut(self, interrupted_at) -> int | None:
        """Validated index of the clause Astra was speaking when the customer barged in."""
        ls = self.s.get("last_say")
        if interrupted_at is None or not ls or not ls.get("clauses"):
            return None
        try:
            i = int(interrupted_at)
        except (TypeError, ValueError):
            return None
        return i if 0 <= i < len(ls["clauses"]) else None

    def _q_from(self) -> int:
        return (self.s.get("last_say") or {}).get("q_from", 0)

    def _frame(self, cut: int | None) -> dict:
        """Snapshot of the paused KYC utterance, for the digression stack."""
        ls = self.s.get("last_say")
        if not ls or not ls.get("clauses"):
            self.remember(self.ask())
            ls = self.s["last_say"]
        return {"step": self.s["step"], "clauses": ls["clauses"], "src": ls["src"], "lang": ls["lang"],
                "q_from": ls["q_from"], "cut": ls["q_from"] if cut is None else cut}

    def _replay(self, frame: dict) -> dict:
        """The paused utterance from the start of the cut clause (regenerated if the language changed)."""
        clauses, cut = frame["clauses"], min(frame["cut"], len(frame["clauses"]) - 1)
        if frame["lang"] == self.s["lang"]:
            rest = [c for c in clauses[cut:] if _resumable(frame["src"][c["src"]]["key"])]
            if rest:
                return from_clauses(rest, frame["src"])
        else:
            lines = [x for x in frame["src"][clauses[cut]["src"]:] if _resumable(x["key"])]
            if lines:
                return join(*[self.L(x["key"], value=x["value"]) for x in lines])
        return self.ask()

    def _again(self, cut: int | None) -> dict:
        """Say it again: from the interrupted clause if Astra was cut off, else the current question."""
        if cut is None:
            return self.ask()
        return self._replay(self._frame(cut))

    def _is_answer(self, text: str, side: str | None) -> bool:
        """Does this text answer the KYC question that is currently pending?"""
        step = self.s["step"]
        specific = side not in (None, "question")
        if step in YES_NO_STEPS:
            if specific:
                return False  # "yes, but who are you?" is never taken as consent / confirmation
            if nlu.yes_no(text):
                return True
            return step in ("confirm_name", "confirm_address") and nlu.same_as_record(text, self.c[step.split("_")[1]])
        if step == "dob":
            return nlu.check_dob(text, self.c["date_of_birth"])[0] != "unclear"
        if step == "pan":
            return nlu.check_pan_last4(text, self.c["pan_last4"])[0] != "unclear"
        if step in CODE_STEPS:
            return len(nlu.digit_string(text)) == 4
        return step.startswith("capture_")

    def _checkin(self) -> dict:
        """'Shall we continue?' in a different phrasing each time, like a person would."""
        n = self.s["checkins"]
        self.s["checkins"] = n + 1
        return self.L(CHECKINS[n % len(CHECKINS)])

    def _side_reply(self, side: str) -> dict:
        d = self.s["digression"]
        d["last_side"] = side
        if side == "options":
            d["awaiting"] = "options"
            return self.L("options_offer")
        if side == "sad":
            d["awaiting"] = "callback_offer"
            return self.L("emp_sad")
        if side == "wait":
            # "wait / hold on": the customer is busy with something else; only they say when to go on.
            d["awaiting"] = "resume"
            return self.L("side_wait")
        if side == "question":
            return self._answer_then_replay(self.L("kb_unknown"))
        if side in TOPICS:
            value = brain.now_ist() if side == "time" else ""
            return self._answer_then_replay(self.L(f"kb_{side}", value=value))
        return self._answer_then_replay(self.L(SIDE_ANSWERS[side]))

    def _answer_then_replay(self, answer: dict) -> dict:
        """A side question (fraud? why? who? what?) is answered, then the paused KYC question is asked again
        straight away, with a short bridge. No "Shall we continue?": the customer's next words answer it."""
        d = self.s["digression"]
        d["awaiting"] = "answer"
        frame = d["stack"][-1] if d["stack"] else self._frame(None)
        replay = self._replay(frame)
        # The rest of the paused utterance has now been heard in full: from here on only the question is repeated.
        frame["cut"] = max(frame["cut"], frame["q_from"])
        return join(answer, self.L("resume_bridge"), replay)

    def _answers_paused(self, text: str, side: str | None, frame: dict | None) -> bool:
        """Did the customer just answer the paused KYC question (so the side conversation is over)?"""
        if not frame or frame["step"] != self.s["step"]:
            return False
        step = frame["step"]
        if step in ("dob", "pan") + CODE_STEPS:
            # a date / 4 digits can only be the answer, whatever Astra asked last (even a callback offer)
            return side in (None, "question") and self._is_answer(text, None)
        if step in YES_NO_STEPS:
            # a yes / no only answers the KYC question if that question was the last thing Astra asked;
            # after "Shall we continue?" or "call you back later?" it answers that instead
            return (self.s["digression"]["awaiting"] == "answer" and side is None
                    and not nlu.is_acknowledgement(text) and self._is_answer(text, None))
        return False

    def _digress(self, side: str, cut: int | None) -> tuple[dict, str]:
        """Pause the KYC flow and answer a side remark."""
        d = self.s["digression"]
        frame = self._frame(cut)
        if not d["active"]:
            d["stack"] = (d["stack"] + [frame])[-3:]
        d.update(active=True, turns=1, unclear=0)
        self.s["side_turns_total"] += 1
        self.s["turn_kind"] = "digression"
        where = f" (Astra paused at sentence {frame['cut'] + 1} of {len(frame['clauses'])})"
        return self._side_reply(side), f"Side conversation started: {side}{where}"

    def _resume(self) -> dict:
        d = self.s["digression"]
        frame = d["stack"].pop() if d["stack"] else self._frame(None)
        if not d["stack"]:
            d.update(active=False, awaiting=None, turns=0, unclear=0, last_side=None)
        if frame["step"] != self.s["step"] and not self.s["ended"]:
            self.s["step"] = frame["step"]
        self.s["fails"] = 0
        return join(self.L("resume_bridge"), self._replay(frame))

    # ------------------------------------------------------------ conversation model (optional)
    def _ask_model(self, text: str, mode: str) -> dict | None:
        """Let the conversation model handle an off-script turn. Never during the SMS code step."""
        if not self.model or self.s["step"] in CODE_STEPS:
            return None
        ls = self.s.get("last_say") or {}
        pending = " ".join(c.get("en", "") for c in (ls.get("clauses") or [])[ls.get("q_from", 0):])
        try:
            data = self.model.converse({
                "lang": self.s["lang"], "mode": mode, "step": self.s["step"], "pending_question": pending,
                "history": self.s["history"], "said": text, "mood": self.s["mood"], "now": brain.now_ist(),
            })
        except Exception:   # the model is a nice-to-have; the call carries on without it
            data = None
        if not data or not model_reply_allowed(self.s, data):
            self.s["model_fallbacks"] = self.s.get("model_fallbacks", 0) + 1   # for the issue archive
            return None
        if data:
            self.s["model_turns"] += 1
            if data.get("mood") in ("angry", "worried", "confused", "busy", "sad"):
                self._note_mood(data["mood"])
            self._model_used = True
        return data

    def _apply_model(self, data: dict, cut: int | None) -> tuple[dict, str] | None:
        """Act on the model's reading of the turn. None = treat it as a KYC answer."""
        s, d = self.s, self.s["digression"]
        intent = data["intent"]
        if intent == "kyc_answer":
            return None
        if intent == "stop":
            return self.end(STATUS_REFUSED, self.L("stopped"), "Customer stopped the call"), "Customer asked to end the call (model)"
        if intent == "human":
            return self.end(STATUS_NEEDS_HUMAN, self.L("handoff"), "Customer asked for a person"), "Asked for a human (model)"
        if intent == "callback":
            s["callback"] = True
            return self.end(STATUS_CALLBACK, self.L("callback_ok"), "Customer asked to be called later"), "Asked for a callback (model)"
        if intent == "continue":
            if d["active"]:
                return self._resume(), "Customer asked to continue; resumed where Astra stopped (model)"
            return self._again(cut), "Customer asked to carry on (model)"
        reply = free(data["reply"], data.get("reply_roman") or None, data.get("reply_en") or None)
        if not d["active"]:
            frame = self._frame(cut)
            d.update(active=True, stack=(d["stack"] + [frame])[-3:], turns=1, unclear=0)
            s["side_turns_total"] += 1
        s["turn_kind"] = "digression"
        d["last_side"] = "model"
        d["unclear"] = 0
        d["awaiting"] = "resume" if data.get("asks_to_continue") else None
        return reply, "Side conversation (conversation model)"

    # ------------------------------------------------------------ mood
    def _note_mood(self, m: str | None) -> None:
        if not m:
            return
        self._mood = m
        self.s["mood"] = m
        moods = self.s["moods"]
        if not moods or moods[-1]["mood"] != m:
            moods.append({"mood": m, "step": self.s["step"], "at": _now()})
            del moods[:-20]

    # ------------------------------------------------------------ side conversation
    def _side_turn(self, text: str, side: str | None) -> tuple[dict, str] | None:
        """One turn while a side conversation is active. None = it was a direct KYC answer: handle normally."""
        s, d = self.s, self.s["digression"]
        s["turn_kind"] = "digression"
        d["turns"] += 1
        s["side_turns_total"] += 1
        if nlu.wants_callback(text) and side != "future_call":
            s["callback"] = True
            return self.end(STATUS_CALLBACK, self.L("callback_ok"), "Customer asked to be called later"), "Asked for a callback"
        if nlu.wants_slower(text):
            s["slow"] = True
            d["awaiting"] = "resume"
            return join(self.L("slower_ok"), self._checkin()), "Asked to speak slowly (side conversation)"
        req = nlu.requested_lang(text)
        if req:
            s["lang"] = req
            d["awaiting"] = "resume"
            return join(self.L("lang_switched"), self._checkin()), f"Asked to switch to {req}"
        detected = nlu.detect_lang(text, s["lang"])
        prefix = None
        if detected and detected != s["lang"]:
            s["lang"] = detected
            prefix = self.L("lang_switched")

        def out(utt: dict, note: str) -> tuple[dict, str]:
            return (join(prefix, utt) if prefix else utt), note

        yn = nlu.yes_no(text)
        if nlu.wants_continue(text) and side in (None, "wait"):
            return out(self._resume(), "Customer asked to continue; resumed where Astra stopped")
        frame = d["stack"][-1] if d["stack"] else None
        if self._answers_paused(text, side, frame):
            # They just gave the answer to the paused question: take it.
            d["stack"].pop()
            d.update(active=bool(d["stack"]), awaiting=None, turns=0, unclear=0)
            s["turn_kind"] = "kyc"
            return None
        if self._mood == "sad" and d["awaiting"] != "callback_offer":
            return out(self._side_reply("sad"), "Customer sounds upset; offered to call back another time")
        if d["awaiting"] == "answer" and side is None and nlu.is_acknowledgement(text) and frame:
            # "okay" after the side answer: heard it. Ask the paused question again, nothing else.
            return out(self._replay(frame), "Acknowledged the side answer; asked the paused question again")
        if d["awaiting"] == "options" and side is None:
            if yn == "yes":
                return out(self._resume(), "Chose to continue the KYC")
            if yn == "no":
                d["awaiting"] = "resume"
                return out(self.L("take_your_time"), "Not ready yet; waiting for the customer")
        if side in SIDE_ANSWERS and side != "wait":
            return out(self._side_reply(side), f"Side conversation: {side}")
        if d["awaiting"] == "callback_offer":
            if yn == "yes":
                s["callback"] = True
                return self.end(STATUS_CALLBACK, self.L("callback_ok"), "Customer chose a callback"), "Chose a callback"
            if yn == "no":
                d["awaiting"] = "resume"
                return out(join(self.L("take_your_time"), self._checkin()), "Declined a callback")
        if d["awaiting"] == "resume" and side is None:
            if yn == "yes":
                return out(self._resume(), "Customer agreed to continue; resumed where Astra stopped")
            if yn == "no":
                d["awaiting"] = "callback_offer"
                return out(self.L("resume_declined"), "Not ready to continue; offered a callback")
        if side == "wait":
            return out(self._side_reply("wait"), "Customer asked Astra to wait")
        if nlu.wants_repeat(text) and d.get("last_side") in SIDE_ANSWERS:
            return out(self._side_reply(d["last_side"]), "Asked to repeat the side answer")
        if side is None and (yn or nlu.is_backchannel(text)):
            d["awaiting"] = "resume"
            return out(self._checkin(), "Checked in before resuming")
        # Something open-ended: let the conversation model talk like a person, if it is switched on.
        data = self._ask_model(text, "side")
        if data:
            res = self._apply_model(data, None)
            if res is not None:
                return out(*res)
            if frame and frame["step"] == s["step"]:
                d["stack"].pop()
                d.update(active=bool(d["stack"]), awaiting=None, turns=0, unclear=0)
                s["turn_kind"] = "kyc"
                return None
        if side == "question":
            return out(self._side_reply("question"), "Side question outside what Astra can answer")
        if d["turns"] > MAX_SIDE_TURNS:
            d["turns"] = 0
            return out(self._side_reply("options"), "Long side conversation; offered choices (call stays open)")
        d["unclear"] += 1
        if d["unclear"] >= MAX_FAILS:
            d["unclear"] = 0
            return out(self._side_reply("options"), "Unclear side conversation; offered choices (call stays open)")
        d["awaiting"] = "resume"
        return out(join(self.L("unclear"), self._checkin()), "Unclear (side conversation)")

    # ------------------------------------------------------------ turn
    def handle(self, text: str, confidence: float | None, silence: bool,
               interrupted_at: int | None = None) -> tuple[dict, str]:
        self.s["turn_kind"] = "kyc"
        self._model_used = False
        cut = self._cut(interrupted_at)
        # Words that mean different things in different languages (Marathi "हो" = yes,
        # Hindi "हो" = are) are read in the language of this call.
        lang_token = _langs.CALL_LANG.set(self.s.get("lang"))
        try:
            utt, note = self._turn(text, confidence, silence, cut)
        finally:
            _langs.CALL_LANG.reset(lang_token)
        m = self._mood
        if (m in EMPATHY and m != self.s["last_empathy"] and not self.s["ended"] and not self._model_used
                and self.s["turn_kind"] != "noise"):
            utt = join(self.L(f"emp_{m}"), utt)
            self.s["last_empathy"] = m
            note += f" [customer sounds {m}]"
        if cut is not None:
            n = len(self.s["last_say"]["clauses"])
            note += f" [talked over Astra at sentence {cut + 1} of {n}]"
        self._log_history(text, utt)
        self.remember(utt)
        return utt, note

    def _log_history(self, text: str, utt: dict) -> None:
        """A short, redacted memory of the conversation, for the conversation model only."""
        if not self.model:
            return
        from .llm import scrub
        h = self.s["history"]
        if (text or "").strip():
            h.append({"customer": scrub(text[:MAX_TEXT])})
        h.append({"astra": scrub(utt.get("en") or utt.get("text") or "")})
        del h[:-10]

    def _turn(self, text: str, confidence: float | None, silence: bool, cut: int | None) -> tuple[dict, str]:
        s = self.s
        d = s["digression"]
        text = (text or "")[:MAX_TEXT]
        if s["ended"]:
            return self.L("thanks"), "Call already ended"
        if cut is not None:
            s["barge_ins"] += 1

        if silence or not (text or "").strip():
            if cut is not None:
                # The client heard sound while Astra spoke, but no words: a cough, a door, a TV.
                s["turn_kind"] = "noise"
                s["false_barge_ins"] += 1
                if s["false_barge_ins"] >= FALSE_BARGE_LIMIT and s["barge_in_ok"]:
                    s["barge_in_ok"] = False
                    return self._again(cut), "Background noise keeps interrupting; barge-in switched off"
                return self._again(cut), "Background noise interrupted Astra; continued"
            s["silences"] += 1
            if s["silences"] >= MAX_SILENCES:
                return self.end(STATUS_NO_ANSWER, self.L("no_answer_end"), "No response three times; retry later"), "Silence"
            if s["silences"] == 2:
                if d["active"]:
                    d["awaiting"] = "resume"
                    s["turn_kind"] = "digression"
                return self.L("still_there"), "Silence again; asked if the customer is still there"
            if d["active"]:
                d["awaiting"] = "resume"
                s["turn_kind"] = "digression"
                return join(self.L("sorry_hear"), self._checkin()), "Silence (side conversation)"
            return join(self.L("sorry_hear"), self.ask()), "Silence"
        s["silences"] = 0
        s["false_barge_ins"] = 0

        dictating = s["step"].startswith("capture_") or s["step"] == "confirm_correction"
        side = nlu.side_intent(text)
        if not dictating and s["step"] not in CODE_STEPS:
            self._note_mood(brain.mood(text))
            t = brain.topic(text)
            if t and side in (None, "question", "purpose"):   # the specific answer beats "why are you calling"
                side = t
        if nlu.wants_human(text) and side != "identity":
            return self.end(STATUS_NEEDS_HUMAN, self.L("handoff"), "Customer asked for a person"), "Asked for a human"

        if nlu.wants_stop(text):
            return self.end(STATUS_REFUSED, self.L("stopped"), "Customer stopped the call"), "Customer said stop"

        if d["active"]:
            res = self._side_turn(text, side)
            if res is not None:
                return res
            cut = None  # a direct answer given inside the side conversation: fall through
            side = None

        # At the SMS-code step a customer without their phone at hand often says "call me later":
        # honour that (and "speak slowly") as long as no digits were spoken, so a code is never misread.
        # at the code step only a plain "call me later" / "slower please" is acted on here; a question about a future
        # call ("will you call me tomorrow too?") is a side conversation, answered below, and the code step resumes
        code_step_request = s["step"] in CODE_STEPS and side != "future_call" and not nlu.digit_string(text) and (
            nlu.wants_callback(text) or nlu.wants_slower(text))
        if (not dictating and s["step"] not in CODE_STEPS) or code_step_request:
            if side == "future_call" and not self._is_answer(text, side) and s["step"] not in CODE_STEPS:
                return self._digress(side, cut)
            if nlu.wants_callback(text):
                s["callback"] = True
                return self.end(STATUS_CALLBACK, self.L("callback_ok"), "Customer asked to be called later"), "Asked for a callback"
            if nlu.wants_slower(text):
                s["slow"] = True
                return join(self.L("slower_ok"), self._again(cut)), "Asked to speak slowly"
            if self._mood == "sad" and not self._is_answer(text, None):
                return self._digress("sad", cut)

        req = None if dictating else nlu.requested_lang(text)
        if req:
            s["lang"] = req
            return join(self.L("lang_switched"), self._again(cut)), f"Asked to switch to {req}"

        prefix = None
        detected = nlu.detect_lang(text, s["lang"])
        if detected and detected != s["lang"] and not dictating:
            s["lang"] = detected
            prefix = self.L("lang_switched")

        def out(utt: dict, note: str) -> tuple[dict, str]:
            if prefix:
                return join(prefix, utt), note + f" (switched to {s['lang']})"
            return utt, note

        # Talked over Astra: "mm-hmm" is not a turn, and consent needs the whole notice first.
        if cut is not None and not dictating:
            q_from = self._q_from()
            if nlu.is_backchannel(text) and (cut < q_from or not self._is_answer(text, side)):
                s["turn_kind"] = "backchannel"
                return out(self._again(cut), "Backchannel while Astra was speaking; continued")
            if s["step"] == "consent" and cut < q_from and side is None:
                return (out(join(self.L("finish_notice_first"), self._again(cut)),
                            "Spoke during the privacy notice; notice finished before consent is asked"))

        # "How are you?" / "thank you": answer warmly and carry straight on.
        if side in brain.PLEASANTRIES and not dictating:
            if self._is_answer(text, None):
                side = None
            else:
                return out(join(self.L(f"kb_{side}"), self._again(cut)), f"Pleasantry: {side}")

        if nlu.wants_repeat(text) and s["repeats"] < MAX_REPEATS and side in (None, "question"):
            s["repeats"] += 1
            return out(self._again(cut), "Asked to repeat the question")

        if not dictating and side and side != "question" and not self._is_answer(text, side):
            utt, note = self._digress(side, cut)
            return out(utt, note)

        # Off-script and not an answer: a person would respond to what was said, not repeat the script.
        if (not dictating and s["step"] not in CODE_STEPS and not self._is_answer(text, None)
                and not nlu.is_backchannel(text) and len(nlu.tokens(text)) >= 2):
            data = self._ask_model(text, "kyc")
            if data:
                res = self._apply_model(data, cut)
                if res is not None:
                    return out(*res)
        if not dictating and side == "question" and not self._is_answer(text, side):
            utt, note = self._digress(side, cut)
            return out(utt, note)

        # A phone recogniser often scores short Indian-language answers ("ಹೌದು", a date) low even when it heard them
        # right. An answer that checks out against the question (a date, the record's digits, a plain yes / no) is
        # used; only consent always needs a confident yes, and anything else unclear is asked again.
        if confidence is not None and 0 < confidence < LOW_CONFIDENCE and (
                s["step"] == "consent" or not self._is_answer(text, None)):
            return out(self.unclear(), f"Low recognition confidence ({confidence:.2f})")
        step = s["step"]
        if step == "consent":
            utt, note = self.on_consent(text)
        elif step == "helper_check":
            utt, note = self.on_helper(text)
        elif step == "dob":
            utt, note = self.on_dob(text)
        elif step == "pan":
            utt, note = self.on_pan(text)
        elif step == "otp":
            utt, note = self.on_otp(text)
        elif step == "astra_id":
            utt, note = self.on_astra_id(text)
        elif step in ("confirm_name", "confirm_address"):
            utt, note = self.on_confirm_field(step.split("_")[1], text)
        elif step in ("capture_name", "capture_address"):
            utt, note = self.on_capture(step.split("_")[1], text)
        elif step == "confirm_correction":
            utt, note = self.on_confirm_correction(text)
        else:
            utt, note = self.unclear(), "Unknown step"
        return out(utt, note)


def start(customer: dict, business) -> tuple[dict, dict]:
    state = new_state(customer.get("language", "en"))
    call = Call(state, customer, business)
    # Language picked automatically (by location): tell the customer they can switch.
    offer = [call.L("lang_offer")] if customer.get("lang_auto") else []
    # Say up front that a branch-issued Astra ID may be asked for, so it is never a surprise (and never an OTP).
    astra = [call.L("astra_id_notice")] if call._has_astra_id() else []
    utt = join(call.L("greeting"), *offer, call.L("safety_notice"), *astra, call.L("privacy_notice"),
               call.L("consent_ask"))
    if customer.get("lang_source"):
        state["lang_source"] = customer["lang_source"]
    call.remember(utt)
    return state, utt


def handle(state: dict, customer: dict, business, text: str,
           confidence: float | None = None, silence: bool = False,
           otp_sender: OtpSender | None = None, interrupted_at: int | None = None,
           model=None) -> tuple[dict, dict, str]:
    call = Call(state, customer, business, otp_sender, model)
    utt, note = call.handle(text, confidence, silence, interrupted_at)
    return call.s, utt, note
