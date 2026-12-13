"""Natural turn-taking: barge-in, backchannels, side conversations and resume.

The scenarios mirror a real phone call where the customer talks over Astra,
goes off on a tangent for a few turns, and then says "yes, continue": Astra must
pick up at the sentence she was cut off on, not restart and not skip ahead.
"""

import pytest

from server import dialogue, nlu, prompts

CUST = {
    "name": "Ramesh Kumar", "language": "en", "date_of_birth": "1978-06-12",
    "pan_last4": "4821", "address": "14 Station Road, Hubli",
}
BIZ = "Astra Finance"   # full flow: helper question + SMS code


def _sender(code="5831"):
    def send(state):
        state.update(otp_salt="s", otp_hash=dialogue.otp_hash("s", code), otp_expires=dialogue.otp_expiry())
        return True
    return send


class Convo:
    """A scripted call. `say(text, at=i)` = the customer spoke while Astra was on clause i."""

    def __init__(self, lang="en", model=None, **cust):
        self.model = model
        self.cust = {**CUST, "language": lang, **cust}
        self.state, self.utt = dialogue.start(self.cust, BIZ)
        self.note = None

    def say(self, text, at=None, silence=False):
        self.state, self.utt, self.note = dialogue.handle(
            self.state, self.cust, BIZ, text, silence=silence, otp_sender=_sender(), interrupted_at=at, model=self.model)
        return self.utt["en"]

    def clause(self, needle):
        """Index of the clause Astra is speaking that contains `needle` (English)."""
        for i, c in enumerate(self.state["last_say"]["clauses"]):
            if needle in c["en"]:
                return i
        raise AssertionError(f"{needle!r} not in {[c['en'] for c in self.state['last_say']['clauses']]}")

    def to_otp(self):
        self.say("yes")
        self.say("no")
        self.say("12 June 1978")
        assert self.state["step"] == "otp"
        return self

    @property
    def side(self):
        return self.state["digression"]["active"]


# ------------------------------------------------------------------ the scenario from the brief
def test_side_conversation_then_resume_where_astra_stopped():
    """Astra: '...SMS code... please read the 4 digits' / Customer: 'wait, will you call me tomorrow too?'
    Astra: 'we can, if you'd like. To pick up where I left off: <the cut sentence onwards>' / Customer: 'okay'
    Astra: asks for the 4 digits again / Customer: reads them out."""
    c = Convo().to_otp()
    cut = c.clause("I have just sent an SMS")
    assert cut > 0, "the code sentence comes after 'I heard... That matches'"

    out = c.say("wait, will you call me tomorrow too?", at=cut)
    assert "call you again" in out and c.side
    assert "To pick up where I left off: I have just sent an SMS" in out and "Please read the 4 digits" in out
    assert "That matches our records" not in out, "must not restart the whole utterance"
    assert "Shall we continue" not in out
    assert c.state["step"] == "otp" and c.state["status"] == dialogue.STATUS_IN_PROGRESS
    assert "Side conversation started: future_call" in c.note and "sentence" in c.note

    out = c.say("okay")
    assert "Please read the 4 digits" in out and "Shall we continue" not in out
    assert c.side and c.state["step"] == "otp"

    c.say("5 8 3 1")
    assert not c.side and c.state["otp"]["status"] == "matched"


def test_wait_then_yes_resumes_where_astra_stopped():
    c = Convo().to_otp()
    cut = c.clause("I have just sent an SMS")
    c.say("hold on", at=cut)
    assert c.side and c.state["digression"]["awaiting"] == "resume"
    out = c.say("yes")
    assert out.startswith("To pick up where I left off:")
    assert "I have just sent an SMS" in out and "Please read the 4 digits" in out
    assert "That matches our records" not in out, "must not restart the whole utterance"
    assert not c.side and c.state["step"] == "otp"

    c.say("5 8 3 1")
    assert c.state["otp"]["status"] == "matched" and c.state["step"] == "confirm_name"


def test_same_scenario_in_kannada():
    c = Convo("kn").to_otp()
    cut = c.clause("I have just sent an SMS")
    c.say("ನಾಳೆ ಮತ್ತೆ ಕರೆ ಮಾಡ್ತೀರಾ?", at=cut)
    text = c.utt["text"]
    assert c.side and "ಮತ್ತೆ ಕರೆ ಮಾಡಬಹುದು" in text
    assert "ನಾವು ನಿಲ್ಲಿಸಿದ್ದಲ್ಲಿಂದ" in text and "SMS" in text and "ಹೊಂದುತ್ತದೆ" not in text
    assert "ನಾವು ಮುಂದುವರಿಸೋಣವೇ?" not in text
    c.say("ಸರಿ")
    assert "ನಾವು ಮುಂದುವರಿಸೋಣವೇ?" not in c.utt["text"] and c.state["step"] == "otp"
    c.say("5 8 3 1")
    assert not c.side and c.state["otp"]["status"] == "matched"


