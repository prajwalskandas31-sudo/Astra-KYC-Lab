"""Tests for the real-world readiness items: languages, numbers, confirmation, DPDP,
security, audit anchoring, telephony, callbacks, accessibility."""

import hashlib
import hmac
import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from server import anchors, audit, dialogue, jobs, nlu, prompts, security, telephony
from server.main import app

H = {"X-Astra": "1"}
CUST = {"name": "Ramesh Kumar", "language": "kn", "date_of_birth": "1978-06-12",
        "pan_last4": "4821", "address": "14 Station Road, Hubli"}


def login(user="admin", pw="test-admin-password"):
    c = TestClient(app)
    c.__enter__()
    assert c.post("/api/auth/login", json={"username": user, "password": pw}).status_code == 200
    c.headers.update(H)
    return c


# ------------------------------------------------------------------ 3. Hindi spoken-year bug + Indic numbers
@pytest.mark.parametrize("text", [
    "barah june unnis sau athattar", "बारह जून उन्नीस सौ अठहत्तर", "12 जून उन्नीस सौ अठहत्तर",
    "baarah june unnees sau athhattar", "ಹನ್ನೆರಡು ಜೂನ್ ಸಾವಿರದ ಒಂಬೈನೂರ ಎಪ್ಪತ್ತೆಂಟು",
    "12 ஜூன் ஆயிரத்து தொள்ளாயிரத்து எழுபத்தெட்டு", "పన్నెండు జూన్ పందొమ్మిది వందల డెబ్బై ఎనిమిది",
    "twelve june one thousand nine hundred and seventy eight",
])
def test_spoken_years_all_languages(text):
    assert nlu.check_dob(text, "1978-06-12")[0] == "match", text


@pytest.mark.parametrize("word,value", [
    ("बयासी", 82), ("pachpan", 55), ("nabbe", 90), ("ಇಪ್ಪತ್ಮೂರು", 23), ("இருபத்தொன்று", 21), ("ఇరవై", 20),
])
def test_indic_number_words(word, value):
    assert nlu.parse_numbers(word) == [str(value)]


def test_every_hindi_number_1_to_99_parses():
    from server.numbers_indic import _HI
    for row in _HI.strip().splitlines():
        n, native = row.split(" ")[:2]
        assert nlu.parse_numbers(native) == [n], native


def test_english_numbers_unchanged():
    assert nlu.parse_numbers("one two three four") == ["1", "2", "3", "4"]
    assert nlu.parse_numbers("forty eight twenty one") == ["48", "21"]
    assert nlu.parse_numbers("two thousand five") == ["2005"]
    assert nlu.parse_numbers("no I do not") == []


# ------------------------------------------------------------------ 11. Tamil and Telugu
def test_all_prompts_exist_in_all_languages_with_same_placeholders():
    for key, langs in prompts.P.items():
        assert set(langs) == set(prompts.LANGS), key
        want = set(re.findall(r"{(\w+)}", langs["en"][0]))
        for lang, (native, roman) in langs.items():
            assert set(re.findall(r"{(\w+)}", native)) == want, (key, lang)
            assert set(re.findall(r"{(\w+)}", roman)) == want, (key, lang)


@pytest.mark.parametrize("lang,yes,no", [("ta", "ஆமாம்", "இல்லை"), ("te", "అవును", "కాదు"), ("ta", "aama", "vendaam")])
def test_tamil_telugu_yes_no(lang, yes, no):
    assert nlu.yes_no(yes) == "yes" and nlu.yes_no(no) == "no"


def test_tamil_and_telugu_full_calls():
    biz = {"name": "Astra Finance", "otp": False, "helper_check": False}
    for lang, turns in {"ta": ["ஆமாம்", "12 ஜூன் 1978", "ஆமாம்", "ஆமாம்"],
                        "te": ["అవును", "12 జూన్ 1978", "అవును", "అవును"]}.items():
        state, first = dialogue.start({**CUST, "language": lang}, biz)
        assert re.search(r"[஀-௿ఀ-౿]", first["text"])
        for t in turns:
            state, utt, _ = dialogue.handle(state, CUST, biz, t)
        assert state["status"] == "Completed" and state["lang"] == lang


def test_switch_to_tamil_on_request():
    state, _ = dialogue.start(CUST, "Astra Finance")
    state, utt, _ = dialogue.handle(state, CUST, "Astra Finance", "Tamil la pesunga")
    assert state["lang"] == "ta" and "தமிழில்" in utt["text"]


def test_language_review_sheet_lists_safety_lines_first():
    rows = prompts.review_sheet()
    assert rows[0]["safety"] and rows[0]["key"] == "safety_notice"
    assert all(r["status"] for r in rows)


