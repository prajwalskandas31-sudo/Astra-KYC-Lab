"""Form helper: reading the PDFs, finding the box, explaining it, and the API around it."""

import string
from pathlib import Path

import pytest

from server import form_agent as fa
from server import form_prompts as fp
from server import forms, telephony
from tests.test_api import client, sms_code

FIX = Path(__file__).parent / "fixtures"
A_PDF, B_PDF = FIX / "Form_A_Account_Opening.pdf", FIX / "Form_B_Deposit_Withdrawal.pdf"
A = {"id": "fa", **forms.parse_pdf(A_PDF.read_bytes())}
B = {"id": "fb", **forms.parse_pdf(B_PDF.read_bytes())}


class Phone:
    """A caller talking to the form helper."""

    def __init__(self, lang="en", form="form a", model=None, name="Ramesh"):
        self.cust, self.model = {"name": name, "language": lang}, model
        self.s, self.utt = fa.start(self.cust, "Astra Finance", [A, B])
        if form:
            self.say("option 1")
            self.say(form)
            assert self.s["step"] == "form_fill", self.utt["en"]

    def say(self, text="", **kw):
        self.s, self.utt, self.note = fa.handle(self.s, self.cust, "Astra Finance", [A, B], text, silence=not text,
                                                model=self.model, **kw)
        return self.utt["en"]


# ---------------------------------------------------------------- PDFs
def test_both_forms_are_read_completely():
    assert (A["code"], A["title"], len(A["fields"])) == ("A", "Account Opening", 24)
    assert (B["code"], len(B["fields"])) == ("B", 21)
    for form in (A, B):
        assert [f["n"] for f in form["fields"]] == list(range(1, len(form["fields"]) + 1))
        assert not [f["label"] for f in form["fields"] if f["kind"] == "generic"]
    assert [o["label"] for o in A["fields"][17]["options"]] == ["Aadhaar", "PAN", "Passport", "Voter ID"]
    assert A["fields"][20]["label"] == "Relationship" and A["fields"][21]["section"] == "DECLARATION"
    assert B["fields"][13]["kind"] == "notes"


def test_two_boxes_on_one_line_and_bad_files():
    f = forms.parse_text("Form C: Loan\nDETAILS\n1. Name 2. City\n3. Type (a) Home (b) Car\n4. Shoe size")["fields"]
    assert [x["label"] for x in f] == ["Name", "City", "Type", "Shoe size"]
    assert [o["label"] for o in f[2]["options"]] == ["Home", "Car"] and f[3]["kind"] == "generic"
    for bad in (b"hello", b"%PDF-1.4 broken"):
        with pytest.raises(forms.FormError):
            forms.parse_pdf(bad)
    with pytest.raises(forms.FormError):
        forms.parse_text("A letter\nwith no boxes")


def test_rupees_in_words():
    assert forms.rupees_in_words(5000) == "FIVE THOUSAND RUPEES ONLY"
    assert forms.rupees_in_words(125250) == "ONE LAKH TWENTY FIVE THOUSAND TWO HUNDRED FIFTY RUPEES ONLY"


# ---------------------------------------------------------------- lines
def test_every_line_in_every_form_language_with_same_placeholders():
    names = lambda s: {n for _, n, _, _ in string.Formatter().parse(s) if n}
    for key, by_lang in fp.F.items():
        assert set(by_lang) == set(fp.FORM_LANGS), key
        assert len({frozenset(names(t)) for t in by_lang.values()}) == 1, key
    for form in (A, B):
        for f in form["fields"]:
            assert f"h_{f['kind']}" in fp.F
            assert all(o["label"].lower() in fp.OPTIONS for o in f["options"])


def test_romanised_lines_are_latin():
    for key, by_lang in fp.F.items():
        for lang in fp.FORM_LANGS:
            assert not any("ऀ" <= c <= "ൿ" for c in fp.romanise(by_lang[lang])), (key, lang)
    assert fp.romanise("नंबर बताइए।") == "nanbar bataaie."


# ---------------------------------------------------------------- conversation
def test_walk_through_whole_form_then_close():
    p = Phone()
    assert "Number 1, Full name" in p.say("start")
    for n in range(2, 25):
        assert f"Number {n}," in p.say("next")
    assert "last number" in p.say("done")
    p.say("no")
    assert p.s["ended"] and p.s["status"] == "Completed" and p.s["explained"] == list(range(1, 25))


