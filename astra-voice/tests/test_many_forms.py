"""Many forms: each has a number, a unique name, its own boxes; uploads may be scans or photos (OCR);
a caller picks a form by number or by name and Astra answers about that form's boxes."""

import io
import uuid

import pytest
from pypdf import PdfWriter

from server import form_agent as fa
from server import forms, ocr
from tests.test_api import client

BIZ = "Astra Finance"


def _form(serial, title, labels, code=""):
    return {"id": f"f{serial}", "serial": serial, "code": code, "title": title,
            "fields": [{"n": i, "label": lb, "section": "", "kind": forms.kind_of(lb), "options": []}
                       for i, lb in enumerate(labels, start=1)]}


TEN = [
    _form(1, "Account Opening", ["Full name", "Date of birth", "Address", "Signature"], code="A"),
    _form(2, "Cash Deposit", ["Account number", "Amount", "Amount in words"]),
    _form(3, "Cash Withdrawal", ["Account number", "Amount", "Signature"]),
    _form(4, "Nominee Registration", ["Nominee name", "Relationship", "Nominee date of birth", "Witness"]),
    _form(5, "Address Change", ["Old address", "New address", "PIN code", "Proof of address", "Signature"]),
    _form(6, "Fixed Deposit Opening", ["Amount", "Period in months", "Interest payout"]),
    _form(7, "Gold Loan Application", ["Full name", "Weight of gold in grams", "Loan amount"]),
    _form(8, "Cheque Book Request", ["Account number", "Number of leaves"]),
    _form(9, "Mobile Number Update", ["Old mobile", "New mobile"]),
    _form(10, "KYC Update", ["PAN last 4", "Address", "Signature"]),
]


class Caller:
    def __init__(self, forms_=TEN, lang="en"):
        self.forms, self.cust = forms_, {"name": "Ramesh", "language": lang}
        self.s, self.utt = fa.start(self.cust, BIZ, forms_)
        self.say("option 1")

    def say(self, text=""):
        self.s, self.utt, self.note = fa.handle(self.s, self.cust, BIZ, self.forms, text, silence=not text)
        return self.utt["en"]


# ---------------------------------------------------------------- choosing among many forms
def test_many_forms_asks_for_the_number_instead_of_reading_ten_names():
    c = Caller()
    assert c.s["step"] == "form_select"
    assert "form number" in c.utt["en"] and "Gold Loan" not in c.utt["en"]


@pytest.mark.parametrize("said,serial", [
    ("form 7", 7), ("form number 7", 7), ("7", 7), ("seven", 7), ("form seven", 7), ("ಫಾರ್ಮ್ 7", 7), ("फॉर्म 7", 7),
    ("10", 10), ("form ten", 10), ("form A", 1),
    ("gold loan", 7), ("I have the gold loan application", 7), ("nominee form", 4), ("address change", 5),
    ("cheque book", 8), ("mobile number update", 9), ("fixed deposit", 6), ("KYC update form", 10),
    ("nomine registraton", 4), ("withdrawl", 3),               # misspelt by the caller or the speech recogniser
])
def test_caller_names_the_form_by_number_or_name(said, serial):
    c = Caller()
    c.say(said)
    assert c.s["step"] == "form_fill" and c.s["form_id"] == f"f{serial}", (said, c.utt["en"], c.note)
    assert f"Form {serial}" in c.utt["en"]


def test_two_forms_fit_so_astra_asks_which():
    c = Caller()
    c.say("cash")                                    # Cash Deposit and Cash Withdrawal
    assert c.s["step"] == "form_select" and "more than one form" in c.utt["en"]
    assert "Form 2" in c.utt["en"] and "Form 3" in c.utt["en"]
    c.say("withdrawal")
    assert c.s["form_id"] == "f3"


def test_which_one_answered_by_position():
    c = Caller()
    c.say("cash")
    c.say("the second one")
    assert c.s["form_id"] == "f3"


def test_unknown_form_asks_for_the_printed_number():
    c = Caller()
    c.say("passport renewal")
    c.say("insurance claim")
    assert c.s["step"] == "form_select" and "number printed at the top" in c.utt["en"]
    c.say("form 9")
    assert c.s["form_id"] == "f9"


def test_each_form_has_its_own_boxes():
    c = Caller()
    c.say("form 7")
    c.say("2")
    assert "Weight of gold" in c.utt["en"]
    c.say("form 2")                                  # switches form in the middle
    assert c.s["form_id"] == "f2" and c.s["cur"] is None
    c.say("3")
    assert "Amount in words" in c.utt["en"]


def test_box_number_with_the_word_form_does_not_switch_form():
    c = Caller()
    c.say("form 5")
    c.say("what do I write in box 3 of this form")
    assert c.s["form_id"] == "f5" and c.s["cur"] == 3
    c.say("what should I write in this form for my address")
    assert c.s["form_id"] == "f5"


def test_few_forms_are_still_read_out():
    c = Caller(TEN[:3])
    assert "Form 1, Account Opening" in c.utt["en"] and "Form 3, Cash Withdrawal" in c.utt["en"]


def test_kannada_caller_picks_by_ordinal_number():
    c = Caller(lang="kn")
    c.say("ಏಳನೇ ಫಾರ್ಮ್")
    assert c.s["form_id"] == "f7"