def test_same_scenario_in_hindi_switches_language_and_resumes_in_hindi():
    c = Convo().to_otp()
    cut = c.clause("I have just sent an SMS")
    c.say("kya aap kal phir call karoge?", at=cut)
    assert c.side and c.state["lang"] == "hi"           # replied in Hindi -> Astra switches
    # the paused line was in English; it is regenerated in Hindi from the cut sentence on
    text = c.utt["text"]
    assert "जहाँ हम रुके थे" in text and "SMS" in text and "Please read" not in text
    assert "आगे बढ़ें" not in text and c.state["step"] == "otp"
    c.say("theek hai")
    assert "Please read" not in c.utt["text"] and "आगे बढ़ें" not in c.utt["text"]
    assert c.side and c.state["step"] == "otp"


def test_several_side_questions_in_a_row_then_go_on():
    c = Convo()
    c.say("yes")                                  # consent
    assert c.state["step"] == "helper_check"
    assert "automated voice assistant" in c.say("who are you?", at=0)
    assert "only to confirm your KYC" in c.say("why are you calling me?")
    assert "two minutes" in c.say("how long will this take?")
    assert c.side and c.state["digression"]["turns"] == 3
    out = c.say("okay go on")
    assert out.startswith("To pick up where I left off:") and "Is anyone helping you" in out
    assert not c.side
    c.say("no")
    assert c.state["step"] == "dob"


def test_wait_then_continue():
    c = Convo()
    c.say("yes")
    c.say("no")
    assert "take your time" in c.say("wait, one minute", at=0)
    assert c.say("continue").startswith("To pick up where I left off: To confirm it is you")


def test_resumed_line_can_be_interrupted_again_without_a_double_bridge():
    c = Convo().to_otp()
    c.say("who are you?", at=c.clause("I have just sent"))
    c.say("yes")
    c.say("yes")                                  # resumed
    assert c.utt["en"].count("To pick up where I left off") == 1
    c.say("is this a fraud?", at=c.clause("Please read"))   # interrupted again, later in the line
    assert c.side
    out = c.say("go ahead")
    assert out.count("To pick up where I left off") == 1
    assert out == "To pick up where I left off: Please read the 4 digits to me."


# ------------------------------------------------------------------ backchannels, noise, consent
def test_backchannel_over_privacy_notice_keeps_going_and_is_not_consent():
    c = Convo()
    cut = c.clause("We keep the recording")
    out = c.say("mm-hmm", at=cut)
    assert out.startswith("We keep the recording") and "Do you agree" in out
    assert c.state["consent_at"] is None and c.state["step"] == "consent"
    assert c.state["turn_kind"] == "backchannel" and not c.side


def test_yes_before_the_consent_question_is_not_consent():
    c = Convo()
    cut = c.clause("For complaints")
    out = c.say("yes I agree", at=cut)
    assert out.startswith("One moment, please let me finish the notice first. For complaints")
    assert c.state["consent_at"] is None
    c.say("yes")                                  # after hearing the whole notice and the question
    assert c.state["consent_at"] and c.state["step"] == "helper_check"


def test_yes_during_the_consent_question_is_consent():
    c = Convo()
    c.say("yes", at=c.clause("Do you agree"))
    assert c.state["consent_at"] and c.state["step"] == "helper_check"


def test_noise_barge_in_resumes_and_eventually_switches_barge_in_off():
    c = Convo()
    c.say("yes")
    c.say("no")
    for i in range(dialogue.FALSE_BARGE_LIMIT):
        out = c.say("", at=0, silence=True)
        assert out.startswith("To confirm it is you")
        assert c.state["silences"] == 0 and c.state["status"] == dialogue.STATUS_IN_PROGRESS
    assert c.state["barge_in_ok"] is False and c.state["turn_kind"] == "noise"


def test_answer_blurted_out_before_the_question_finishes_is_taken():
    c = Convo()
    c.say("yes")
    c.say("no")
    c.say("12 June 1978", at=0)
    assert c.state["verification"].startswith("Passed") and c.state["step"] == "otp"


def test_direct_answer_inside_a_side_conversation_is_taken():
    c = Convo()
    c.say("yes")
    c.say("no")
    c.say("who is this?")
    assert c.side
    c.say("12 June 1978")
    assert not c.side and c.state["step"] == "otp"