@pytest.mark.parametrize("lang,text,n", [
    ("en", "number five", 5), ("en", "what about 18", 18), ("en", "number to", 2), ("en", "twenty one", 21),
    ("en", "the second one", 2), ("en", "no, not 5, 6", 6), ("en", "where do I sign", 24),
    ("en", "what is nominee", 20), ("en", "12th", 12),
    ("hi", "नंबर पाँच", 5), ("hi", "बीस नंबर में क्या लिखना है", 20), ("hi", "do", 2), ("hi", "हस्ताक्षर कहाँ करना है", 24),
    ("hi", "तीसरा", 3), ("hi", "number बारह", 12),
    ("kn", "ಐದು", 5), ("kn", "5ನೇ ಸಂಖ್ಯೆ", 5), ("kn", "ಐದನೇ", 5), ("kn", "ಇಪ್ಪತ್ತು", 20), ("kn", "ಸಹಿ ಎಲ್ಲಿ", 24),
    ("kn", "hannondu", 11), ("kn", "ನಂಬರ್ ಫೈವ್", 5), ("hi", "नंबर सेवन", 7),
    ("ta", "எண் ஐந்து", 5), ("ta", "கையெழுத்து", 24), ("ta", "ஐந்தாவது", 5),
    ("te", "నంబర్ ఐదు", 5), ("te", "సంతకం ఎక్కడ", 24), ("te", "పదకొండు", 11),
])
def test_finds_the_box(lang, text, n):
    p = Phone(lang)
    assert f"Number {n}," in p.say(text), (p.utt["en"], p.note)
    assert p.s["lang"] == lang


@pytest.mark.parametrize("lang,word", [("en", "next"), ("en", "done"), ("kn", "ನೆಕ್ಸ್ಟ್"), ("hi", "नेक्स्ट"), ("hi", "आगे"), ("hi", "लिख लिया"), ("hi", "हो गया"),
                                       ("kn", "ಮುಂದೆ"), ("kn", "ಆಯ್ತು"), ("ta", "அடுத்து"), ("te", "తర్వాత"), ("te", "అయిపోయింది")])
def test_next_in_each_language(lang, word):
    p = Phone(lang)
    p.say("3")
    assert "Number 4," in p.say(word), p.note


@pytest.mark.parametrize("lang,text,code", [("en", "B", "fb"), ("en", "I have a form B", "fb"), ("en", "deposit form", "fb"),
                                            ("en", "account opening", "fa"), ("hi", "फॉर्म बी", "fb"), ("hi", "पैसे जमा करना है", "fb"),
                                            ("kn", "ಫಾರ್ಮ್ ಎ", "fa"), ("kn", "ಖಾತೆ", "fa"), ("ta", "பணம்", "fb"), ("te", "డబ్బు", "fb")])
def test_chooses_the_form(lang, text, code):
    assert Phone(lang, text).s["form_id"] == code


def test_switch_form_and_number_not_on_form():
    p = Phone()
    assert "only numbers 1 to 24" in p.say("number 60")
    assert "Form B" in p.say("sorry, I have form B") and p.s["cur"] is None
    assert "500 rupee notes" in p.say("14")


def test_choices_and_amount_in_words():
    p = Phone()
    assert "C, Fixed deposit: money kept" in p.say("15")
    assert "money kept for a fixed time" in p.say("what is fixed deposit")
    assert p.s["cur"] == 15
    assert "Tick every one" in p.say("17")
    p = Phone(form="form b")
    p.say("9")
    assert "FIVE THOUSAND RUPEES ONLY" in p.say("5,000")
    assert "TWO LAKH RUPEES ONLY" in p.say("2 lakh rupees")
    assert "1500" in (p.say("8"), p.say("1500 rupees"))[1]


def test_private_numbers_are_refused_and_not_stored():
    p = Phone(form="form b")
    p.say("4")
    for said in ("my account number is 123456789012", "one two three four five six seven eight nine", "my otp is 4821"):
        assert fa.safe_transcript(said, p.s)[1]
        assert "do not tell me that number" in p.say(said)
        assert p.s["cur"] == 4
    assert not fa.safe_transcript("number 12 pin code", p.s)[1]
    p.say("9")
    assert not fa.safe_transcript("1,25,000", p.s)[1]


def test_skip_previous_example_repeat_wait():
    p = Phone()
    p.say("14")
    assert "leave that one blank" in p.say("I don't have email") and p.s["cur"] == 15 and p.s["skipped"] == [14]
    assert "Number 14," in p.say("go back")
    assert "Number 12," in p.say("12")
    assert "not your ATM PIN" in p.say("again")
    p.say("1")
    assert p.say("give me an example") == "For example: RAMESH KUMAR."
    assert "Take your time" in p.say("one minute please") and p.s["cur"] == 1
    assert "Number 1," in p.say("I don't understand")


def test_silence_while_writing_does_not_hang_up():
    p = Phone()
    p.say("9")
    for _ in range(5):
        p.say()
        assert not p.s["ended"]
    p.say()
    assert p.s["ended"] and p.s["status"] == "Completed"


