"""Secrets screen (per organisation, masked, falls back to platform then .env), test calls and call recordings."""

import json
import secrets

import pytest

from server import llm, settings, telephony
from tests.test_access import admin, invite_and_join, new_org
from tests.test_scenarios import hook, twilio_sign

FAKE = "test" + secrets.token_hex(6)        # made at run time: no key-like literal is committed
ORG_KEY = "test" + secrets.token_hex(6)
ORG_SID = "AC" + secrets.token_hex(16)            # well-formed fakes: the Secrets screen checks Twilio formats
ORG_TOKEN = secrets.token_hex(16)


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
    _save(boss, {"TELEPHONY_PROVIDER": "twilio", "TWILIO_ACCOUNT_SID": ORG_SID, "TWILIO_AUTH_TOKEN": ORG_TOKEN,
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
    assert dialled[-1][2] == ORG_SID and dialled[-1][3] is True      # the org's own account, recording on
    assert boss.post("/api/test-calls", json={"phone": "9845011223"}).status_code == 200
    third = boss.post("/api/test-calls", json={"phone": "9845011223"})
    assert third.status_code == 429

    # Twilio reports the recording; the webhook is checked with the org's own auth token
    q = f"call_id={cid}&t={telephony.call_token(cid)}"
    rec = {"RecordingSid": "RE" + "a" * 32, "RecordingStatus": "completed", "RecordingDuration": "41"}
    monkeypatch.setattr(telephony, "fetch_recording", lambda sid: (b"ID3fake-mp3", "audio/mpeg") if sid == rec["RecordingSid"] else None)
    from fastapi.testclient import TestClient
    from server.main import app
    raw = TestClient(app)
    assert hook(raw, f"/api/telephony/twilio/recording?{q}", rec, sign=False).status_code == 403
    signed = {"x-twilio-signature": twilio_sign(f"http://testserver/api/telephony/twilio/recording?{q}", rec, ORG_TOKEN)}
    assert raw.post(f"/api/telephony/twilio/recording?{q}", data=rec, headers=signed).status_code == 200
    assert boss.get(f"/api/calls/{cid}").json()["recording"]["seconds"] == 41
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
            return {"friendly_name": "Platform Secret Name", "type": "Full", "status": "active"}
    monkeypatch.setattr(httpx, "get", lambda *a, **k: Ok())
    boss, _, _ = invite_and_join(admin(), "org_admin", new_org())
    r = boss.post("/api/secrets/test", json={"what": "phone"}).json()
    assert r["ok"] and "Platform Secret Name" not in r["detail"] and "platform's setup" in r["detail"]
    assert "Platform Secret Name" in admin().post("/api/secrets/test", json={"what": "phone"}).json()["detail"]


def test_check_twilio_says_plainly_when_the_account_is_still_a_trial(monkeypatch):
    """A trial account refuses every Astra call; 'Check Twilio' must not report it as working."""
    monkeypatch.setenv("TELEPHONY_PROVIDER", "twilio")
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "AC" + "f" * 27 + "fd364")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "fake-token")
    monkeypatch.setenv("TELEPHONY_FROM", "+10000000002")
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://testserver")
    import httpx

    class Resp:
        status_code = 200

        def __init__(self, kind):
            self.kind = kind

        def json(self):
            return {"friendly_name": "My First Twilio Account", "type": self.kind, "status": "active"}

    monkeypatch.setattr(httpx, "get", lambda *a, **k: Resp("Trial"))
    r = admin().post("/api/secrets/test", json={"what": "phone"}).json()
    assert not r["ok"] and "Trial" in r["detail"] and "fd364" in r["detail"] and "Call link" in r["detail"]
    monkeypatch.setattr(httpx, "get", lambda *a, **k: Resp("Full"))
    r = admin().post("/api/secrets/test", json={"what": "phone"}).json()
    assert r["ok"] and "Full" in r["detail"]


# ------------------------------------------------------------------ Twilio set up on the Secrets screen
def test_secrets_screen_catches_twilio_copy_paste_mistakes():
    boss, _, _ = invite_and_join(admin(), "org_admin", new_org())
    api_key_sid = "SK" + secrets.token_hex(16)                          # an API key SID pasted as the Auth Token
    r = boss.put("/api/secrets", json={"values": {"TWILIO_AUTH_TOKEN": api_key_sid}})
    assert r.status_code == 400 and "API key SID" in r.json()["detail"] and api_key_sid not in r.text
    assert boss.put("/api/secrets", json={"values": {"TWILIO_ACCOUNT_SID": "12345"}}).status_code == 400
    assert boss.put("/api/secrets", json={"values": {"TELEPHONY_FROM": "098450 11223"}}).status_code == 400


