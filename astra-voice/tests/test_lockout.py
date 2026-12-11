"""Login limits count per network address, so a stranger guessing cannot lock the real person out,
and phone calls never depend on the demo SMS outbox. The app sits behind Caddy, which appends the
visitor's address to X-Forwarded-For; the direct peer is then a private address."""

import secrets
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from server import main
from server.db import SessionLocal, SmsLog
from server.main import _client_ip, app
from tests.test_breakit import TEST_PW, session
from tests.test_breakit2 import new_customer
from tests.test_scenarios import fake_twilio, hook, spoken_dob  # noqa: F401  (fake_twilio is a fixture)

pytestmark = pytest.mark.usefixtures("leave_no_trace")


def from_address(ip):
    """A visitor at `ip`, reaching the app through the proxy."""
    c = TestClient(app, client=("172.17.0.1", 40000), raise_server_exceptions=False)
    c.headers.update({"X-Forwarded-For": ip, "X-Astra": "1"})
    return c


def staff_user():
    name = f"lock{secrets.token_hex(3)}"
    assert session().post("/api/users", json={"username": name, "password": TEST_PW, "role": "agent"}).status_code == 200
    return name


@pytest.fixture
def real_limits(monkeypatch):
    monkeypatch.setattr(main, "LOGIN_FAILS_PER_ACCOUNT_AND_ADDRESS", 5)
    monkeypatch.setattr(main, "LOGIN_FAILS_PER_ADDRESS", 20)
    monkeypatch.setattr(main, "LOGIN_FAILS_PER_ACCOUNT", 50)
    main._LOGIN_FAILS.hits.clear()
    main._ACCOUNT_FAILS.hits.clear()


def test_a_stranger_guessing_cannot_lock_the_real_user_out(real_limits):
    name = staff_user()
    stranger, owner = from_address("203.0.113.7"), from_address("198.51.100.20")
    codes = [stranger.post("/api/auth/login", json={"username": name, "password": f"guess{i}"}).status_code for i in range(7)]
    assert codes[:5] == [401] * 5 and codes[5:] == [429, 429], codes
    assert stranger.post("/api/auth/login", json={"username": name, "password": TEST_PW}).status_code == 429
    assert owner.post("/api/auth/login", json={"username": name, "password": TEST_PW}).status_code == 200


def test_one_address_spraying_many_accounts_is_stopped(real_limits):
    sprayer = from_address("203.0.113.8")
    codes = [sprayer.post("/api/auth/login", json={"username": f"user{i}", "password": "x"}).status_code for i in range(22)]
    assert codes[-1] == 429 and codes.count(401) == 20, codes
    assert from_address("198.51.100.21").post("/api/auth/login", json={"username": "user1", "password": "x"}).status_code == 401


def test_unknown_and_real_names_get_the_same_answers(real_limits):
    """Locking only real accounts would tell an attacker which names exist."""
    a, b = from_address("203.0.113.9"), from_address("203.0.113.10")
    real, fake = staff_user(), f"nobody{secrets.token_hex(3)}"
    ra = [a.post("/api/auth/login", json={"username": real, "password": "x"}).status_code for _ in range(6)]
    rb = [b.post("/api/auth/login", json={"username": fake, "password": "x"}).status_code for _ in range(6)]
    assert ra == rb, (ra, rb)


def test_an_account_attacked_from_many_addresses_locks_as_a_last_resort(real_limits):
    name = staff_user()
    for i in range(50):
        from_address(f"203.0.113.{100 + i}").post("/api/auth/login", json={"username": name, "password": "x"})
    assert from_address("198.51.100.22").post("/api/auth/login", json={"username": name, "password": TEST_PW}).status_code == 429


def test_success_clears_that_address_count(real_limits):
    name = staff_user()
    me = from_address("198.51.100.23")
    for _ in range(4):
        me.post("/api/auth/login", json={"username": name, "password": "typo"})
    assert me.post("/api/auth/login", json={"username": name, "password": TEST_PW}).status_code == 200
    for _ in range(4):
        assert me.post("/api/auth/login", json={"username": name, "password": "typo"}).status_code == 401