# ------------------------------------------------------------------ 4. stronger confirmation
def _fake_sender(code="5831", ok=True):
    def send(state):
        state.update(otp_salt="s", otp_hash=dialogue.otp_hash("s", code), otp_expires=dialogue.otp_expiry())
        return ok
    return send


def _run(turns, sender=None, biz="Astra Finance"):
    state, _ = dialogue.start(CUST, biz)
    utts = []
    for t in turns:
        state, utt, _ = dialogue.handle(state, CUST, biz, t, otp_sender=sender)
        utts.append(utt)
    return state, utts


def test_sms_code_required_after_dob():
    state, utts = _run(["yes", "no", "12 June 1978"], _fake_sender())
    assert state["step"] == "otp" and "SMS" in utts[-1]["en"]
    state, _ = _run(["yes", "no", "12 June 1978", "five eight three one", "yes", "yes"], _fake_sender())
    assert state["status"] == "Completed" and state["otp"]["status"] == "matched"
    assert "otp_hash" not in state   # single use


def test_family_member_who_knows_dob_cannot_pass_without_phone():
    state, _ = _run(["yes", "no", "12 June 1978", "1 2 3 4", "4 3 2 1"], _fake_sender())
    assert state["status"] == "Needs human" and "SMS" in state["verification"]


