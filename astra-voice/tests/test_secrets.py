"""Secrets screen (per organisation, masked, falls back to platform then .env), test calls and call recordings."""

import json
import secrets

import pytest

from server import llm, settings, telephony
from tests.test_access import admin, invite_and_join, new_org
from tests.test_scenarios import hook

FAKE = "test" + secrets.token_hex(6)        # made at run time: no key-like literal is committed
ORG_KEY = "test" + secrets.token_hex(6)


def _field(body, name):
    return next(f for g in body["groups"] for f in g["fields"] if f["name"] == name)


def _save(c, values, org_id=None):
    r = c.put("/api/secrets", json={"org_id": org_id, "values": values})
    assert r.status_code == 200, r.text
    return r.json()


def test_secrets_are_masked_and_fall_back_from_org_to_platform_to_server(monkeypatch):
    monkeypatch.setenv("TELEPHONY_FROM", "+15550001111")
    a = admin()
    body = a.get("/api/secrets").json()
    assert _field(body, "TELEPHONY_FROM")["source"] == "server" and _field(body, "TELEPHONY_FROM")["value"] == "+15550001111"
    out = _save(a, {"GEMINI_API_KEY": FAKE})
    f = _field(out, "GEMINI_API_KEY")
    assert f["source"] == "platform" and f["value"].endswith(FAKE[-4:]) and FAKE not in json.dumps(out)
    org = new_org()
    seen = _field(a.get(f"/api/secrets?org_id={org}").json(), "GEMINI_API_KEY")
    assert seen["source"] == "inherited" and not seen["own"] and seen["value"] == ""   # inherited, value not shown
    _save(a, {"GEMINI_API_KEY": ORG_KEY}, org)
    assert _field(a.get(f"/api/secrets?org_id={org}").json(), "GEMINI_API_KEY")["source"] == "org"
    with settings.use_org(org):
        assert settings.get("GEMINI_API_KEY") == ORG_KEY
    assert settings.get("GEMINI_API_KEY", org_id=None) == FAKE
    _save(a, {"GEMINI_API_KEY": ""}, org)                              # clearing goes back to the platform value
    with settings.use_org(org):
        assert settings.get("GEMINI_API_KEY") == FAKE
    _save(a, {"GEMINI_API_KEY": ""})


def test_org_admins_manage_only_their_own_secrets_and_agents_none():
    org, other = new_org(), new_org()
    boss, _, _ = invite_and_join(admin(), "org_admin", org)
    agent, _, _ = invite_and_join(boss, "agent", org)
    body = boss.get("/api/secrets").json()
    assert body["org_id"] == org and [s["id"] for s in body["scopes"]] == [org]
    assert boss.get(f"/api/secrets?org_id={other}").status_code == 403
    assert boss.put("/api/secrets", json={"org_id": other, "values": {"SMS_FROM": "X"}}).status_code == 403
    assert _field(_save(boss, {"SMS_FROM": "ASTRAK"}), "SMS_FROM")["value"] == "ASTRAK"
    assert agent.get("/api/secrets").status_code == 403
    assert boss.put("/api/secrets", json={"values": {"NOT_A_SETTING": "x"}}).status_code == 400
    assert boss.put("/api/secrets", json={"values": {"TELEPHONY_PROVIDER": "pigeon"}}).status_code == 400
    events = admin().get("/api/admin/events").json()
    assert "ASTRAK" not in json.dumps(events)                           # the audit trail names settings, never values


def test_org_model_choice_reaches_the_conversation_model(monkeypatch):
    monkeypatch.setattr(settings, "endpoint_problem", lambda name, value: None)   # no DNS in tests
    org = new_org()
    _save(admin(), {"ASTRA_LLM": "local", "LOCAL_LLM_URL": "http://127.0.0.1:9/v1", "LOCAL_LLM_MODEL": "qwen-test"}, org)
    with settings.use_org(org):
        st = llm.status()
        assert st["active"] and st["provider"] == "local" and st["model"] == "qwen-test"
        assert isinstance(llm.current("Test Bank"), llm.OpenAIBrain)
    assert llm.status()["provider"] != "local"                           # the platform is unchanged


def test_orgs_never_mix_their_endpoint_with_the_platforms_key(monkeypatch):
    monkeypatch.setattr(settings, "endpoint_problem", lambda name, value: None)
    a = admin()
    _save(a, {"LOCAL_LLM_URL": "https://gateway.example.com/v1", "LOCAL_LLM_KEY": FAKE})
    org = new_org()
    boss, _, _ = invite_and_join(a, "org_admin", org)
    _save(boss, {"LOCAL_LLM_URL": "https://attacker.example.net/v1"})
    with settings.use_org(org):
        assert settings.get("LOCAL_LLM_URL") == "https://attacker.example.net/v1"
        assert settings.get("LOCAL_LLM_KEY") == ""                      # the platform key is NOT inherited
    other = new_org()
    with settings.use_org(other):
        assert settings.get("LOCAL_LLM_KEY") == FAKE                    # orgs that set nothing inherit the whole set
    seen = boss.get("/api/secrets").json()
    assert FAKE[-4:] not in str(seen) and "gateway.example.com" not in str(seen)
    _save(a, {"LOCAL_LLM_URL": "", "LOCAL_LLM_KEY": ""})


def test_org_endpoints_must_be_public_https():
    org = new_org()
    boss, _, _ = invite_and_join(admin(), "org_admin", org)
    for bad in ("http://example.com/v1", "https://127.0.0.1:2019/v1", "https://10.0.0.5/v1", "https://user:pw@example.com"):
        r = boss.put("/api/secrets", json={"values": {"LOCAL_LLM_URL": bad}})
        assert r.status_code == 400, bad
    assert boss.put("/api/secrets", json={"values": {"EXOTEL_SUBDOMAIN": "evil.example.com"}}).status_code == 400
    assert boss.put("/api/secrets", json={"values": {"EXOTEL_SUBDOMAIN": "api.in.exotel.com"}}).status_code == 200


