"""Test environment: throwaway database, fast password hashing, no background jobs, no keys."""

import base64
import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_PATH"] = os.path.join(_tmp, "test.db")
os.environ["ANCHOR_LOG_PATH"] = os.path.join(_tmp, "anchors", "anchor-log.jsonl")
os.environ["ASTRA_DATA_KEY"] = base64.b64encode(b"k" * 32).decode()
os.environ["ADMIN_PASSWORD"] = "test-admin-password"
os.environ["PBKDF2_ITERATIONS"] = "1000"
os.environ["SMS_CODES_PER_HOUR"] = "1000"   # scenario suites call the same seeded people many times; flood tests set 5
os.environ["LOGIN_FAILS_PER_ADDRESS"] = "100000"   # every test client shares one address; test_lockout sets real limits
os.environ["LOGIN_FAILS_PER_ACCOUNT"] = "100000"
os.environ["BACKGROUND_JOBS"] = "off"
os.environ["MAX_DIALS_PER_ROUND"] = "1000"   # the shared test database holds many queued calls; dial them all
os.environ["CALL_WINDOW"] = "00:00-23:59"   # suites run at any hour; calling-hours tests set the real 09:00-18:00
os.environ["WEBHOOK_SECRET"] = "hook-secret"
os.environ.pop("SARVAM_API_KEY", None)
os.environ["VOICE_PROVIDER"] = "sarvam"  # requested but no key -> must fall back, not crash
os.environ["ASTRA_LLM"] = "off"   # "auto" would pick up a developer's own model key from .env: tests never call a model
os.environ["ASTRA_TTS_WARM"] = "off"   # no speech made in the background while "dialling": tests that check it turn it on
for k in ("TELEPHONY_PROVIDER", "SMS_PROVIDER", "CRM_WEBHOOK_URL", "TWILIO_AUTH_TOKEN"):
    os.environ.pop(k, None)


# ------------------------------------------------------------------ no paid calls, ever
# Twilio's free credit is a few dozen minutes: no test may reach a real telephony or SMS API.
# Any request to these hosts fails the test loudly instead of dialling.
import httpx  # noqa: E402
import pytest  # noqa: E402

_PAID = ("twilio.com", "plivo.com", "exotel.com", "exotel.in")
_real_post, _real_send = httpx.post, httpx.Client.send


def _refuse(url) -> None:
    if any(h in str(url) for h in _PAID):
        raise RuntimeError(f"a test tried to reach a paid telephony API: {url}")


@pytest.fixture(autouse=True)
def no_paid_calls(monkeypatch):
    def post(url, *a, **k):
        _refuse(url)
        return _real_post(url, *a, **k)

    def send(self, request, *a, **k):
        _refuse(request.url)
        return _real_send(self, request, *a, **k)

    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(httpx.Client, "send", send)


@pytest.fixture(scope="module")
def leave_no_trace():
    """For suites that hammer the shared test database: remove the forms, callbacks and workflows they made, so
    tests that run later (and count forms, or read the newest callback) see the same world they always did."""
    from server.db import Callback, Form, SessionLocal, Workflow, init_db
    init_db()
    kinds = (Form, Callback, Workflow)
    with SessionLocal() as db:
        before = {k: {r.id for r in db.query(k.id)} for k in kinds}
    yield
    with SessionLocal() as db:
        for k in kinds:
            db.query(k).filter(k.id.notin_(before[k])).delete(synchronize_session=False) if before[k] else db.query(k).delete()
        db.commit()


@pytest.fixture(autouse=True)
def fresh_login_counts():
    """Every test client shares one address; start each test with no failed logins remembered."""
    from server import main
    main._LOGIN_FAILS.hits.clear()
    main._ACCOUNT_FAILS.hits.clear()
    yield


@pytest.fixture(autouse=True)
def fresh_model_budgets():
    """Gemini budgets are shared per API key across the whole server; each test starts with clean counters."""
    from server import llm
    llm._SHARED_BUDGETS.clear()
    yield
    llm._SHARED_BUDGETS.clear()
