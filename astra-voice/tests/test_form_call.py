"""Staff ring a customer for form help (Customers > 'Calls follow: Form filling help'): Astra opens with
"which form do you have?" instead of the "form or KYC?" menu, and understands the answer however it is said."""
import pytest

from server import form_agent

BIZ = {"name": "Astra Finance"}
CUST = {"name": "Ramesh Kumar", "language": "kn", "date_of_birth": "1990-01-15"}


def _form(i, code, title):
    return {"id": i, "code": code, "title": title, "serial": None,
            "fields": [{"n": 1, "label": "Name", "kind": "name", "help": ""}, {"n": 2, "label": "Date", "kind": "date", "help": ""}]}


FORMS = [_form("f1", "A", "Account Opening Form"), _form("f2", "B", "Cash Deposit Slip"), _form("f3", "C", "Cash Withdrawal Slip")]


def _say(said, lang="kn", forms=FORMS):
    cust = dict(CUST, language=lang)
    st, _ = form_agent.start(cust, BIZ, forms, pick_form=True)
    return form_agent.handle(st, cust, BIZ, forms, said)


@pytest.mark.parametrize("lang", ["kn", "hi", "ta", "te", "en"])
def test_astra_opens_by_asking_which_form(lang):
    st, utt = form_agent.start(dict(CUST, language=lang), BIZ, FORMS, pick_form=True)
    assert st["step"] == "form_select" and st["lang"] == lang
    assert "calling to help you fill in your form" in utt["en"] and "Which form do you have?" in utt["en"]
    assert "Sure," not in utt["en"] and "OTP" in utt["en"]   # the safety line is always said


def test_with_one_form_astra_goes_straight_into_it():
    st, utt = form_agent.start(CUST, BIZ, FORMS[:1], pick_form=True)
    assert st["step"] == "form_fill" and "Form A, Account Opening Form" in utt["en"]


def test_the_customer_calling_us_still_gets_the_menu():
    st, utt = form_agent.start(CUST, BIZ, FORMS)
    assert st["step"] == "menu"


@pytest.mark.parametrize("said,form", [
    ("ಫಾರ್ಮ್ ಬಿ", "f2"), ("cash deposit", "f2"), ("ಕ್ಯಾಶ್ ಡೆಪಾಸಿಟ್", "f2"), ("ಡೆಪಾಸಿಟ್ ಸ್ಲಿಪ್", "f2"),
    ("डिपॉज़िट स्लिप", "f2"), ("டெபாசிட்", "f2"), ("డిపాజిట్ స్లిప్", "f2"), ("ಅಕೌಂಟ್ ಓಪನಿಂಗ್", "f1"),
    ("ವಿತ್‌ಡ್ರಾಯಲ್", "f3"), ("ಎರಡನೇದು", "f2"), ("ಮೊದಲನೇದು", "f1"), ("the third one", "f3"),
])
def test_the_form_is_understood_however_it_is_named(said, form):
    st, _, note = _say(said)
    assert st["form_id"] == form and st["step"] == "form_fill", note


def test_a_vague_answer_asks_between_the_forms_that_fit():
    st, utt, note = _say("ಕ್ಯಾಶ್")
    assert st["step"] == "form_select" and st["form_choices"] == ["f2", "f3"]


@pytest.mark.parametrize("said", ["ನನಗೆ ಗೊತ್ತಿಲ್ಲ", "ಹೌದು", "pizza"])
def test_unrelated_words_pick_no_form(said):
    st, _, _ = _say(said)
    assert st["form_id"] is None


def test_answering_is_consent_but_stop_is_not():
    st, _, _ = _say("ಫಾರ್ಮ್ ಬಿ")
    assert st.get("consent_at")
    st, _, note = _say("ನಿಲ್ಲಿಸಿ")
    assert not st.get("consent_at") and st["ended"]