def test_saving_twilio_keys_turns_phone_calls_on_and_says_what_is_missing(monkeypatch):
    monkeypatch.setenv("TELEPHONY_PROVIDER", "none")
    monkeypatch.delenv("PUBLIC_BASE_URL", raising=False)
    org = new_org()
    boss, _, _ = invite_and_join(admin(), "org_admin", org)
    out = _save(boss, {"TELEPHONY_PROVIDER": "", "TWILIO_ACCOUNT_SID": "AC" + secrets.token_hex(16),
                       "TWILIO_AUTH_TOKEN": secrets.token_hex(16), "TELEPHONY_FROM": "+10000000003"})
    assert _field(out, "TELEPHONY_PROVIDER")["value"] == "twilio"           # chosen for them: keys alone did nothing before
    assert out["phone"]["ready"] is False and any("PUBLIC_BASE_URL" in w for w in out["phone"]["warnings"])
    assert "PUBLIC_BASE_URL" not in [f["name"] for g in out["groups"] for f in g["fields"]]   # platform setting only
    assert boss.put("/api/secrets", json={"values": {"PUBLIC_BASE_URL": "https://evil.example.com"}}).status_code == 403

    a = admin()
    assert a.put("/api/secrets", json={"values": {"PUBLIC_BASE_URL": "http://localhost:3000"}}).status_code == 400
    _save(a, {"PUBLIC_BASE_URL": "https://kyc.example.com/"})
    try:
        assert telephony.base_url() == "https://kyc.example.com"
        assert boss.get("/api/secrets").json()["phone"]["ready"] is True
        # the call screen now offers the phone, and a phone call dials with the organisation's own account
        dialled = []
        monkeypatch.setattr(telephony, "place_call", lambda to, cid: (dialled.append(settings.get("TWILIO_ACCOUNT_SID")) or True, "CAx"))
        cust = boss.post("/api/customers", json={"name": "Phone Test", "phone": "9845" + str(secrets.randbelow(10**6)).zfill(6),
                                                  "date_of_birth": "1990-01-15", "pan_last4": "1234", "language": "en",
                                                  "address": "1 MG Road, Hubli 580020"})
        assert cust.status_code == 200, cust.text
        r = boss.post("/api/calls", json={"customer_id": cust.json()["id"], "language": "en", "channel": "phone"})
        assert r.status_code == 200, r.text
        with settings.use_org(org):
            assert dialled == [settings.get("TWILIO_ACCOUNT_SID")]
    finally:
        _save(a, {"PUBLIC_BASE_URL": ""})


def test_twilio_keys_without_a_provider_explain_why_calls_stay_in_the_browser(monkeypatch):
    monkeypatch.setenv("TELEPHONY_PROVIDER", "none")
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "AC" + secrets.token_hex(16))
    st = telephony.status()
    assert not st["ready"] and any("Choose twilio" in w for w in st["warnings"])


def test_an_api_key_sid_as_token_stops_dialling_and_a_401_is_explained(monkeypatch):
    monkeypatch.setenv("TELEPHONY_PROVIDER", "twilio")
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "AC" + secrets.token_hex(16))
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "SK" + secrets.token_hex(16))   # saved before the Secrets screen checked it
    monkeypatch.setenv("TELEPHONY_FROM", "+10000000004")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://kyc.example.com")
    st = telephony.status()
    assert not st["ready"] and any("API key SID" in w for w in st["warnings"])

    class Refused:
        status_code = 401

        def json(self):
            return {"code": 20003, "message": "Authenticate"}
    assert "Auth Token" in telephony._twilio_error(Refused())

    class Trial:
        status_code = 400

        def json(self):
            return {"code": 21219, "message": "The number is unverified. Trial accounts cannot call unverified numbers."}
    assert "21219" in telephony._twilio_error(Trial()) and "unverified" in telephony._twilio_error(Trial())