def test_interruptions_resume_or_jump():
    p = Phone()
    p.say("18")
    total = len(p.utt["clauses"])
    p.say("hmm", interrupted_at=2)
    assert p.s["turn_kind"] == "backchannel" and len(p.utt["clauses"]) == total - 2
    assert "Number 3," in p.say("number 3", interrupted_at=1)


def test_opening_menu_as_the_customer_hears_it():
    p = Phone(form=None)
    assert p.utt["en"] == "Hello Ramesh, this is Astra from Astra Finance. This call is recorded. How can I help you?"
    said = p.say("I need some help")
    assert "Option 1, filling a form" in said and "Option 2, your KYC call" in said
    assert "Which form do you have? Form A, Account Opening, Form B," in p.say("option one")
    assert p.s["consent_at"]
    assert "Tell me the number" in p.say("form A")
    assert "Number 2, Father or Mother name" in p.say("number 2")


@pytest.mark.parametrize("lang,text,step", [
    ("en", "1", "form_select"), ("en", "option to", "consent"), ("en", "I want to fill a form", "form_select"),
    ("en", "help me with form B", "form_fill"), ("en", "my KYC", "consent"), ("en", "hello", "menu"), ("en", "fill KYC form", "menu"),
    ("hi", "विकल्प एक", "form_select"), ("hi", "फॉर्म भरना है", "form_select"), ("hi", "दूसरा", "consent"), ("hi", "केवाईसी", "consent"),
    ("kn", "ಆಯ್ಕೆ ಒಂದು", "form_select"), ("kn", "ಫಾರ್ಮ್ ತುಂಬಬೇಕು", "form_select"), ("kn", "ಎರಡು", "consent"), ("kn", "ನನಗೆ ಸಹಾಯ ಬೇಕು", "menu"),
    ("ta", "ஒன்று", "form_select"), ("ta", "இரண்டு", "consent"), ("te", "ఆప్షన్ ఒకటి", "form_select"), ("te", "రెండు", "consent"),
])
def test_menu_choices(lang, text, step):
    p = Phone(lang, None)
    p.cust["date_of_birth"] = "1978-06-12"
    p.say(text)
    assert p.s["step"] == step, (p.utt["en"], p.note)


def test_recording_notice_is_repeated_if_talked_over():
    p = Phone(form=None)
    assert p.say("option 1", interrupted_at=0).startswith("This call is recorded.")


def test_option_two_needs_a_known_customer_and_uses_their_language():
    p = Phone(form=None)
    assert "not in our customer list" in p.say("2") and p.s["step"] == "menu"
    q = Phone("mr", None)
    q.cust["date_of_birth"] = "1978-06-12"
    assert q.s["lang"] == "hi"
    q.say("2", interrupted_at=1)
    assert q.s["lang"] == "mr" and q.s.get("flow") is None and not q.s["consent_at"]


def test_everyday_turns():
    p = Phone()
    p.say("2")
    assert "I only explain the form" in p.say("is this a fraud call")
    assert "Astra" in p.say("who are you")
    assert p.s["cur"] == 2 and not p.s["ended"]
    p.say("hindi please")
    assert p.s["lang"] == "hi" and "पिता" in p.utt["text"]
    p.say("7")
    assert not (p.say("I am a manager"), p.s["ended"])[1]
    p.say("I want to talk to a person")
    assert p.s["status"] == "Needs human"
    q = Phone()
    q.say("call me later")
    assert q.s["status"] == "Callback requested"


def test_other_call_languages_fall_back():
    assert Phone("mr", None).s["lang"] == "hi" and Phone("ml", None).s["lang"] == "en"


def test_model_answers_only_open_questions_and_gets_no_private_data():
    class Model:
        seen = []

        def converse(self, ctx):
            self.seen.append(ctx)
            return {"intent": "side_reply", "reply": "Use a blue or black pen.", "reply_roman": "", "reply_en": "",
                    "asks_to_continue": False, "mood": "calm"}

    m = Model()
    p = Phone(model=m)
    p.say("1")
    assert not m.seen
    p.say("my number is 9845011223")
    assert p.say("can I use a red pen here") == "Use a blue or black pen."
    assert len(m.seen) == 1 and m.seen[0]["form"]["current_box"] == "1. Full name"
    assert "9845011223" not in str(m.seen) and "Ramesh" not in str(m.seen)


# ---------------------------------------------------------------- API
def _upload(c, path):
    return c.post("/api/forms/upload", files={"file": (path.name, path.read_bytes(), "application/pdf")})


