"""Human-like conversation: Astra never hangs up on her own while the customer is
talking, reads how the customer feels, answers everyday questions, understands
English words spoken in Indian scripts, and (optionally) lets a conversation
model handle open, off-script talk."""

from server import brain, dialogue, llm, nlu

from test_turntaking import Convo


# ------------------------------------------------------------------ never hangs up on its own
def test_kannada_call_from_the_field_never_ends_by_itself():
    """A real call: unclear side remarks and 'what details?' in Kannada with English loanwords."""
    c = Convo(lang="kn")
    c.say("ಹೌದು")                              # yes, consent
    for text in ("ಯಾವ ಡೀಟೇಲ್ಸ್ ಬೇಕು?",          # which details do you need?
                 "ಡು ಯು ವಾಂಟ್ ಎನಿ ಡೀಟೇಲ್ಸ್",     # do you want any details
                 "ಹ್ಮ್ಮ್ ಅದು ಇದು ಗೊತ್ತಿಲ್ಲ ಬಿಡಿ",
                 "ಅಯ್ಯೋ ಏನೋ ಗೊತ್ತಿಲ್ಲ",
                 "ಸರಿ ಸರಿ ನೋಡೋಣ",
                 "ಏನು ಹೇಳ್ತಿದ್ದೀರಾ ನೀವು"):
        c.say(text)
        assert c.state["status"] == dialogue.STATUS_IN_PROGRESS, (text, c.note)
    assert nlu.tokens("ಯಾವ ಡೀಟೇಲ್ಸ್ ಬೇಕು")[1] == "details"
    c.say("ಕಾಲ್ ಕಟ್ ಮಾಡಿ")                       # "cut the call" -> only now it ends
    assert c.state["status"] == dialogue.STATUS_REFUSED


def test_which_details_is_answered_not_marked_unclear():
    c = Convo()
    c.say("yes")
    out = c.say("what details do you need?")
    assert "date of birth" in out and "never your bank details" in out
    assert c.side and c.state["status"] == dialogue.STATUS_IN_PROGRESS


def test_many_unclear_answers_offer_choices_and_the_customer_picks():
    c = Convo()
    for _ in range(3):
        c.say("banana")
    assert "What would you like?" in c.utt["en"]
    assert c.say("yes").startswith("To pick up where I left off")
    assert c.state["step"] == "consent"


def test_choices_staff_callback():
    c = Convo()
    for _ in range(3):
        c.say("banana")
    c.say("call me later")
    assert c.state["status"] == dialogue.STATUS_CALLBACK


def test_cut_the_call_phrases_end_the_call():
    for text in ("cut the call", "phone rakh do", "कॉल काटो", "ಕಾಲ್ ಕಟ್ ಮಾಡಿ", "disconnect please"):
        c = Convo()
        c.say("yes")
        c.say(text)
        assert c.state["status"] == dialogue.STATUS_REFUSED, text


# ------------------------------------------------------------------ emotions
def test_moods():
    assert brain.mood("why do you keep calling again and again, how many times") == "angry"
    assert brain.mood("is this a fraud call? i am scared") in ("worried",)
    assert brain.mood("I don't understand") == "confused"
    assert brain.mood("I am driving, be quick") == "busy"
    assert brain.mood("my father passed away yesterday") == "sad"
    assert brain.mood("yes") is None


def test_angry_customer_gets_an_apology_once():
    c = Convo()
    out = c.say("how many times will you people call me, yes go on")
    assert out.startswith("I'm really sorry for the trouble.")
    assert c.state["mood"] == "angry" and c.state["moods"][-1]["mood"] == "angry"
    out = c.say("how many times, I said no helper")
    assert not out.startswith("I'm really sorry")        # not repeated like a script


def test_sad_customer_is_offered_another_time():
    c = Convo()
    c.say("yes")
    out = c.say("my father passed away yesterday")
    assert "call you back later?" in out
    c.say("yes")
    assert c.state["status"] == dialogue.STATUS_CALLBACK


