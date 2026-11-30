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

`start()` and `handle()` are pure apart from the optional `otp_sender`, which
the server passes in to send the SMS. Tests pass a fake.
"""

import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from typing import Callable

from . import nlu
from .prompts import LANGS, join, line

STATUS_IN_PROGRESS = "In progress"
STATUS_COMPLETED = "Completed"
STATUS_NEEDS_HUMAN = "Needs human"
STATUS_NO_ANSWER = "No answer"
STATUS_REFUSED = "Refused"
STATUS_CALLBACK = "Callback requested"

YES_NO_STEPS = {"consent", "helper_check", "confirm_name", "confirm_address", "confirm_correction"}
LOW_CONFIDENCE = 0.4
MAX_FAILS = 3
MAX_REPEATS = 3          # "say that again?" requests before they count as unclear
MAX_TEXT = 500           # ignore anything beyond this many characters of one answer
OTP_TTL_SECONDS = 300
OTP_MAX_TRIES = 2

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
    }


def _cfg(business) -> dict:
    """`business` may be a plain name (tests, old callers) or a config dict."""
    if isinstance(business, dict):
        return {"name": business.get("name", "Astra Finance"), "retention": business.get("retention_days", 180),
                "grievance": business.get("grievance", "the number in our SMS"),
                "otp": business.get("otp", True), "helper_check": business.get("helper_check", True)}
    return {"name": business, "retention": 180, "grievance": "the number in our SMS", "otp": True, "helper_check": True}


class Call:
    """Wraps a state dict plus the customer record for one turn of processing."""

    def __init__(self, state: dict, customer: dict, business, otp_sender: OtpSender | None = None):
        self.s = state
        self.c = customer
        self.cfg = _cfg(business)
        self.business = self.cfg["name"]
        self.otp_sender = otp_sender
        # older stored states
        self.s.setdefault("otp", {"status": "not reached", "tries": 0})
        for k, v in (("assisted", None), ("slow", False), ("callback", False), ("redactions", []), ("repeats", 0)):
            self.s.setdefault(k, v)

    # ------------------------------------------------------------ helpers
    def L(self, key: str, **kw) -> dict:
        return line(key, self.s["lang"], name=self.c["name"], business=self.business,
                    retention=self.cfg["retention"], grievance=self.cfg["grievance"], **kw)

    def ask(self) -> dict:
        step = self.s["step"]
        simple = {"consent": "consent_ask", "helper_check": "helper_ask", "dob": "dob_ask", "pan": "pan_ask",
                  "otp": "otp_rephrase", "capture_name": "ask_correct_name", "capture_address": "ask_correct_address"}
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
            return self.end(STATUS_NEEDS_HUMAN, self.L("too_many"), f"3 unclear answers at '{step}'")
        if fails == 1:
            simpler = {"consent": "consent_ask", "dob": "dob_rephrase", "pan": "pan_rephrase", "otp": "otp_rephrase"}
            if step in simpler:
                return join(self.L("unclear"), self.L(simpler[step]))
            return join(self.L("unclear"), self.ask())
        # second failure: offer closed options
        if step in YES_NO_STEPS:
            return join(self.ask(), self.L("yesno_only"))
        if step == "dob":
            return self.L("dob_options")
        if step in ("pan", "otp"):
            return self.L("pan_options") if step == "pan" else self.L("otp_rephrase")
        return join(self.L("unclear"), self.ask())

    # ------------------------------------------------------------ steps
    def on_consent(self, text: str) -> tuple[dict, str]:
        yn = nlu.yes_no(text)
        if yn == "yes":
            self.s["consent_at"] = _now()
            if self.cfg["helper_check"]:
                self.goto("helper_check")
                return join(self.L("thanks"), self.L("helper_ask")), "Consent given"
            self.goto("dob")
            return join(self.L("thanks"), self.L("dob_ask")), "Consent given"
        if yn == "no":
            return self.end(STATUS_REFUSED, self.L("refused"), "Customer declined consent"), "Consent refused"
        return self.unclear(), "Unclear"

    def on_helper(self, text: str) -> tuple[dict, str]:
        relation = nlu.helper_relation(text)
        yn = nlu.yes_no(text)
        if yn == "no" and not relation:
            self.goto("dob")
            return self.L("dob_ask"), "No helper on the call"
        if yn == "yes" or relation:
            self.s["assisted"] = {"helper": relation or "unspecified", "at": _now()}
            self.goto("dob")
            return join(self.L("helper_noted"), self.L("dob_ask")), f"Assisted call (helper: {relation or 'unspecified'})"
        return self.unclear(), "Unclear"

    def _identity_passed(self, said: dict, how: str) -> tuple[dict, str]:
        """DOB or PAN matched. Next: SMS call code if enabled, else name read-back."""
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
                return join(said, self.L("match"), self.L("otp_ask")), "SMS call code sent"
            self.s["otp"]["status"] = "not sent (SMS unavailable)"
            self.s["verification"] += "; SMS code not sent, staff to double-check"
            self.goto("confirm_name")
            self.s["fields"]["name"] = "pending"
            return join(said, self.L("match"), self.L("otp_unavailable"), self.ask()), "SMS code could not be sent"
        self.goto("confirm_name")
        self.s["fields"]["name"] = "pending"
        return join(said, self.L("match"), self.ask()), "Identity passed"

    def on_dob(self, text: str) -> tuple[dict, str]:
        result, heard = nlu.check_dob(text, self.c["date_of_birth"])
        if result == "unclear" or heard is None:
            return self.unclear(), "Date of birth unclear"
        self.s["dob_heard"] = heard["en"] if isinstance(heard, dict) else heard
        said = self.L("heard", value=heard)
        if result == "match":
            utt, note = self._identity_passed(said, "date of birth")
            return utt, f"DOB heard {self.s['dob_heard']}: match. {note}"
        self.goto("pan")
        return join(said, self.L("no_match"), self.L("pan_ask")), f"DOB heard {self.s['dob_heard']}: mismatch"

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
        self.s["corr_tries"] += 1
        if self.s["corr_tries"] > MAX_FAILS:
            return self.end(STATUS_NEEDS_HUMAN, self.L("too_many"), f"Could not capture {field} correction")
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
            return self.ask()
        key = "closing_corrections" if self.s["corrections"] else "closing_ok"
        return self.end(STATUS_COMPLETED, self.L(key), "All steps completed")

    # ------------------------------------------------------------ turn
    def handle(self, text: str, confidence: float | None, silence: bool) -> tuple[dict, str]:
        s = self.s
        text = (text or "")[:MAX_TEXT]
        if s["ended"]:
            return self.L("thanks"), "Call already ended"

        if silence or not (text or "").strip():
            s["silences"] += 1
            if s["silences"] >= 2:
                return self.end(STATUS_NO_ANSWER, self.L("no_answer_end"), "No response twice; retry later"), "Silence"
            return join(self.L("sorry_hear"), self.ask()), "Silence"
        s["silences"] = 0

        if nlu.wants_human(text):
            return self.end(STATUS_NEEDS_HUMAN, self.L("handoff"), "Customer asked for a person"), "Asked for a human"

        dictating = s["step"].startswith("capture_") or s["step"] == "confirm_correction"

        if nlu.wants_stop(text):
            return self.end(STATUS_REFUSED, self.L("stopped"), "Customer stopped the call"), "Customer said stop"

        if not dictating and s["step"] != "otp":
            if nlu.wants_callback(text):
                s["callback"] = True
                return self.end(STATUS_CALLBACK, self.L("callback_ok"), "Customer asked to be called later"), "Asked for a callback"
            if nlu.wants_slower(text):
                s["slow"] = True
                return join(self.L("slower_ok"), self.ask()), "Asked to speak slowly"

        req = None if dictating else nlu.requested_lang(text)
        if req:
            s["lang"] = req
            return join(self.L("lang_switched"), self.ask()), f"Asked to switch to {req}"

        prefix = None
        detected = nlu.detect_lang(text)
        if detected and detected != s["lang"] and not dictating:
            s["lang"] = detected
            prefix = self.L("lang_switched")

        if nlu.wants_repeat(text) and s["repeats"] < MAX_REPEATS:
            s["repeats"] += 1
            utt = self.ask() if not prefix else join(prefix, self.ask())
            return utt, "Asked to repeat the question"

        if confidence is not None and 0 < confidence < LOW_CONFIDENCE:
            utt, note = self.unclear(), f"Low recognition confidence ({confidence:.2f})"
        else:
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
            elif step in ("confirm_name", "confirm_address"):
                utt, note = self.on_confirm_field(step.split("_")[1], text)
            elif step in ("capture_name", "capture_address"):
                utt, note = self.on_capture(step.split("_")[1], text)
            elif step == "confirm_correction":
                utt, note = self.on_confirm_correction(text)
            else:
                utt, note = self.unclear(), "Unknown step"

        if prefix:
            utt = join(prefix, utt)
            note += f" (switched to {s['lang']})"
        return utt, note


def start(customer: dict, business) -> tuple[dict, dict]:
    state = new_state(customer.get("language", "en"))
    call = Call(state, customer, business)
    return state, join(call.L("greeting"), call.L("safety_notice"), call.L("privacy_notice"), call.L("consent_ask"))


def handle(state: dict, customer: dict, business, text: str,
           confidence: float | None = None, silence: bool = False,
           otp_sender: OtpSender | None = None) -> tuple[dict, dict, str]:
    call = Call(state, customer, business, otp_sender)
    utt, note = call.handle(text, confidence, silence)
    return call.s, utt, note