def test_upload_call_record_and_metrics():
    c = client()
    assert _upload(c, A_PDF).json()["replaced"] is False
    assert len(_upload(c, B_PDF).json()["fields"]) == 21
    assert _upload(c, A_PDF).json()["replaced"] is True
    listed = c.get("/api/forms").json()
    assert [f["code"] for f in listed] == ["A", "B"]
    assert c.get(f"/api/forms/{listed[0]['id']}/pdf").content == A_PDF.read_bytes()
    assert c.post("/api/forms/upload", files={"file": ("x.pdf", b"nope", "application/pdf")}).status_code == 400

    before = c.get("/api/metrics").json()["total_calls"]
    cust = next(x for x in c.get("/api/customers").json() if x["language"] == "kn")
    r = c.post("/api/calls", json={"customer_id": cust["id"], "flow": "form"}).json()
    cid = r["call_id"]
    for t in ("ನನಗೆ ಸಹಾಯ ಬೇಕು", "ಆಯ್ಕೆ ಒಂದು", "ಫಾರ್ಮ್ ಬಿ", "ನಾಲ್ಕು", "123456789012"):
        r = c.post(f"/api/calls/{cid}/turn", json={"text": t}).json()
    assert r["private"] and r["form"]["cur"] == 4 and r["lang"] == "kn"
    assert c.post(f"/api/calls/{cid}/hangup").json()["status"] == "Completed"
    rec = c.get(f"/api/calls/{cid}").json()
    assert rec["flow"] == "form" and rec["form"]["code"] == "B" and rec["form"]["explained"] == [4]
    assert "123456789012" not in str(rec) and rec["audit"]["integrity"] == "intact and anchored"
    assert "Boxes explained: 4" in c.get(f"/api/calls/{cid}/download?format=txt").text

    after = next(x for x in c.get("/api/customers").json() if x["id"] == cust["id"])
    assert after["status"] == cust["status"] and after["call_count"] == cust["call_count"]   # KYC untouched
    m = c.get("/api/metrics").json()
    assert m["total_calls"] == before and m["form_help"]["calls"] >= 1

    assert c.delete(f"/api/forms/{listed[1]['id']}").json()["ok"]
    assert c.get(f"/api/calls/{cid}").json()["form"]["title"]   # old record keeps its form


def test_guest_call_and_roles():
    c = client()
    _upload(c, A_PDF)
    r = c.post("/api/calls", json={"flow": "form", "language": "en"}).json()
    assert r["say"]["en"].startswith("Hello, this is Astra")
    assert c.post("/api/calls", json={"flow": "kyc"}).status_code == 400
    assert all(x["id"] != "guest" for x in c.get("/api/customers").json())
    c.post("/api/users", json={"username": "form.agent", "password": "a-long-password", "role": "agent"})
    agent = client("form.agent", "a-long-password")
    assert agent.get("/api/forms").status_code == 200
    assert _upload(agent, A_PDF).status_code == 403


def test_customer_dials_in(monkeypatch):
    c = client()
    _upload(c, A_PDF)
    url = "/api/telephony/plivo/inbound?key=hook-secret"
    assert c.post(url, data={"From": "919845011223"}).status_code == 404   # telephony off
    for k, v in {"TELEPHONY_PROVIDER": "plivo", "PLIVO_AUTH_ID": "x", "PLIVO_AUTH_TOKEN": "x", "TELEPHONY_FROM": "+911",
                 "PUBLIC_BASE_URL": "https://example.test"}.items():
        monkeypatch.setenv(k, v)
    assert c.post(url.replace("hook-secret", "bad"), data={"From": "1"}).status_code == 403
    assert "kn-IN" in c.post(url, data={"From": "919845011223"}).text   # Ramesh Kumar's language
    assert "en-IN" in c.post(url, data={"From": "919999999999"}).text   # unknown number is helped too
    assert 'executionTimeout="35"' in telephony.response_xml("plivo", "x", "en", "c", False, wait=telephony.WRITING_TIMEOUT)


def test_option_two_runs_the_whole_kyc_on_the_same_call():
    c = client()
    cust = next(x for x in c.get("/api/customers").json() if x["name"] == "Ramesh Kumar")
    r = c.post("/api/calls", json={"customer_id": cust["id"], "flow": "form"}).json()
    cid = r["call_id"]

    def turn(text):
        return c.post(f"/api/calls/{cid}/turn", json={"text": text}).json()

    r = turn("ಆಯ್ಕೆ ಎರಡು")
    assert r["form"] is None and r["step"] == "consent" and "grievance" in r["say"]["en"]
    for text in ("ಹೌದು", "ಇಲ್ಲ", "12 ಜೂನ್ 1978"):
        r = turn(text)
    assert r["step"] == "otp"
    for text in (" ".join(sms_code(c, cid)), "ಹೌದು", "ಹೌದು"):
        r = turn(text)
    assert r["ended"] and r["status"] == "Completed"
    rec = c.get(f"/api/calls/{cid}").json()
    assert rec["flow"] == "kyc" and rec["verification"]["sms_code"] == "matched"
    assert rec["audit"]["integrity"] == "intact and anchored"