def test_expired_code_rejected():
    def sender(state):
        state.update(otp_salt="s", otp_hash=dialogue.otp_hash("s", "5831"),
                     otp_expires=(datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat())
        return True
    state, utts = _run(["yes", "no", "12 June 1978", "5831"], sender)
    assert state["step"] == "otp" and "expired" in json.dumps(utts) or state["otp"]["tries"] == 1


def test_sms_outage_continues_but_flags():
    state, _ = _run(["yes", "no", "12 June 1978", "yes", "yes"], _fake_sender(ok=False))
    assert state["status"] == "Completed" and "staff to double-check" in state["verification"]


def test_helper_on_call_recorded():
    state, utts = _run(["yes", "my son is helping me"], _fake_sender())
    assert state["assisted"]["helper"] == "son" and state["step"] == "dob"
    assert "answers must come from Ramesh Kumar" in utts[-1]["en"]


# ------------------------------------------------------------------ 9. accessibility
def test_stop_any_time():
    for t in ["stop", "band karo", "ನಿಲ್ಲಿಸಿ", "நிறுத்துங்கள்", "ఆపండి"]:
        state, _ = _run(["yes", t])
        assert state["status"] == "Refused" and state["ended_reason"] == "Customer stopped the call", t
    assert not nlu.wants_stop("near the bus stop")


def test_call_me_later():
    state, _ = _run(["call me later"])
    assert state["status"] == "Callback requested" and state["callback"]
    state, _ = _run(["yes", "ಆಮೇಲೆ ಕರೆ ಮಾಡಿ"])
    assert state["status"] == "Callback requested"


def test_slower_speech_kept_for_rest_of_call():
    state, utts = _run(["please speak slowly", "yes"])
    assert state["slow"] and "slowly" in utts[0]["en"] and state["step"] == "helper_check"


def test_notice_has_stop_line_purpose_retention_grievance():
    _, first = dialogue.start(CUST, {"name": "X", "retention_days": 90, "grievance": "1800-111-222"})
    en = first["en"]
    assert "Purpose" in en and "90 days" in en and "1800-111-222" in en and "stop at any time" in en
    for lang in prompts.LANGS:
        _, f = dialogue.start({**CUST, "language": lang}, {"name": "X", "retention_days": 90, "grievance": "1800-111-222"})
        assert "90" in f["text"] and "1800-111-222" in f["text"], lang


# ------------------------------------------------------------------ 5. DPDP: no full Aadhaar stored
def test_aadhaar_and_pan_redacted():
    assert nlu.redact("1234 5678 9012")[0] == "XXXX XXXX 9012"
    assert nlu.redact("ABCDE1234F")[0] == "XXXXX1234X"
    assert "redacted" in nlu.redact("one two three four five six seven eight nine zero one two")[0]
    assert nlu.redact("21 MG Road")[1] == []


def test_aadhaar_never_reaches_database():
    c = login()
    cust = c.get("/api/customers").json()[0]
    cid = c.post("/api/calls", json={"customer_id": cust["id"]}).json()["call_id"]
    c.post(f"/api/calls/{cid}/turn", json={"text": "my aadhaar is 2345 6789 0123"})
    rec = c.get(f"/api/calls/{cid}").json()
    assert "2345 6789" not in json.dumps(rec) and "aadhaar" in rec["redactions"]


def test_retention_purge_deletes_old_calls():
    c = login()
    cust = c.get("/api/customers").json()[0]
    cid = c.post("/api/calls", json={"customer_id": cust["id"]}).json()["call_id"]
    from server.db import SessionLocal
    with SessionLocal() as db:
        r = jobs.purge(db, days=30, now=datetime.now(timezone.utc) + timedelta(days=31))
    assert r["calls_deleted"] >= 1
    assert c.get(f"/api/calls/{cid}").status_code == 404


def test_erasure_by_admin_only():
    c = login()
    c.post("/api/users", json={"username": "agent1", "password": "agent-password-1", "role": "agent"})
    a = login("agent1", "agent-password-1")
    cust = c.get("/api/customers").json()[-1]
    assert a.delete(f"/api/customers/{cust['id']}").status_code == 403
    assert c.delete(f"/api/customers/{cust['id']}").json()["ok"]


# ------------------------------------------------------------------ 6. staff login, roles, encryption at rest
def test_login_required_roles_and_csrf_header():
    c = login()
    c.post("/api/users", json={"username": "audit1", "password": "audit-password-1", "role": "auditor"})
    a = login("audit1", "audit-password-1")
    assert a.get("/api/metrics").status_code == 200
    assert a.get("/api/reviews").status_code == 403
    assert a.post("/api/calls", json={"customer_id": "x"}).status_code == 403
    raw = TestClient(app)
    raw.cookies = c.cookies
    assert raw.post("/api/demo/reset").status_code == 403    # no X-Astra header -> rejected


def test_lockout_after_failed_logins():
    with TestClient(app) as c:
        c.post("/api/users", headers=H)  # no session -> 401, harmless
        cl = login()
        cl.post("/api/users", json={"username": "lockme", "password": "lockme-password", "role": "agent"})
        for _ in range(5):
            assert c.post("/api/auth/login", json={"username": "lockme", "password": "wrong"}).status_code == 401
        assert c.post("/api/auth/login", json={"username": "lockme", "password": "lockme-password"}).status_code == 429


def test_weak_password_rejected():
    c = login()
    assert c.post("/api/users", json={"username": "weak", "password": "short", "role": "agent"}).status_code == 400


def test_personal_data_encrypted_at_rest():
    import os
    login()
    con = sqlite3.connect(os.environ["DATABASE_PATH"])
    names = [r[0] for r in con.execute("SELECT name FROM customers")]
    texts = [r[0] for r in con.execute("SELECT text FROM turns")]
    con.close()
    assert names and all(n.startswith("enc:v1:") for n in names)
    assert all(t.startswith("enc:v1:") for t in texts)
    assert "Ramesh" not in "".join(names)
    assert security.decrypt(security.encrypt("ಹೌದು")) == "ಹೌದು"


def test_session_token_tamper_rejected():
    tok = security.make_session("u1", "agent", 1)
    assert security.read_session(tok)["r"] == "agent"
    body, sig = tok.rsplit(".", 1)
    forged = body[:5] + ("A" if body[5] != "A" else "B") + body[6:]
    assert security.read_session(forged + "." + sig) is None


# ------------------------------------------------------------------ 8. audit anchoring
def test_db_admin_rewrite_detected_by_anchor():
    """Rewrite a turn AND recompute the whole chain (what a DB admin could do): the anchor catches it."""
    c = login()
    cust = next(x for x in c.get("/api/customers").json() if x["language"] == "en")
    cid = c.post("/api/calls", json={"customer_id": cust["id"]}).json()["call_id"]
    c.post(f"/api/calls/{cid}/turn", json={"text": "no"})   # refused -> ended -> anchored
    assert c.get(f"/api/calls/{cid}").json()["audit"]["integrity"] == "intact and anchored"

    from server.db import Call, SessionLocal
    with SessionLocal() as db:
        call = db.get(Call, cid)
        prev = audit.GENESIS
        for t in call.turns:
            if t.speaker == "customer":
                t.text = "yes"     # forged answer
            t.prev_hash = prev
            t.hash = audit.turn_hash(prev, cid, t.seq, t.speaker, t.text, t.at_iso)
            prev = t.hash
        db.commit()
    rec = c.get(f"/api/calls/{cid}").json()
    assert rec["audit"]["valid"] is True                      # chain alone looks fine...
    assert rec["audit"]["integrity"] == "head does not match anchor"   # ...anchor exposes it


def test_anchor_log_tamper_detected(tmp_path, monkeypatch):
    monkeypatch.setenv("ANCHOR_LOG_PATH", str(tmp_path / "a.jsonl"))
    anchors.anchor("c1", "h1", 3)
    anchors.anchor("c2", "h2", 4)
    assert anchors.verify_log()["valid"]
    p = tmp_path / "a.jsonl"
    p.write_text(p.read_text().replace('"h1"', '"hX"'))
    assert not anchors.verify_log()["valid"]
    assert anchors.check("c1", "hX")["anchored"] is False


# ------------------------------------------------------------------ 1. telephony + missed call
def test_twilio_signature_matches_twilio_docs_example(monkeypatch):
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "12345")
    params = {"Digits": "1234", "To": "+18005551212", "From": "+14158675310",
              "Caller": "+14158675310", "CallSid": "CA1234567890ABCDE"}
    url = "https://example.com/myapp.php?foo=1&bar=2"
    assert telephony.twilio_signature_ok(url, params, "L/OH5YylLD5NRKLltdqwSvS0BnU=")
    assert not telephony.twilio_signature_ok(url, params, "bad")