def test_yes_inside_a_side_conversation_never_confirms_a_field():
    c = Convo().to_otp()
    c.say("5831")
    assert c.state["step"] == "confirm_name"
    c.say("wait")
    c.say("are you a robot?")                     # answered, then the name question is asked again
    c.say("okay")                                 # just an acknowledgement
    assert c.state["fields"]["name"] == "pending" and "Your name in our records is Ramesh Kumar" in c.utt["en"]
    c.say("hold on")
    c.say("", silence=True)                       # "...Shall we continue?"
    c.say("yes")                                  # yes to "shall we continue?", not to the name
    assert c.state["fields"]["name"] == "pending" and "Your name in our records is Ramesh Kumar" in c.utt["en"]
    c.say("yes")
    assert c.state["fields"]["name"] == "confirmed"


def test_yes_but_question_is_not_consent():
    c = Convo()
    c.say("yes, but who are you?")
    assert c.state["consent_at"] is None and c.side


# ------------------------------------------------------------------ ending a side conversation other ways
def test_not_ready_to_continue_offers_a_callback():
    c = Convo()
    c.say("yes")
    c.say("wait")
    c.say("", silence=True)                       # "...Shall we continue?"
    assert "call you back later" in c.say("no")
    c.say("yes")
    assert c.state["status"] == dialogue.STATUS_CALLBACK and c.state["callback"]


def test_not_ready_then_declines_callback_then_continues():
    c = Convo()
    c.say("yes")
    c.say("wait")
    c.say("no")
    assert c.say("no").startswith("No problem, take your time.")
    assert c.state["status"] == dialogue.STATUS_IN_PROGRESS
    assert c.say("yes").startswith("To pick up where I left off")


def test_long_side_conversation_never_hangs_up():
    c = Convo()
    c.say("yes")
    c.say("who are you?")
    for _ in range(dialogue.MAX_SIDE_TURNS * 3):
        c.say("why are you calling?")
        assert c.state["status"] == dialogue.STATUS_IN_PROGRESS
    for _ in range(10):
        c.say("hmm the weather is strange these days")
        assert c.state["status"] == dialogue.STATUS_IN_PROGRESS
    assert "What would you like?" in c.utt["en"] or c.side
    assert c.say("yes, continue").startswith("To pick up where I left off")


def test_stop_and_handoff_still_work_inside_a_side_conversation():
    c = Convo()
    c.say("yes")
    c.say("who are you?")
    c.say("stop")
    assert c.state["status"] == dialogue.STATUS_REFUSED
    c = Convo()
    c.say("yes")
    c.say("are you a human?")
    assert c.side and c.state["status"] == dialogue.STATUS_IN_PROGRESS   # a question, not a request
    c.say("I want to talk to a human")
    assert c.state["status"] == dialogue.STATUS_NEEDS_HUMAN


def test_call_me_tomorrow_is_still_a_callback_request():
    c = Convo()
    c.say("yes")
    c.say("call me tomorrow")
    assert c.state["status"] == dialogue.STATUS_CALLBACK


def test_silence_inside_a_side_conversation():
    c = Convo()
    c.say("yes")
    c.say("who are you?")
    assert c.say("", silence=True).endswith("Shall we continue?")
    assert c.say("", silence=True).startswith("Are you still there?")
    c.say("", silence=True)
    assert c.state["status"] == dialogue.STATUS_NO_ANSWER


def test_language_switch_inside_side_conversation_resumes_in_new_language():
    c = Convo()
    c.say("yes")
    c.say("who are you?", at=0)
    c.say("speak in Tamil")
    assert c.state["lang"] == "ta" and "தொடரலாமா" in c.utt["text"]
    c.say("aamaa")
    assert c.utt["text"].startswith("நிறுத்திய இடத்திலிருந்து") and "உதவுகிறார்களா" in c.utt["text"]


def test_slower_after_barge_in_replays_from_the_cut_sentence():
    c = Convo()
    cut = c.clause("You can stop at any time")
    out = c.say("slowly please", at=cut)
    assert c.state["slow"] and out.startswith("Sure, I will speak more slowly. You can stop at any time")


def test_repeat_after_barge_in_replays_the_cut_sentence():
    c = Convo()
    cut = c.clause("We keep the recording")
    assert c.say("sorry, what?", at=cut).startswith("We keep the recording")


def test_dictation_is_never_treated_as_a_side_question():
    c = Convo().to_otp()
    c.say("5831")
    c.say("yes")
    c.say("no")
    assert c.state["step"] == "capture_address"
    c.say("where the temple is, 21 MG Road, Hubli")
    assert not c.side and c.state["step"] == "confirm_correction"


def test_out_of_range_interruption_index_is_ignored():
    c = Convo()
    c.say("yes", at=999)
    assert c.state["consent_at"] and c.state["barge_ins"] == 0


