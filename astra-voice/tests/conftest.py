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
os.environ["BACKGROUND_JOBS"] = "off"
os.environ["WEBHOOK_SECRET"] = "hook-secret"
os.environ.pop("SARVAM_API_KEY", None)
os.environ["VOICE_PROVIDER"] = "sarvam"  # requested but no key -> must fall back, not crash
for k in ("TELEPHONY_PROVIDER", "SMS_PROVIDER", "CRM_WEBHOOK_URL", "TWILIO_AUTH_TOKEN"):
    os.environ.pop(k, None)