@pytest.mark.parametrize("peer,fwd,expected", [
    ("172.17.0.1", "203.0.113.5", "203.0.113.5"),                    # through the proxy
    ("127.0.0.1", "1.2.3.4, 203.0.113.5", "203.0.113.5"),            # visitor typed a fake first entry: ignored
    ("8.8.8.8", "1.2.3.4", "8.8.8.8"),                               # not through the proxy: the header is not trusted
    ("172.17.0.1", "", "172.17.0.1"),
    ("10.0.0.5", "1.2.3.4", "10.0.0.5"),                             # a private address that is not our proxy
    ("127.0.0.1", "2001:db8:abcd:12:aaaa::1", "2001:db8:abcd:12::/64"),  # IPv6: one /64 is one visitor
])
def test_the_visitor_address_cannot_be_forged(peer, fwd, expected):
    req = SimpleNamespace(client=SimpleNamespace(host=peer), headers={"x-forwarded-for": fwd} if fwd else {})
    assert _client_ip(req) == expected


def test_a_phone_call_does_not_wait_for_a_demo_sms_code(fake_twilio):
    """Real calls with SMS in demo mode: the customer can never receive the code, so it is skipped and flagged."""
    c = session()
    cust = new_customer(c)
    cid = c.post("/api/calls", json={"customer_id": cust["id"], "channel": "phone"}).json()["call_id"]
    t = main.telephony.call_token(cid)
    raw = TestClient(app)
    step = None
    for said in ["yes", "no", spoken_dob(cust)]:
        hook(raw, f"/api/telephony/twilio/turn?call_id={cid}&t={t}", {"SpeechResult": said, "Confidence": "0.9"})
        step = c.get(f"/api/calls/{cid}").json()
    with SessionLocal() as db:
        assert not db.query(SmsLog).filter(SmsLog.call_id == cid, SmsLog.status == "sent").count()
    rec = c.get(f"/api/calls/{cid}").json()
    assert "not sent" in str(rec["verification"]).lower(), rec["verification"]
    warnings = c.get("/api/system/warnings").json()["warnings"]
    assert any("SMS is in demo mode" in w for w in warnings), warnings


def test_rotating_through_an_ipv6_block_does_not_reset_the_count(real_limits):
    name = staff_user()
    codes = [from_address(f"2001:db8:abcd:12::{i + 1:x}").post("/api/auth/login", json={"username": name, "password": "x"}).status_code
             for i in range(7)]
    assert codes[5:] == [429, 429], codes
    assert from_address("2001:db8:ffff::1").post("/api/auth/login", json={"username": name, "password": TEST_PW}).status_code == 200


def test_a_burst_of_parallel_guesses_cannot_overshoot_the_limit(real_limits):
    import threading
    from concurrent.futures import ThreadPoolExecutor
    name = staff_user()
    c = from_address("203.0.113.50")
    barrier = threading.Barrier(12)

    def go(i):
        barrier.wait()
        return c.post("/api/auth/login", json={"username": name, "password": f"g{i}"}).status_code
    with ThreadPoolExecutor(12) as ex:
        codes = list(ex.map(go, range(12)))
    assert codes.count(401) <= 5, codes


def test_flooding_the_address_store_cannot_evict_an_account_count(real_limits, monkeypatch):
    """Thousands of made-up names from thousands of addresses fill the capped store; the account count survives."""
    monkeypatch.setattr(main._LOGIN_FAILS, "max_keys", 50)
    name = staff_user()
    for i in range(50):
        from_address(f"203.0.113.{i + 1}").post("/api/auth/login", json={"username": name, "password": "x"})
        from_address(f"198.18.{i}.1").post("/api/auth/login", json={"username": f"junk{i}", "password": "x"})
    assert len(main._LOGIN_FAILS.hits) <= 50
    assert from_address("198.51.100.30").post("/api/auth/login", json={"username": name, "password": TEST_PW}).status_code == 429