# ------------------------------------------------------------------ building blocks
def test_clauses_align_across_scripts_and_rebuild():
    for lang in prompts.LANGS:
        for key in prompts.P:
            ln = prompts.line(key, lang, name="R", business="B", value="V")
            assert ln["clauses"] and " ".join(c["text"] for c in ln["clauses"]) == ln["text"]
            assert " ".join(c["en"] for c in ln["clauses"]) == ln["en"]
    u = prompts.join(prompts.line("thanks", "en"), prompts.line("privacy_notice", "en", business="B"))
    assert len(u["clauses"]) == 7 and [c["src"] for c in u["clauses"]] == [0, 1, 1, 1, 1, 1, 1]
    part = prompts.from_clauses(u["clauses"][4:], u["src"])
    assert part["en"].startswith("For complaints") and part["src"] == [u["src"][1]]


@pytest.mark.parametrize("text,intent", [
    ("will you call me tomorrow?", "future_call"), ("wait will you come tomorrow", "future_call"),
    ("kya aap kal phir call karoge", "future_call"), ("ನಾಳೆ ಮತ್ತೆ ಕರೆ ಮಾಡ್ತೀರಾ", "future_call"),
    ("రేపు మళ్ళీ కాల్ చేస్తారా", "future_call"),
    ("who are you", "identity"), ("are you a robot?", "identity"), ("aap kaun ho", "identity"),
    ("ನೀವು ಯಾರು", "identity"), ("are you a real person", "identity"),
    ("why are you calling", "purpose"), ("is this a fraud", "purpose"), ("ಯಾಕೆ ಕರೆ ಮಾಡಿದ್ದೀರಿ", "purpose"),
    ("how long will this take", "how_long"), ("kitna time lagega", "how_long"),
    ("wait", "wait"), ("ek minute ruko", "wait"), ("ఒక్క నిమిషం", "wait"),
    ("what is my balance?", "question"),
    ("yes", None), ("12 June 1978", None), ("my address is 21 MG Road", None), ("call me later", None),
    ("ಹೌದು", None), ("no it is wrong", None),
])
def test_side_intent(text, intent):
    assert nlu.side_intent(text) == intent


@pytest.mark.parametrize("text,expected", [
    ("mm-hmm", True), ("okay", True), ("haan ji", True), ("ಹೂಂ", True), ("ம்ம்", True), ("సరే", True),
    ("yes my son is helping", False), ("no", False), ("12 June", False),
])
def test_backchannel(text, expected):
    assert nlu.is_backchannel(text) is expected


@pytest.mark.parametrize("text,expected", [
    ("go on", True), ("yes, let's continue", True), ("aage badhiye", True), ("ಮುಂದುವರಿಸಿ", True),
    ("தொடருங்கள்", True), ("కొనసాగించండి", True), ("don't continue", False), ("hello", False),
])
def test_wants_continue(text, expected):
    assert nlu.wants_continue(text) is expected


# ------------------------------------------------------------------ over HTTP: record, tags, audit chain
def test_api_barge_in_digression_and_record():
    from tests.test_api import client

    c = client()
    cust = next(x for x in c.get("/api/customers").json() if x["name"] == "Ramesh Kumar")
    r = c.post("/api/calls", json={"customer_id": cust["id"], "language": "en"}).json()
    cid = r["call_id"]
    clauses = r["say"]["clauses"]
    assert len(clauses) > 5 and all(set(x) == {"text", "roman", "en"} for x in clauses)
    assert r["barge_in"] is True and r["digression"] is False
    notice = next(i for i, x in enumerate(clauses) if x["en"].startswith("We keep"))

    r = c.post(f"/api/calls/{cid}/turn", json={"text": "who are you?", "interrupted_at": notice}).json()
    assert r["digression"] is True and "automated" in r["say"]["en"]
    assert "To pick up where I left off: We keep" in r["say"]["en"]      # the rest of the notice, then consent
    r = c.post(f"/api/calls/{cid}/turn", json={"text": "okay"}).json()  # acknowledgement: never consent
    assert r["step"] == "consent" and "We keep" not in r["say"]["en"] and "Do you agree" in r["say"]["en"]
    r = c.post(f"/api/calls/{cid}/turn", json={"text": "yes"}).json()
    assert r["digression"] is False and r["step"] == "helper_check"
    assert c.post(f"/api/calls/{cid}/turn", json={"text": "x", "interrupted_at": -1}).status_code == 422
    c.post(f"/api/calls/{cid}/hangup")

    rec = c.get(f"/api/calls/{cid}").json()
    kinds = [(t["speaker"], t["kind"]) for t in rec["transcript"]]
    assert kinds[1:7] == [("customer", "digression"), ("agent", "digression"),
                          ("customer", "digression"), ("agent", "digression"),
                          ("customer", "kyc"), ("agent", "kyc")]   # "yes" answered the replayed consent question
    assert "talked over Astra at sentence" in rec["transcript"][1]["english"]
    assert rec["turn_taking"] == {"barge_ins": 1, "side_conversations": 3, "model_turns": 0,
                                  "model_replies_blocked": []}
    assert rec["consent"]["given"] and rec["audit"]["valid"] is True
