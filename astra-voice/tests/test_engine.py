import pytest

from server import dialogue, nlu

RAMESH = {
    "name": "Ramesh Kumar", "language": "kn", "date_of_birth": "1978-06-12",
    "pan_last4": "4821", "address": "14 Station Road, Hubli",
}
BIZ = {"name": "Astra Finance", "otp": False, "helper_check": False}  # legacy flow; new steps tested in test_realworld.py


def run(customer, *turns):
    state, first = dialogue.start(customer, BIZ)
    utts = [first]
    for t in turns:
        if t is None:
            state, utt, _ = dialogue.handle(state, customer, BIZ, "", silence=True)
        else:
            state, utt, _ = dialogue.handle(state, customer, BIZ, t)
        utts.append(utt)
    return state, utts


# ------------------------------------------------------------ NLU
@pytest.mark.parametrize("text,expected", [
    ("yes", "yes"), ("haan ji", "yes"), ("ಹೌದು", "yes"), ("houdu", "yes"), ("हाँ सही है", "yes"),
    ("no", "no"), ("nahi", "no"), ("ಇಲ್ಲ", "no"), ("ಸರಿಯಿಲ್ಲ", "no"), ("sahi nahi hai", "no"),
    ("ಎಲ್ಲಾ ಸರಿ", "yes"), ("banana", None),
])
def test_yes_no(text, expected):
    assert nlu.yes_no(text) == expected


@pytest.mark.parametrize("text", [
    "12 June 1978", "12th of June 1978", "June 12 1978", "1978 June 12", "12/06/1978",
    "twelve june nineteen seventy eight", "12 06 1978", "06 12 1978", "12061978",
    "ಜೂನ್ 12 1978", "12 ಜೂನ್‌ನಲ್ಲಿ 1978", "१२ जून १९७८", "೧೨ ಜೂನ್ ೧೯೭೮",
    "one two zero six one nine seven eight",
])
def test_dob_match_any_order_any_language(text):
    result, heard = nlu.check_dob(text, "1978-06-12")
    assert result == "match", text
    assert heard["en"] == "12 June 1978"


def test_dob_cannot_be_brute_forced():
    assert nlu.check_dob("1 2 3 4 5 6 7 8 9 10 11 12 June 1978", "1978-06-12")[0] == "unclear"
    assert nlu.check_dob("12 13 June 1978", "1978-06-12")[0] == "unclear"
    assert nlu.check_dob("12 6 1 1978", "1978-06-12")[0] == "unclear"
    assert nlu.check_dob("12 June 1977 1978", "1978-06-12")[0] == "unclear"
    assert nlu.check_pan_last4("1234 4821", "4821")[0] == "unclear"


def test_dob_mismatch_and_unclear():
    assert nlu.check_dob("15 March 1990", "1978-06-12")[0] == "mismatch"
    assert nlu.check_dob("I don't know", "1978-06-12")[0] == "unclear"
    assert nlu.check_dob("12 June", "1978-06-12")[0] == "unclear"


@pytest.mark.parametrize("text", ["4821", "4 8 2 1", "four eight two one", "forty eight twenty one",
                                  "ನಾಲ್ಕು ಎಂಟು ಎರಡು ಒಂದು", "चार आठ दो एक","it ends with 4821"])
def test_pan(text):
    assert nlu.check_pan_last4(text, "4821")[0] == "match"


def test_pan_mismatch_unclear():
    assert nlu.check_pan_last4("1234", "4821")[0] == "mismatch"
    assert nlu.check_pan_last4("48", "4821")[0] == "unclear"


def test_handoff_and_language():
    assert nlu.wants_human("I want to talk to a person")
    assert nlu.wants_human("ಮನುಷ್ಯರ ಜೊತೆ ಮಾತಾಡಬೇಕು")
    assert nlu.wants_human("kisi insaan se baat karao")
    assert not nlu.wants_human("yes")
    assert nlu.requested_lang("speak in Hindi") == "hi"
    assert nlu.requested_lang("ಕನ್ನಡದಲ್ಲಿ ಮಾತಾಡಿ") == "kn"
    assert nlu.detect_lang("हाँ जी") == "hi"
    assert nlu.detect_lang("ಹೌದು") == "kn"
    assert nlu.detect_lang("haan ji sahi hai") == "hi"
    assert nlu.detect_lang("yes") is None


def test_correction_content():
    assert nlu.correction_content("No, it's 21 MG Road") == "21 MG Road"
    assert nlu.correction_content("ಇಲ್ಲ, 21 MG Road Hubli") == "21 MG Road Hubli"
    assert nlu.correction_content("नहीं, मेरा पता 21 MG Road, Patna है") == "21 MG Road, Patna"
    assert nlu.correction_content("nahi, mera naam Ramesh Gowda hai") == "Ramesh Gowda"