def test_a_refused_dial_fails_at_once_and_says_whether_to_retry(monkeypatch):
    """One request, no fallbacks: a trial account cannot run Astra's calls at all, and the old retries (fewer
    options, a 10-minute limit) only made each error take seconds to appear."""
    monkeypatch.setenv("TELEPHONY_PROVIDER", "twilio")
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "AC" + secrets.token_hex(16))
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", secrets.token_hex(16))
    monkeypatch.setenv("TELEPHONY_FROM", "+10000000005")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://kyc.example.com")
    monkeypatch.setenv("RECORD_CALLS", "on")
    import httpx
    sent = []

    class R:
        def __init__(self, code, body):
            self.status_code, self._body = code, body

        def json(self):
            return self._body

    def answer(code, body):
        def post(url, data, auth, timeout):
            sent.append(dict(data))
            return R(code, body)
        return post

    # accepted: recording and the status callback are asked for in the one request
    monkeypatch.setattr(httpx, "post", answer(201, {"sid": "CA" + "b" * 32}))
    ok, ref = telephony.place_call("9845011223", "c1")
    assert ok and ref == "CA" + "b" * 32 and len(sent) == 1
    assert sent[0]["Record"] == "true" and "StatusCallback" in sent[0] and "/api/telephony/twilio/answer" in sent[0]["Url"]

    # set-up problems: one request, explained, never retried
    for code, body in [(400, {"code": 0, "message": "Invalid or disallowed parameters provided - trial accounts have "
                                                    "limited parameter access"}),
                       (400, {"code": 21215, "message": "Geo Permission configuration is not permitting call"}),
                       (400, {"code": 21210, "message": "'From' phone number not verified"}),
                       (400, {"code": 21211, "message": "Invalid 'To' Phone Number"}),
                       (401, {"code": 20003, "message": "Authenticate"})]:
        sent.clear()
        monkeypatch.setattr(httpx, "post", answer(code, body))
        ok, ref = telephony.place_call("9845011223", "c2")
        assert not ok and len(sent) == 1, (code, body)
        assert telephony.can_retry(ref) is False, ref

    # Twilio down or busy: worth another try later
    for code in (500, 503, 429):
        monkeypatch.setattr(httpx, "post", answer(code, {"code": 0, "message": "Service unavailable"}))
        ok, ref = telephony.place_call("9845011223", "c4")
        assert not ok and telephony.can_retry(ref) is True, code

    def unreachable(*a, **k):
        raise httpx.ConnectError("no route")
    monkeypatch.setattr(httpx, "post", unreachable)
    ok, ref = telephony.place_call("9845011223", "c5")
    assert not ok and telephony.can_retry(ref) is True


def test_call_time_limit_never_exceeds_four_hours(monkeypatch):
    """Production, 13 Dec 12:01: "Twilio HTTP 400 (error 13216): Invalid TimeLimit value". At noon the seconds left
    until the 6 pm hard stop (~21500) were over Twilio's 4-hour maximum, so every call before 2 pm failed."""
    monkeypatch.setenv("TELEPHONY_PROVIDER", "twilio")
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "AC" + secrets.token_hex(16))
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", secrets.token_hex(16))
    monkeypatch.setenv("TELEPHONY_FROM", "+10000000006")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://kyc.example.com")
    import httpx
    from server import hours
    sent = []

    class R:
        def __init__(self, code, body):
            self.status_code, self._body = code, body

        def json(self):
            return self._body

    def twilio(url, data, auth, timeout):
        sent.append(dict(data))
        if int(data["TimeLimit"]) > 14400:
            return R(400, {"code": 13216, "message": "Invalid TimeLimit value"})
        return R(201, {"sid": "CA" + "d" * 32})
    monkeypatch.setattr(httpx, "post", twilio)
    monkeypatch.setattr(hours, "seconds_left", lambda *a, **k: 21540)   # 12:01 pm, hard stop at 6 pm
    ok, ref = telephony.place_call("9845011223", "noon1")
    assert ok and ref == "CA" + "d" * 32, ref
    assert len(sent) == 1 and sent[0]["TimeLimit"] == "14400"

    sent.clear()
    monkeypatch.setattr(hours, "seconds_left", lambda *a, **k: 3600)   # 5 pm: the hard stop is sooner, it wins
    ok, _ = telephony.place_call("9845011223", "late1")
    assert ok and sent[0]["TimeLimit"] == "3600"