# ---------------------------------------------------------------- OCR text
def test_ocr_spacing_is_tidied_before_reading_boxes():
    text = ("STATE BANK OF EXAMPLE\nFORM 12: Locker Application\n1 . Full name ______\n2.Date of birth\n"
            "3 ) Locker size ( a ) Small ( B ) Medium\n4. Signature")
    got = forms.parse_text(forms.tidy_ocr(text))
    assert (got["code"], got["title"]) == ("12", "Locker Application")
    assert [f["label"] for f in got["fields"]] == ["Full name", "Date of birth", "Locker size", "Signature"]
    assert [o["label"] for o in got["fields"][2]["options"]] == ["Small", "Medium"]


# ---------------------------------------------------------------- the API
def _design(c, title, labels=("Full name", "Signature"), code=""):
    return c.post("/api/forms", json={"code": code, "title": title, "fields": [{"label": lb} for lb in labels]})


def _blank_pdf() -> bytes:
    w = PdfWriter()
    w.add_blank_page(width=595, height=842)
    b = io.BytesIO()
    w.write(b)
    return b.getvalue()


def test_numbers_are_serial_kept_on_update_and_never_reused():
    c = client()
    tag = uuid.uuid4().hex[:6]
    a = _design(c, f"Locker {tag}").json()
    b = _design(c, f"Pension {tag}").json()
    assert b["serial"] == a["serial"] + 1
    upd = c.put(f"/api/forms/{a['id']}", json={"title": f"Locker {tag}", "fields": [{"label": "Full name"}, {"label": "Locker size"}]}).json()
    assert upd["serial"] == a["serial"] and upd["id"] != a["id"]                  # new version, same number
    assert c.delete(f"/api/forms/{b['id']}").json()["ok"]
    nxt = _design(c, f"Demat {tag}").json()
    assert nxt["serial"] == b["serial"] + 1                                          # a removed form's number stays retired
    listed = [f["serial"] for f in c.get("/api/forms").json()]
    assert listed == sorted(listed) and len(listed) == len(set(listed))


def test_form_names_are_unique():
    c = client()
    tag = uuid.uuid4().hex[:6]
    first = _design(c, f"Gold Loan {tag}")
    assert first.status_code == 200
    again = _design(c, f"gold  loan {tag.upper()}")
    assert again.status_code == 409 and f"Form {first.json()['serial']}" in again.text
    ok = c.put(f"/api/forms/{first.json()['id']}", json={"title": f"Gold Loan {tag}", "fields": [{"label": "Amount"}]})
    assert ok.status_code == 200                                                    # its own name is fine


def test_photo_of_a_form_is_read_with_ocr(monkeypatch):
    tag = uuid.uuid4().hex[:6]
    monkeypatch.setattr(ocr, "read_text", lambda data, ext: f"FORM: Locker Photo {tag}\n1. Full name\n2 . Locker size (a) Small (b) Large\n3. Signature")
    c = client()
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
    r = c.post("/api/forms/upload", files={"file": ("locker.png", png, "image/png")})
    assert r.status_code == 200, r.text
    f = r.json()
    assert f["ocr"] and f["mime"] == "image/png" and len(f["fields"]) == 3 and f["serial"]
    assert c.get(f"/api/forms/{f['id']}/page/1.png").content == png              # the photo is the page picture
    assert c.get(f"/api/forms/{f['id']}").json()["pages"] == 1
    # Replace with a new photo: same number, boxes read again
    monkeypatch.setattr(ocr, "read_text", lambda data, ext: f"FORM: Locker Photo {tag}\n1. Full name\n2. Signature")
    r2 = c.post("/api/forms/upload", files={"file": ("v2.jpg", b"\xff\xd8\xff\xe0" + b"\x00" * 32, "image/jpeg")},
                data={"replace": f["id"]}).json()
    assert r2["replaced"] and r2["serial"] == f["serial"] and len(r2["fields"]) == 2 and r2["mime"] == "image/jpeg"


def test_scanned_pdf_without_ocr_gives_setup_steps(monkeypatch):
    monkeypatch.setenv("FORMS_OCR", "off")
    c = client()
    r = c.post("/api/forms/upload", files={"file": ("scan.pdf", _blank_pdf(), "application/pdf")})
    assert r.status_code == 400 and "scan" in r.text.lower()
    assert c.get("/api/forms-ocr").json()["ready"] is False


def test_scanned_pdf_goes_through_ocr(monkeypatch):
    tag = uuid.uuid4().hex[:6]
    seen = {}

    def fake(data, ext):
        seen["ext"] = ext
        return f"FORM: Scanned Remittance {tag}\n1. Beneficiary name\n2. Amount"
    monkeypatch.setattr(ocr, "read_text", fake)
    r = client().post("/api/forms/upload", files={"file": ("scan.pdf", _blank_pdf(), "application/pdf")})
    assert r.status_code == 200 and r.json()["ocr"] and seen["ext"] == ".pdf"


def test_replace_needs_a_live_form():
    c = client()
    r = c.post("/api/forms/upload", files={"file": ("x.png", b"\x89PNG\r\n\x1a\n", "image/png")}, data={"replace": "nope"})
    assert r.status_code in (400, 404)


def test_call_picks_a_form_by_number_through_the_api():
    c = client()
    tag = uuid.uuid4().hex[:6]
    f = _design(c, f"Locker Booking {tag}", labels=("Full name", "Locker size", "Signature")).json()
    r = c.post("/api/calls", json={"flow": "form", "language": "en"}).json()
    cid = r["call_id"]
    for t in ("option 1", f"form {f['serial']}", "2"):
        r = c.post(f"/api/calls/{cid}/turn", json={"text": t}).json()
    assert r["form"]["form_id"] == f["id"] and r["form"]["cur"] == 2 and "Locker size" in r["say"]["en"]
