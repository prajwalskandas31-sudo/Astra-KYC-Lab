"""Astra tells the customer how to say their date of birth ("03 June 2000"), in every language,
and understands that format however it is spoken or transcribed."""
import pytest

from server import nlu, prompts


@pytest.mark.parametrize("lang", prompts.LANGS)
def test_the_first_dob_question_gives_the_format_in_every_language(lang):
    said = prompts.line("dob_ask", lang)
    assert "03" in said["text"] and "2000" in said["text"]
    assert "03 June 2000" in said["en"]
    assert "1990" not in prompts.line("dob_rephrase", lang)["text"]


@pytest.mark.parametrize("lang", prompts.LANGS)
def test_the_example_itself_is_understood(lang):
    """Whatever the customer repeats back from Astra's own example parses as 3 June 2000."""
    example = prompts.format_date(3, 6, 2000)[lang].replace("3 ", "03 ", 1)
    assert nlu.check_dob(example, "2000-06-03")[0] == "match"


@pytest.mark.parametrize("said", [
    "03 June 2000", "zero three June two thousand", "0 3 June 2000", "oh three june 2000",
    "ಸೊನ್ನೆ ಮೂರು ಜೂನ್ ಎರಡು ಸಾವಿರ", "03 ಜೂನ್ 2000", "शून्य तीन जून 2000",
    "zero three zero six two thousand", "0 3 0 6 2 0 0 0", "03-06-2000",
])
def test_a_spoken_leading_zero_is_part_of_the_day(said):
    assert nlu.check_dob(said, "2000-06-03")[0] == "match"


def test_leading_zeros_do_not_widen_what_matches():
    assert nlu.check_dob("30 June 2000", "2000-06-03")[0] == "mismatch"
    assert nlu.check_dob("zero three June 2001", "2000-06-03")[0] == "mismatch"
    # listing extra numbers still never brute-forces a match
    assert nlu.check_dob("0 3 4 June 2000", "2000-06-03")[0] == "unclear"


# "Is anyone helping you on this call?" -> "just me" is the natural answer, not "no".
from server import dialogue  # noqa: E402

_CUST = {"name": "Ramesh Kumar", "language": "kn", "date_of_birth": "2000-06-03", "pan_last4": "4821", "address": "x"}
_BIZ = {"name": "Astra Finance", "otp": False, "helper_check": True}
_YES = {"kn": "ಹೌದು", "hi": "हाँ", "en": "yes", "ta": "ஆமாம்", "te": "అవును", "mr": "हो", "bn": "হ্যাঁ"}


def _helper_answer(lang, said):
    cust = dict(_CUST, language=lang)
    st, _ = dialogue.start(cust, _BIZ)
    st, _, _ = dialogue.handle(st, cust, _BIZ, _YES[lang])
    assert st["step"] == "helper_check"
    st, utt, note = dialogue.handle(st, cust, _BIZ, said)
    return st, utt, note


@pytest.mark.parametrize("lang,said", [
    ("kn", "ನಾನು ಒಬ್ಬನೇ"), ("kn", "ನಾನೇ"), ("kn", "ನಾನು ಮಾತ್ರ"), ("hi", "मैं अकेला हूँ"), ("hi", "सिर्फ़ मैं"),
    ("en", "just me"), ("en", "only me"), ("en", "I am alone"), ("ta", "நான் மட்டும்"), ("te", "నేను ఒక్కడినే"),
    ("mr", "मी एकटा आहे"), ("bn", "আমি একা"),
])
def test_just_me_means_nobody_is_helping(lang, said):
    st, utt, note = _helper_answer(lang, said)
    assert note == "No helper on the call" and st["step"] == "dob"
    assert "03" in utt["text"]   # and the date question comes with its example


@pytest.mark.parametrize("lang,said", [("kn", "ನನ್ನ ಮಗ"), ("en", "just me and my son"), ("en", "yes")])
def test_a_real_helper_is_still_recorded(lang, said):
    _, _, note = _helper_answer(lang, said)
    assert note.startswith("Assisted call")


def test_a_bare_i_is_still_asked_again():
    _, _, note = _helper_answer("kn", "ನಾನು")
    assert note == "Unclear"
