"""Incoming calls start with "which language?", and a caller can change language at any moment."""

import re
from urllib.parse import urlencode

from server import form_agent as fa
from server import telephony
from tests.test_forms import A, B, _upload
from tests.test_api import client

BIZ = "Astra Finance"


class Caller:
    """Someone who dialled in: nobody chose a language for them."""

    def __init__(self, lang=None, name=""):
        self.cust = {"name": name, "language": lang}
        self.s, self.utt = fa.start(self.cust, BIZ, [A, B], ask_lang=True)

    def say(self, text=""):
        self.s, self.utt, self.note = fa.handle(self.s, self.cust, BIZ, [A, B], text, silence=not text)
        return self.utt


def test_first_line_asks_in_every_language():
    c = Caller()
    assert c.s["step"] == "lang_pick"
    langs = [p["lang"] for p in c.utt["parts"]]
    assert langs == ["en", "hi", "kn", "ta", "te"]
    assert "हिंदी" in c.utt["text"] and "ಕನ್ನಡ" in c.utt["text"] and "தமிழ்" in c.utt["text"] and "తెలుగు" in c.utt["text"]


def test_caller_names_a_language_in_any_script():
    for said, lang in [("Hindi", "hi"), ("Kannada", "kn"), ("ಕನ್ನಡ", "kn"), ("कन्नड़", "kn"), ("tamil please", "ta"),
                       ("తెలుగు", "te"), ("இந்தி", "hi"), ("English", "en"), ("Marathi", "hi")]:
        c = Caller()
        c.say(said)
        assert (c.s["step"], c.s["lang"]) == ("menu", lang), (said, c.s["lang"], c.note)


def test_caller_just_talks_in_their_language():
    c = Caller()
    c.say("ನನಗೆ ಫಾರ್ಮ್ ತುಂಬಬೇಕು")          # "I need to fill a form", in Kannada, without naming the language
    assert c.s["lang"] == "kn" and c.s["step"] in ("form_select", "form_fill")


def test_language_and_request_together():
    c = Caller()
    c.say("Hindi, form bharna hai")
    assert c.s["lang"] == "hi" and c.s["step"] in ("form_select", "form_fill")


def test_no_answer_goes_on_in_starting_language():
    c = Caller(lang="kn", name="Ramesh")         # known Kannada customer stays silent
    assert c.say()["parts"]                       # asked again
    c.say()
    assert (c.s["step"], c.s["lang"]) == ("menu", "kn")


def test_switch_language_suddenly_mid_call():
    c = Caller()
    c.say("Hindi")
    c.say("option 1")
    c.say("form a")
    assert c.s["step"] == "form_fill" and c.s["lang"] == "hi"
    c.say("ಕನ್ನಡ")                                 # switches in the middle of the form
    assert c.s["lang"] == "kn" and c.s["step"] == "form_fill"
    c.say("Telugu lo matladandi")
    assert c.s["lang"] == "te"


def test_two_callers_at_once_stay_independent(monkeypatch):
    """Two people ring the Twilio number together: one goes on in Hindi, the other in Kannada."""
    c = client()
    _upload(c, A_PDF_PATH())
    for k, v in {"TELEPHONY_PROVIDER": "plivo", "PLIVO_AUTH_ID": "x", "PLIVO_AUTH_TOKEN": "x", "TELEPHONY_FROM": "+911",
                 "PUBLIC_BASE_URL": "https://example.test"}.items():
        monkeypatch.setenv(k, v)
    url = "/api/telephony/plivo/inbound?key=hook-secret"
    x1 = c.post(url, data={"From": "919999999991", "CallUUID": "u1"}).text
    x2 = c.post(url, data={"From": "919999999992", "CallUUID": "u2"}).text
    for x in (x1, x2):
        assert 'language="hi-IN"' in x and 'language="kn-IN"' in x   # each language in its own voice
    id1 = re.search(r"call_id=([\w-]+)", x1).group(1)
    id2 = re.search(r"call_id=([\w-]+)", x2).group(1)
    assert id1 != id2

    def turn(cid, text):
        q = urlencode({"call_id": cid, "t": telephony.call_token(cid)})
        return c.post(f"/api/telephony/plivo/turn?{q}", data={"Speech": text}).text

    r1, r2 = turn(id1, "Hindi"), turn(id2, "Kannada")
    assert 'language="hi-IN"' in r1 and "kn-IN" not in r1, r1
    assert 'language="kn-IN"' in r2 and "hi-IN" not in r2, r2
    r1, r2 = turn(id1, "form bharna hai"), turn(id2, "ಫಾರ್ಮ್ ತುಂಬಬೇಕು")
    assert "hi-IN" in r1 and "kn-IN" in r2                           # each call keeps its own language


def A_PDF_PATH():
    from tests.test_forms import A_PDF
    return A_PDF