# ------------------------------------------------------------ flows
def test_happy_path_kannada():
    state, utts = run(RAMESH, "ಹೌದು", "12 ಜೂನ್ 1978", "ಹೌದು", "ಹೌದು")
    assert state["status"] == "Completed"
    assert state["consent_at"]
    assert state["verification"].startswith("Passed (date")
    assert state["fields"] == {"name": "confirmed", "address": "confirmed"}
    assert "ನಮಸ್ಕಾರ" in utts[0]["text"]
    assert "12 ಜೂನ್ 1978" in utts[2]["text"]  # date repeated back


def test_refused():
    state, _ = run(RAMESH, "ಬೇಡ")
    assert state["status"] == "Refused"


def test_dob_mismatch_then_pan_pass():
    state, utts = run(RAMESH, "yes", "1 January 1980", "4821", "yes", "yes")
    assert state["status"] == "Completed"
    assert "PAN" in state["verification"]


def test_identity_fail_twice_needs_human():
    state, _ = run(RAMESH, "yes", "1 January 1980", "1111")
    assert state["status"] == "Needs human"
    assert state["verification"].startswith("Failed")


def test_address_correction_repeat_back():
    state, utts = run(RAMESH, "yes", "12 June 1978", "yes", "No, it's 21 MG Road Hubli", "yes")
    assert state["status"] == "Completed"
    assert state["corrections"][0]["new"] == "21 MG Road Hubli"
    assert state["fields"]["address"] == "corrected"
    assert "21 MG Road Hubli" in utts[4]["en"]  # repeated back before saving


def test_correction_via_capture_step():
    state, utts = run(RAMESH, "yes", "12 June 1978", "no", "Ramesh K Gowda", "yes", "yes")
    assert state["corrections"][0] == {**state["corrections"][0], "field": "name", "new": "Ramesh K Gowda"}
    assert state["status"] == "Completed"


def test_unclear_never_hangs_up_offers_choices():
    state, utts = run(RAMESH, "banana", "banana", "banana")
    assert "Please just say yes, or no." in utts[2]["en"]  # 2nd failure -> yes/no options
    assert "What would you like?" in utts[3]["en"]       # 3rd -> options, the call stays open
    assert state["status"] == "In progress"


def test_silence_three_times_no_answer():
    state, utts = run(RAMESH, None, None)
    assert "couldn't hear" in utts[1]["en"]
    assert "Are you still there?" in utts[2]["en"]
    assert state["status"] == "In progress"
    state, _ = run(RAMESH, None, None, None)
    assert state["status"] == "No answer"


def test_silence_counter_resets_on_speech():
    state, _ = run(RAMESH, None, "yes", None)
    assert state["status"] == "In progress"


def test_human_handoff_any_step():
    state, _ = run(RAMESH, "yes", "talk to a human please")
    assert state["status"] == "Needs human"


def test_language_switch_on_reply():
    state, utts = run(RAMESH, "haan ji")
    assert state["lang"] == "hi"
    assert state["step"] == "dob"
    assert "हिंदी" in utts[1]["text"]


def test_explicit_language_request():
    state, utts = run(RAMESH, "English please")
    assert state["lang"] == "en"
    assert state["step"] == "consent"


def test_low_confidence_reasks():
    state, _ = dialogue.start(RAMESH, BIZ)
    state, utt, note = dialogue.handle(state, RAMESH, BIZ, "yes", confidence=0.2)
    assert state["step"] == "consent" and "confidence" in note


# ------------------------------------------------------------ hardening
def test_repeat_request_does_not_count_as_failure():
    state, utts = run(RAMESH, "what?", "ಏನಂದ್ರಿ", "hello?", "yes")
    assert state["step"] == "dob" and state["fails"] == 0
    assert "recorded call" in utts[1]["en"]


def test_person_alone_is_not_handoff():
    assert not nlu.wants_human("yes I am the right person")
    assert nlu.wants_human("I want to speak to a real person")
    assert nlu.wants_human("connect me to someone")
    assert nlu.wants_human("customer care")


@pytest.mark.parametrize("text", ["ಹನ್ನೆರಡು ಜೂನ್ 1978", "बारह जून 1978", "12 June 78", "12 06 78", "hanneradu June 1978"])
def test_indic_number_words_and_two_digit_years(text):
    assert nlu.check_dob(text, "1978-06-12")[0] == "match", text


def test_repeating_record_value_counts_as_yes():
    state, _ = run(RAMESH, "yes", "12 June 1978", "Ramesh Kumar", "yes")
    assert state["fields"]["name"] == "confirmed" and state["status"] == "Completed"


def test_no_language_switch_while_dictating_correction():
    state, _ = run(RAMESH, "ಹೌದು", "12 ಜೂನ್ 1978", "ಹೌದು", "ಇಲ್ಲ", "21 MG Road Hindi Colony Hubli", "ಹೌದು")
    assert state["lang"] == "kn"
    assert state["corrections"][0]["new"] == "21 MG Road Hindi Colony Hubli"


def test_long_text_is_truncated():
    state, _ = dialogue.start(RAMESH, BIZ)
    state, _, _ = dialogue.handle(state, RAMESH, BIZ, "yes " + "x" * 5000)
    assert state["step"] == "dob"
