"""Call links: when a phone line can't reach the customer (Twilio trial, an international caller ID), staff send a
private link and Astra talks with the customer live in their phone's browser. No staff login on the customer's side,
so every request is checked against the signed link and the call's own key."""

import base64
import time

import pytest
from fastapi.testclient import TestClient

from server import main, providers

H = {"X-Astra": "1"}
ME = {"name": "Lakshmi Rao", "phone": "+91 90000 00077", "dob": "1990-01-15", "pan": "4821",
      "address": "3 Lake View, Hubli"}   # made-up details


@pytest.fixture(scope="module")
def staff():
    c = TestClient(main.app, base_url="https://testserver")
    c.__enter__()
    assert c.post("/api/auth/login", json={"username": "admin", "password": "test-admin-password"}).status_code == 200
    c.headers.update(H)
    yield c
    c.__exit__(None, None, None)


@pytest.fixture(autouse=True)
def fresh_rate_limit():
    """Every test client shares one address; each test starts with a clean per-address count."""
    main._LINK_RATE.hits.clear()
    yield
    main._LINK_RATE.hits.clear()


@pytest.fixture()
def customer():
    """Someone with nobody to dial: the link is the only way to reach them."""
    return TestClient(main.app, base_url="https://testserver", headers=H)


def _cust(staff):
    got = [x for x in staff.get("/api/customers").json() if x["name"] == ME["name"]]
    if not got:
        csv = ("name,phone,language,date_of_birth,pan_last4,address\n"
               f"{ME['name']},{ME['phone']},Kannada,{ME['dob']},{ME['pan']},\"{ME['address']}\"\n")
        assert staff.post("/api/customers/upload", files={"file": ("k.csv", csv, "text/csv")}).json()["added"] == 1
        got = [x for x in staff.get("/api/customers").json() if x["name"] == ME["name"]]
    return got[0]


def _link(staff, **body):
    r = staff.post(f"/api/customers/{_cust(staff)['id']}/call-link", json=body)
    assert r.status_code == 200, r.text
    out = r.json()
    return out, out["url"].split("#", 1)[1]


def test_staff_make_a_link_that_says_nothing_about_the_customer(staff):
    out, token = _link(staff)
    assert "/talk.html#" in out["url"] and out["max_calls"] == main.CALL_LINK_MAX_CALLS
    assert out["url"] in out["message"] and "Astra" in out["message"]
    # the token is signed and opaque to a reader of the link: no name, phone or date of birth in it
    assert ME["name"] not in out["url"] and "90000" not in out["url"] and "1990" not in out["url"]


def test_the_customer_talks_with_astra_without_any_login(staff, customer):
    _, token = _link(staff)
    info = customer.post("/api/talk/info", json={"token": token}).json()
    assert info["first_name"] == "Lakshmi" and info["language"] == "kn" and info["flow"] == "kyc"
    assert info["calls_left"] == main.CALL_LINK_MAX_CALLS

    first = customer.post("/api/talk/start", json={"token": token}).json()
    assert first["lang"] == "kn" and first["step"] == "consent" and first["key"] and "ನಮಸ್ಕಾರ" in first["say"]["text"]
    turn = lambda **kw: customer.post("/api/talk/turn", json={"token": token, "call_id": first["call_id"], "key": first["key"], **kw})
    r = turn(text="ಹೌದು").json()
    assert r["step"] == "helper_check" and r["note"] is None   # the engine's own notes are for staff only
    r = turn(text="ನಾನು ಒಬ್ಬನೇ").json()
    assert r["step"] == "dob" and "03" in r["say"]["text"]
    r = turn(text="ಹದಿನೈದು ಜನವರಿ 1990", interrupted_at=1).json()
    assert r["step"] in ("otp", "confirm_name")

    # staff see it like any other call, marked as a link call
    rec = staff.get(f"/api/calls/{first['call_id']}").json()
    assert rec["channel"] == "link" and rec["started_by"].startswith("link:")
    assert customer.post("/api/talk/hangup", json={"token": token, "call_id": first["call_id"], "key": first["key"]}).status_code == 200
    assert turn(text="ಹೌದು").status_code == 409


def test_a_link_cannot_reach_another_call_or_be_forged(staff, customer):
    _, mine = _link(staff)
    _, other = _link(staff)
    a = customer.post("/api/talk/start", json={"token": mine}).json()
    b = customer.post("/api/talk/start", json={"token": other}).json()
    bad = [
        {"token": mine, "call_id": a["call_id"], "key": b["key"]},              # another call's key
        {"token": mine, "call_id": b["call_id"], "key": b["key"]},              # another link's call
        {"token": mine, "call_id": a["call_id"], "key": ""},                    # no key
    ]
    for body in bad:
        assert customer.post("/api/talk/turn", json={**body, "text": "yes"}).status_code == 403, body
    body, sig = mine.split(".")
    forged = base64.urlsafe_b64encode(base64.urlsafe_b64decode(body + "==").replace(b'"f":"kyc"', b'"f":"form"')).decode().rstrip("=")
    for token in (f"{forged}.{sig}", mine[:-2] + "xx", "nonsense", ""):
        assert customer.post("/api/talk/info", json={"token": token}).status_code == 404, token
        assert customer.post("/api/talk/start", json={"token": token}).status_code == 404, token
    # every POST needs the custom header (a cross-site form cannot send it)
    assert TestClient(main.app).post("/api/talk/start", json={"token": mine}).status_code == 403


def test_the_token_never_travels_in_a_url_path(staff, customer):
    _, token = _link(staff)
    assert customer.get(f"/api/talk/{token}").status_code in (404, 405)
    assert customer.post(f"/api/talk/{token}/start", json={}).status_code in (404, 405)