def test_openai_compatible_brain_parses_and_checks_replies():
    brain = llm.OpenAIBrain("Test Bank", "http://example.invalid/v1", "k", "m", 1)

    class R:
        status_code = 200

        def __init__(self, content):
            self._c = content

        def json(self):
            return {"choices": [{"message": {"content": self._c}}], "usage": {"prompt_tokens": 7, "completion_tokens": 5}}

    ok = {"intent": "side_reply", "reply": "Yes, this is the bank's assistant.", "reply_roman": "Yes", "reply_en": "Yes",
          "asks_to_continue": True, "mood": "worried"}
    brain.http.post = lambda url, json: R("```json\n" + __import__("json").dumps(ok) + "\n```")
    assert brain.converse({"lang": "en", "said": "who is this"})["intent"] == "side_reply"
    assert brain.usage()["prompt_tokens"] == 7
    bad = dict(ok, reply="Your OTP is 123456")                            # digits never reach the customer
    brain.http.post = lambda url, json: R(__import__("json").dumps(bad))
    assert brain.converse({"lang": "en", "said": "x"}) is None


@pytest.fixture
def org_twilio(monkeypatch):
    """An organisation with its own (fake) Twilio account on the Secrets screen; dials are recorded, never placed."""
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://testserver")
    org = new_org()
    boss, name, _ = invite_and_join(admin(), "org_admin", org)
    _save(boss, {"TELEPHONY_PROVIDER": "twilio", "TWILIO_ACCOUNT_SID": "ACorgfake", "TWILIO_AUTH_TOKEN": "fake-token",
                 "TELEPHONY_FROM": "+10000000001"})
    dialled = []

    def place(to, call_id):
        dialled.append((to, call_id, settings.get("TWILIO_ACCOUNT_SID"), telephony.record_calls()))
        return True, f"CAfake{len(dialled)}"
    monkeypatch.setattr(telephony, "place_call", place)
    return boss, name, dialled


def test_test_calls_use_the_orgs_twilio_are_limited_and_recorded(org_twilio, monkeypatch):
    boss, name, dialled = org_twilio
    info = boss.get("/api/test-calls").json()
    assert info["phone_ready"] and info["left_today"] == 2 and info["recording"]
    r = boss.post("/api/test-calls", json={"phone": "98450 11223", "language": "en"})
    assert r.status_code == 200, r.text
    cid = r.json()["call_id"]
    assert r.json()["answers"] == {"date_of_birth": "1990-01-15", "pan_last4": "1234"}
    assert dialled[-1][2] == "ACorgfake" and dialled[-1][3] is True      # the org's own account, recording on
    assert boss.post("/api/test-calls", json={"phone": "9845011223"}).status_code == 200
    third = boss.post("/api/test-calls", json={"phone": "9845011223"})
    assert third.status_code == 429

    # Twilio reports the recording; the webhook is checked with the org's own auth token
    q = f"call_id={cid}&t={telephony.call_token(cid)}"
    rec = {"RecordingSid": "RE" + "a" * 32, "RecordingStatus": "completed", "RecordingDuration": "41"}
    from fastapi.testclient import TestClient
    from server.main import app
    raw = TestClient(app)
    assert hook(raw, f"/api/telephony/twilio/recording?{q}", rec, sign=False).status_code == 403
    assert hook(raw, f"/api/telephony/twilio/recording?{q}", rec).status_code == 200
    assert boss.get(f"/api/calls/{cid}").json()["recording"] == {"seconds": 41}
    monkeypatch.setattr(telephony, "fetch_recording", lambda sid: (b"ID3fake-mp3", "audio/mpeg") if sid == rec["RecordingSid"] else None)
    audio = boss.get(f"/api/calls/{cid}/recording")
    assert audio.status_code == 200 and audio.content == b"ID3fake-mp3" and audio.headers["content-type"] == "audio/mpeg"
    other_org_admin, _, _ = invite_and_join(admin(), "org_admin", new_org())
    assert other_org_admin.get(f"/api/calls/{cid}/recording").status_code == 404


def test_test_calls_need_phone_setup():
    agent, _, _ = invite_and_join(admin(), "agent", new_org())
    assert agent.get("/api/test-calls").json()["phone_ready"] is False
    r = agent.post("/api/test-calls", json={"phone": "9845011223"})
    assert r.status_code == 400 and "Secrets" in r.json()["detail"]


def test_secret_tests_do_not_reveal_the_platforms_setup_to_orgs(monkeypatch):
    monkeypatch.setenv("TELEPHONY_PROVIDER", "twilio")
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "ACplatformfake")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "fake-token")
    monkeypatch.setenv("TELEPHONY_FROM", "+10000000002")
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://testserver")
    import httpx

    class Ok:
        status_code = 200

        def json(self):
            return {"friendly_name": "Platform Secret Name", "type": "Trial", "status": "active"}
    monkeypatch.setattr(httpx, "get", lambda *a, **k: Ok())
    boss, _, _ = invite_and_join(admin(), "org_admin", new_org())
    r = boss.post("/api/secrets/test", json={"what": "phone"}).json()
    assert r["ok"] and "Platform Secret Name" not in r["detail"] and "platform's setup" in r["detail"]
    assert "Platform Secret Name" in admin().post("/api/secrets/test", json={"what": "phone"}).json()["detail"]