def test_sad_customer_can_still_go_on():
    c = Convo()
    c.say("yes")
    c.say("my mother is in hospital")
    out = c.say("no")
    assert out.startswith("No problem, take your time.")
    assert c.say("yes").startswith("To pick up where I left off")


# ------------------------------------------------------------------ everyday questions
def test_pleasantries_are_answered_and_the_call_moves_on():
    c = Convo()
    c.say("yes")
    out = c.say("how are you?")
    assert out.startswith("I am doing well") and not c.side
    assert c.state["step"] == "helper_check"


def test_time_question():
    c = Convo()
    c.say("yes")
    out = c.say("what is the time now?")
    assert "right now" in out and c.side


def test_kyc_questions_have_real_answers():
    for q, needle in (("why is kyc needed?", "KYC"), ("is there any fee for this?", ""),
                      ("where did you get my number?", ""), ("is my data safe?", "")):
        c = Convo()
        c.say("yes")
        out = c.say(q)
        assert c.side and "good question" not in out, q
        assert needle in out


def test_side_questions_replay_the_question_not_a_checkin():
    c = Convo()
    c.say("yes")
    a = c.say("why is kyc needed?")
    b = c.say("is my data safe?")
    for out in (a, b):
        assert "Is anyone helping you on this call" in out and "continue" not in out.lower(), out


def test_checkins_vary():
    c = Convo()
    c.say("yes")
    c.say("wait")
    a = c.say("", silence=True)
    b = c.say("please speak slowly")
    assert a.split(". ")[-1] != b.split(". ")[-1]


# ------------------------------------------------------------------ conversation model (fake)
class FakeModel:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.seen = []

    def converse(self, ctx):
        self.seen.append(ctx)
        return self.replies.pop(0) if self.replies else None


def _r(intent, reply="", ask=False, mood="calm"):
    return {"intent": intent, "reply": reply, "reply_roman": reply, "reply_en": reply,
            "asks_to_continue": ask, "mood": mood}


def test_model_handles_small_talk_then_resumes():
    m = FakeModel(_r("side_reply", "Oh, Bengaluru rain is something! Hope you're staying dry. Shall we carry on?", True))
    c = Convo(model=m)
    c.say("yes")
    out = c.say("it is raining so heavily here in bangalore today")
    assert "Bengaluru rain" in out and c.side
    assert c.state["model_turns"] == 1
    assert c.say("yes").startswith("To pick up where I left off")
    assert c.state["step"] == "helper_check"


def test_model_never_sees_the_record_or_digits():
    m = FakeModel(_r("side_reply", "Sure."))
    c = Convo(model=m)
    c.say("yes")
    c.say("my cousin's number is 9876543210 anyway what's up")
    ctx = m.seen[-1]
    assert "9876543210" not in llm.scrub(ctx["said"])
    flat = repr(ctx)
    assert "1978" not in flat and "4821" not in flat and "Station Road" not in flat


def test_model_not_used_for_sms_code():
    m = FakeModel(_r("side_reply", "x"))
    c = Convo(model=m).to_otp()
    c.say("hmm let me look at my phone messages here")
    assert m.seen == []


def test_model_failure_falls_back_to_offline():
    class Broken:
        def converse(self, ctx):
            raise RuntimeError("network")
    c = Convo(model=Broken())
    c.say("yes")
    c.say("blah blah something odd")
    assert c.state["status"] == dialogue.STATUS_IN_PROGRESS


def test_model_kyc_answer_falls_through_to_the_rule_engine():
    m = FakeModel(_r("kyc_answer"))
    c = Convo(model=m)
    c.say("yes")
    c.say("nobody else is here with me right now")
    assert c.state["step"] in ("helper_check", "dob")


def test_model_stop_intent_ends_only_when_customer_wants():
    m = FakeModel(_r("stop"))
    c = Convo(model=m)
    c.say("yes")
    c.say("I really have had enough of this conversation")
    assert c.state["status"] == dialogue.STATUS_REFUSED


def test_model_reply_with_digits_is_rejected():
    assert not llm._safe_reply(_r("side_reply", "Please read 123456 to me"))
    assert llm._safe_reply(_r("side_reply", "Sure, take your time."))