def test_an_expired_link_starts_nothing_but_a_call_in_progress_can_finish(staff, customer):
    cust = _cust(staff)
    live = main._link_token({"c": cust["id"], "f": "kyc", "l": "en", "e": int(time.time()) + 60, "n": "live-one"})
    first = customer.post("/api/talk/start", json={"token": live}).json()
    gone = main._link_token({"c": cust["id"], "f": "kyc", "l": "en", "e": int(time.time()) - 1, "n": "live-one"})
    assert customer.post("/api/talk/start", json={"token": gone}).status_code == 410
    assert customer.post("/api/talk/info", json={"token": gone}).status_code == 410
    r = customer.post("/api/talk/turn", json={"token": gone, "call_id": first["call_id"], "key": first["key"], "text": "yes"})
    assert r.status_code == 200 and r.json()["step"] == "helper_check"


def test_a_link_starts_a_few_calls_and_only_one_at_a_time(staff, customer):
    _, token = _link(staff)
    ids = [customer.post("/api/talk/start", json={"token": token}).json()["call_id"] for _ in range(main.CALL_LINK_MAX_CALLS)]
    r = customer.post("/api/talk/start", json={"token": token})
    assert r.status_code == 429 and "new one" in r.json()["detail"]
    assert customer.post("/api/talk/info", json={"token": token}).json()["calls_left"] == 0
    # each restart ended the call before it, so the records don't sit "in progress"
    states = [staff.get(f"/api/calls/{i}").json() for i in ids]
    assert all(s["ended_at"] for s in states[:-1]) and not states[-1]["ended_at"]


def test_a_form_help_link_opens_the_form_conversation(staff, customer):
    _, token = _link(staff, flow="form", language="hi")
    assert customer.post("/api/talk/info", json={"token": token}).json()["flow"] == "form"
    first = customer.post("/api/talk/start", json={"token": token, "language": "ta"}).json()
    assert first["lang"] == "ta"   # the customer's own choice on the page wins over the link's


def test_link_voice_goes_through_sarvam_only_for_that_call(staff, customer, monkeypatch):
    _, token = _link(staff)
    first = customer.post("/api/talk/start", json={"token": token}).json()
    proof = {"token": token, "call_id": first["call_id"], "key": first["key"]}
    # no Sarvam key in tests: the page falls back to the phone's own voice
    assert customer.post("/api/talk/tts", json={**proof, "text": "ನಮಸ್ಕಾರ", "lang": "kn"}).status_code == 503
    assert customer.post("/api/talk/tts", json={**proof, "key": "wrong", "text": "x", "lang": "kn"}).status_code == 403

    async def tts(text, lang, pace=1.0, sample_rate=None):
        return {"audio_base64": base64.b64encode(b"RIFF").decode(), "mime": "audio/wav"}

    async def stt(audio, filename, ctype, lang):
        return {"transcript": "ಹೌದು", "lang": "kn"}

    monkeypatch.setattr(providers, "status", lambda: {"active": "sarvam", "requested": "sarvam", "sarvam_key_set": True, "warnings": []})
    monkeypatch.setattr(providers, "sarvam_tts", tts)
    monkeypatch.setattr(providers, "sarvam_stt", stt)
    assert customer.post("/api/talk/tts", json={**proof, "text": "ನಮಸ್ಕಾರ", "lang": "kn"}).json()["audio_base64"]
    r = customer.post("/api/talk/stt", data={**proof, "lang": "kn"}, files={"audio": ("s.wav", b"RIFF....", "audio/wav")})
    assert r.json()["transcript"] == "ಹೌದು"
    r = customer.post("/api/talk/stt", data={**proof, "key": "x", "lang": "kn"}, files={"audio": ("s.wav", b"RIFF", "audio/wav")})
    assert r.status_code == 403


def test_one_address_cannot_hammer_the_links(staff, customer):
    for _ in range(60):
        customer.post("/api/talk/info", json={"token": "x"})
    assert customer.post("/api/talk/info", json={"token": "x"}).status_code == 429


def test_the_customer_page_is_served(customer):
    page = customer.get("/talk.html")
    assert page.status_code == 200 and "/js/talk.js" in page.text and "noindex" in page.text


# ------------------------------------------------------------------ Secrets screen: "Test Sarvam voice"
def test_the_voice_test_says_what_is_missing():
    out = main._run_secrets_test("voice")
    assert not out["ok"] and "SARVAM_API_KEY" in out["detail"]


def test_the_voice_test_speaks_kannada_and_hears_it_back(monkeypatch):
    async def tts(text, lang, pace=1.0, sample_rate=None):
        assert lang == "kn" and text == main.VOICE_TEST_LINE
        return {"audio_base64": base64.b64encode(b"RIFF").decode(), "mime": "audio/wav"}

    async def stt(audio, filename, ctype, lang):
        return {"transcript": "ನಮಸ್ಕಾರ ನಾನು ಆಸ್ಟ್ರಾ", "lang": "kn"}

    monkeypatch.setattr(providers, "status", lambda: {"active": "demo", "requested": "demo", "sarvam_key_set": True, "warnings": []})
    monkeypatch.setattr(providers, "sarvam_tts", tts)
    monkeypatch.setattr(providers, "sarvam_stt", stt)
    out = main._run_secrets_test("voice")
    assert out["ok"] and "ನಮಸ್ಕಾರ ನಾನು ಆಸ್ಟ್ರಾ" in out["detail"] and "VOICE_PROVIDER" in out["detail"]

    async def refused(*a, **k):
        raise providers.ProviderError("Sarvam TTS failed (403): invalid api key")

    monkeypatch.setattr(providers, "sarvam_tts", refused)
    out = main._run_secrets_test("voice")
    assert not out["ok"] and "invalid api key" in out["detail"]
