"""A side question is answered, then the paused question is asked again (no "Shall we continue?").

The transcript from the finale that went wrong:
  Astra: 'Is anyone helping you on this call?'   Customer: 'wait, is this a fraud call?'
  Astra: reassures + 'Shall we continue?'        Customer: 'okay' ... 'no'
  Astra: offered a callback (wrong)              Customer: '12 June 1978'
  Astra: 'Sorry, I didn't understand.' (wrong)
Now: Astra reassures, bridges, and asks the helper question again; 'okay' only acknowledges; 'no' answers the
helper question; the date of birth is taken. Same in English, Hindi and Kannada.
"""

import pytest

from server import dialogue
from tests.test_turntaking import Convo

TRANSCRIPTS = {
    "en": ["yes", "wait, is this a fraud call?", "okay", "no", "12 June 1978"],
    "hi": ["हाँ", "रुकिए, क्या यह फ्रॉड कॉल है?", "ठीक है", "नहीं", "12 जून 1978"],
    "kn": ["ಹೌದು", "ಒಂದು ನಿಮಿಷ, ಇದು ಫ್ರಾಡ್ ಕಾಲ್ ಆ?", "ಸರಿ", "ಇಲ್ಲ", "12 ಜೂನ್ 1978"],
}
HELPER_Q = "Is anyone helping you on this call"
NEVER = ("Shall we continue", "call you back later", "didn't understand", "go back to your KYC")


@pytest.mark.parametrize("lang", sorted(TRANSCRIPTS))
def test_fraud_question_at_helper_step_then_answers(lang):
    consent, fraud, okay, no, dob = TRANSCRIPTS[lang]
    c = Convo(lang=lang)
    c.say(consent)
    assert c.state["step"] == "helper_check"

    out = c.say(fraud)
    assert "never ask for your bank OTP" in out           # reassured
    assert "To pick up where I left off:" in out          # short bridge
    assert out.rstrip().endswith("such as a family member?") and HELPER_Q in out   # the paused question itself
    assert not any(n in out for n in NEVER), out
    assert c.state["step"] == "helper_check" and c.state["status"] == dialogue.STATUS_IN_PROGRESS

    out = c.say(okay)                                     # acknowledges the reassurance; not a "yes, someone helps"
    assert HELPER_Q in out and not any(n in out for n in NEVER), out
    assert c.state["assisted"] is None and c.state["step"] == "helper_check"

    out = c.say(no)                                       # answers the helper question
    assert c.state["step"] == "dob" and c.state["assisted"] is None and not c.side
    assert "date of birth" in out and not any(n in out for n in NEVER), out
    assert not c.state["callback"]

    out = c.say(dob)
    assert "12 June 1978" in out and "matches" in out, out
    assert c.state["step"] == "otp" and c.state["verification"].startswith("Passed")
    assert c.state["status"] == dialogue.STATUS_IN_PROGRESS and not c.state["callback"]


@pytest.mark.parametrize("q", ["who are you?", "why are you calling?", "is my data safe?", "what is this about?"])
def test_any_side_question_replays_the_paused_question(q):
    c = Convo()
    c.say("yes")
    out = c.say(q)
    assert c.side and HELPER_Q in out and "Shall we continue" not in out, out
    c.say("yes")                                          # the question was just asked: this answers it
    assert c.state["step"] == "dob" and c.state["assisted"] is not None and not c.side


def test_wait_does_not_replay_and_yes_resumes():
    c = Convo()
    c.say("yes")
    out = c.say("hold on")
    assert "take your time" in out and HELPER_Q not in out   # "wait": the customer says when to go on
    assert c.state["digression"]["awaiting"] == "resume"
    out = c.say("yes")                                    # "yes, go on" resumes, never answers the helper question
    assert out.startswith("To pick up where I left off:") and HELPER_Q in out
    assert c.state["assisted"] is None and c.state["step"] == "helper_check" and not c.side


def test_yes_after_shall_we_continue_resumes_not_answers():
    c = Convo()
    c.say("yes")
    c.say("wait")
    c.say("", silence=True)                               # "sorry, couldn't hear you. Shall we continue?"
    assert c.utt["en"].endswith("?") and c.state["digression"]["awaiting"] == "resume"
    out = c.say("yes")
    assert HELPER_Q in out and c.state["assisted"] is None and c.state["step"] == "helper_check"


def test_name_and_address_answered_after_side_question():
    c = Convo().to_otp()
    c.say("5831")
    assert c.state["step"] == "confirm_name"
    out = c.say("are you a robot?")
    assert "Ramesh Kumar" in out and "Shall we continue" not in out
    c.say("okay")
    assert c.state["fields"]["name"] == "pending"
    c.say("yes")
    assert c.state["fields"]["name"] == "confirmed" and c.state["step"] == "confirm_address"
    c.say("is this a fraud call?")
    c.say("yes")
    assert c.state["fields"]["address"] == "confirmed" and c.state["status"] == dialogue.STATUS_COMPLETED


@pytest.mark.parametrize("lang,dob", [("en", "12 June 1978"), ("hi", "12 जून 1978"), ("kn", "12 ಜೂನ್ 1978")])
def test_date_of_birth_accepted_during_callback_offer(lang, dob):
    c = Convo(lang=lang)
    c.say({"en": "yes", "hi": "हाँ", "kn": "ಹೌದು"}[lang])
    c.say({"en": "no", "hi": "नहीं", "kn": "ಇಲ್ಲ"}[lang])
    assert c.state["step"] == "dob"
    c.say("wait")
    c.say({"en": "no", "hi": "नहीं", "kn": "ಇಲ್ಲ"}[lang])   # not ready -> "call you back later instead?"
    assert c.state["digression"]["awaiting"] == "callback_offer"
    out = c.say(dob)
    assert "matches" in out and c.state["step"] == "otp" and not c.state["callback"], out


def test_call_code_accepted_during_callback_offer():
    c = Convo().to_otp()
    c.say("wait")
    c.say("no")
    assert c.state["digression"]["awaiting"] == "callback_offer"
    c.say("5 8 3 1")
    assert c.state["otp"]["status"] == "matched" and c.state["step"] == "confirm_name" and not c.state["callback"]


def test_transcript_over_the_api_without_keys():
    from tests.test_api import client

    c = client()
    cust = next(x for x in c.get("/api/customers").json() if x["name"] == "Ramesh Kumar")
    cid = c.post("/api/calls", json={"customer_id": cust["id"], "language": "en"}).json()["call_id"]
    said = []
    for t in TRANSCRIPTS["en"]:
        r = c.post(f"/api/calls/{cid}/turn", json={"text": t})
        assert r.status_code == 200, r.text
        said.append(r.json()["say"]["en"])
    assert HELPER_Q in said[1] and HELPER_Q in said[2]
    assert not any(n in s for s in said for n in NEVER), said
    assert r.json()["step"] == "otp" and r.json()["status"] == dialogue.STATUS_IN_PROGRESS