def test_twiml_and_plivo_xml(monkeypatch):
    monkeypatch.setenv("TELEPHONY_PROVIDER", "twilio")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://kyc.example.com")
    x = telephony.response_xml("twilio", "ನಮಸ್ಕಾರ & hi", "kn", "abc", False, slow=True)
    assert '<Gather input="speech" language="kn-IN"' in x and "&amp;" in x and 'rate="80%"' in x
    assert "call_id=abc" in x and telephony.call_token("abc") in x
    assert "<Hangup/>" in telephony.response_xml("twilio", "bye", "en", "abc", True)
    monkeypatch.setenv("TELEPHONY_PROVIDER", "plivo")
    p = telephony.response_xml("plivo", "hi", "ta", "abc", False)
    assert 'inputType="speech"' in p and 'language="ta-IN"' in p
    assert telephony.parse_speech("twilio", {"SpeechResult": "yes", "Confidence": "0.8"}) == ("yes", 0.8)
    assert telephony.parse_speech("plivo", {"Speech": "haan"}) == ("haan", None)


def test_phone_call_webhooks_drive_the_dialogue(monkeypatch):
    monkeypatch.setenv("TELEPHONY_PROVIDER", "twilio")
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://testserver")
    c = login()
    cust = next(x for x in c.get("/api/customers").json() if x["language"] == "hi")
    from server import main
    from server.db import Customer, SessionLocal
    with SessionLocal() as db:
        call = main.new_call(db, db.get(Customer, cust["id"]), "twilio", "test")
        db.commit()
        cid = call.id
    t = telephony.call_token(cid)
    raw = TestClient(app)
    assert raw.post(f"/api/telephony/twilio/answer?call_id={cid}&t=bad").status_code == 403
    r = raw.post(f"/api/telephony/twilio/answer?call_id={cid}&t={t}")
    assert r.status_code == 200 and "<Gather" in r.text and 'language="hi-IN"' in r.text
    r = raw.post(f"/api/telephony/twilio/turn?call_id={cid}&t={t}", data={"SpeechResult": "नहीं", "Confidence": "0.9"})
    assert "<Hangup/>" in r.text
    assert c.get(f"/api/calls/{cid}").json()["status"] == "Refused"


def test_missed_call_schedules_callback():
    c = login()
    cust = next(x for x in c.get("/api/customers").json() if x["name"] == "Priya Nair")
    raw = TestClient(app)
    assert raw.post("/api/telephony/missed-call?key=wrong", data={"From": "+919886012121"}).status_code == 403
    r = raw.post("/api/telephony/missed-call?key=hook-secret", data={"From": "+91 98860 12121"})
    assert r.status_code == 200
    cbs = [cb for cb in c.get("/api/callbacks").json() if cb["customer_id"] == cust["id"]]
    assert cbs and cbs[0]["source"] == "missed_call"


def test_callbacks_respect_calling_window(monkeypatch):
    monkeypatch.setenv("CALL_WINDOW", "09:00-18:00")
    ist = timezone(timedelta(hours=5, minutes=30))
    late = datetime(2026, 11, 30, 22, 30, tzinfo=ist)
    moved = jobs.in_window(late).astimezone(ist)
    assert (moved.day, moved.hour) == (1, 9)
    ok = datetime(2026, 11, 30, 11, 0, tzinfo=ist)
    assert jobs.in_window(ok) == ok.astimezone(timezone.utc)


# ------------------------------------------------------------------ 10. CRM integration
def test_crm_webhook_is_signed(monkeypatch):
    sent = {}

    def fake_post(url, content, headers, timeout):
        sent.update(url=url, body=content, headers=headers)

        class R:
            status_code = 200
        return R()

    monkeypatch.setenv("CRM_WEBHOOK_URL", "https://crm.example.com/hook")
    monkeypatch.setenv("CRM_WEBHOOK_SECRET", "s3cret")
    monkeypatch.setattr(jobs.httpx, "post", fake_post)
    assert jobs.send_crm({"event": "astra.call.ended", "call_id": "x"})
    want = "sha256=" + hmac.new(b"s3cret", sent["body"], hashlib.sha256).hexdigest()
    assert sent["headers"]["X-Astra-Signature"] == want
