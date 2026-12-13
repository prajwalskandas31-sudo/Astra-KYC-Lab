"""The customer hears the shape of the call, why the helper question is asked, and "yes or no" only when useful.

  * after consent: "A few quick checks now, about two minutes."
  * the helper question gives its reason first and ends on the question itself
  * "Please say yes or no" is said once (with consent); later only on retries
  * before the address: "Last question."
"""

import pytest

from server import dialogue, prompts
from tests.test_turntaking import Convo

YESNO = "Please say yes or no"


def test_progress_and_helper_reason_after_consent():
    c = Convo()
    out = c.say("yes")
    assert out.startswith("Thank you. A few quick checks now, about two minutes.")
    assert "We note it in your record if someone is helping you." in out
    assert out.endswith("Is anyone helping you on this call, such as a family member?")
    assert YESNO not in out


def test_progress_said_even_without_the_helper_question():
    cust = {**Convo().cust}
    state, _ = dialogue.start(cust, {"name": "Astra Finance", "helper_check": False})
    state, utt, _ = dialogue.handle(state, cust, {"name": "Astra Finance", "helper_check": False}, "yes")
    assert "about two minutes" in utt["en"] and "date of birth" in utt["en"] and state["step"] == "dob"


def test_yes_or_no_said_once_then_only_on_retries():
    c = Convo()
    assert YESNO in c.utt["en"]                     # the consent question
    c.say("yes")
    assert YESNO not in c.utt["en"]
    out = c.say("banana")                           # unclear -> the hint comes back
    assert "Please just say yes, or no." in out and "Is anyone helping you" in out
    c.say("no")
    c.say("12 June 1978")
    out = c.say("5 8 3 1")
    assert "Your name in our records" in out and "yes, or no" not in out


def test_last_question_before_the_address_only():
    c = Convo().to_otp()
    c.say("5831")
    assert "Last question" not in c.utt["en"]
    out = c.say("yes")
    assert out.startswith("Last question. Your address in our records is")
    out = c.say("is this a fraud call?")             # a side question replays the address question, not "Last question"
    assert "Your address in our records" in out
    c.say("yes")
    assert c.state["status"] == dialogue.STATUS_COMPLETED


def test_last_question_after_a_name_correction_too():
    c = Convo().to_otp()
    c.say("5831")
    c.say("no, it is Ramesh Kumar Rao")
    out = c.say("yes")
    assert c.state["fields"]["name"] == "corrected" and "Last question." in out


@pytest.mark.parametrize("lang", prompts.LANGS)
def test_new_lines_exist_and_align_in_every_language(lang):
    for key, n in (("progress_start", 1), ("last_one", 1), ("helper_ask", 2)):
        u = prompts.line(key, lang, name="X", business="B")
        assert u["text"] and u["roman"] and len(u["clauses"]) == n, (key, lang)
    assert prompts.line("helper_ask", lang)["text"].rstrip().endswith("?"), lang   # ends on the question


@pytest.mark.parametrize("lang,yes", [("hi", "हाँ"), ("kn", "ಹೌದು")])
def test_signposting_in_hindi_and_kannada(lang, yes):
    c = Convo(lang=lang)
    c.say(yes)
    assert c.utt["text"] == prompts.join(prompts.line("thanks", lang), prompts.line("progress_start", lang),
                                         prompts.line("helper_ask", lang))["text"]
