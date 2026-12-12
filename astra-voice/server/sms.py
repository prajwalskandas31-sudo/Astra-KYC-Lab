"""SMS for the one-time call code.

SMS_PROVIDER
  demo    (default) nothing leaves the machine. Messages go to an outbox shown
          on the call screen as the customer's phone, so the flow can be demoed.
  twilio  TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, SMS_FROM
  exotel  EXOTEL_SID, EXOTEL_API_KEY, EXOTEL_API_TOKEN, EXOTEL_SUBDOMAIN (api.exotel.com), SMS_FROM
  plivo   PLIVO_AUTH_ID, PLIVO_AUTH_TOKEN, SMS_FROM

India: commercial SMS must use a DLT-registered sender and template. Set
DLT_ENTITY_ID and DLT_TEMPLATE_ID; the body below must match the registered
template exactly ({#var#} = the code).
"""

import logging
import os

import httpx

from . import settings

log = logging.getLogger("astra.sms")

TEMPLATE = os.getenv(
    "SMS_TEMPLATE",
    "{code} is your {business} KYC call code. Read it only to the {business} call you are on now. "
    "{business} never asks for bank OTP or PIN.",
)


def provider() -> str:
    return (settings.get("SMS_PROVIDER", "demo").strip().lower() or "demo")


def status() -> dict:
    p = provider()
    need = {
        "twilio": ["TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "SMS_FROM"],
        "exotel": ["EXOTEL_SID", "EXOTEL_API_KEY", "EXOTEL_API_TOKEN", "SMS_FROM"],
        "plivo": ["PLIVO_AUTH_ID", "PLIVO_AUTH_TOKEN", "SMS_FROM"],
    }.get(p, [])
    missing = [k for k in need if not settings.get(k)]
    warnings = []
    if p not in ("demo", "twilio", "exotel", "plivo"):
        warnings.append(f"Unknown SMS_PROVIDER '{p}'. SMS call codes cannot be sent; calls continue without them and are flagged for staff.")
    elif missing:
        warnings.append(f"SMS_PROVIDER={p} but {', '.join(missing)} not set. SMS call codes cannot be sent.")
    if p != "demo" and not (settings.get("DLT_TEMPLATE_ID") and settings.get("DLT_ENTITY_ID")) and p != "twilio":
        warnings.append("DLT_ENTITY_ID / DLT_TEMPLATE_ID not set: Indian operators drop unregistered commercial SMS.")
    return {"provider": p, "ready": p == "demo" or (p in ("twilio", "exotel", "plivo") and not missing), "warnings": warnings}


def body(code: str, business: str) -> str:
    return TEMPLATE.format(code=code, business=business)


def _e164(phone: str) -> str:
    d = "".join(ch for ch in phone if ch.isdigit())
    if len(d) == 10:
        d = "91" + d
    return "+" + d


def send(to: str, text: str) -> tuple[bool, str]:
    """Returns (sent, provider_info). Never raises."""
    p = provider()
    if p == "demo":
        return True, "demo outbox"
    if not status()["ready"]:
        return False, "provider not configured"
    try:
        if p == "twilio":
            sid = settings.get("TWILIO_ACCOUNT_SID")
            r = httpx.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                           data={"To": _e164(to), "From": settings.get("SMS_FROM"), "Body": text},
                           auth=(sid, settings.get("TWILIO_AUTH_TOKEN")), timeout=10)
        elif p == "exotel":
            sid, sub = settings.get("EXOTEL_SID"), settings.get("EXOTEL_SUBDOMAIN", "api.exotel.com")
            data = {"From": settings.get("SMS_FROM"), "To": _e164(to), "Body": text}
            if settings.get("DLT_ENTITY_ID"):
                data |= {"DltEntityId": settings.get("DLT_ENTITY_ID"), "DltTemplateId": settings.get("DLT_TEMPLATE_ID", "")}
            r = httpx.post(f"https://{sub}/v1/Accounts/{sid}/Sms/send.json", data=data,
                           auth=(settings.get("EXOTEL_API_KEY"), settings.get("EXOTEL_API_TOKEN")), timeout=10)
        else:  # plivo
            aid = settings.get("PLIVO_AUTH_ID")
            payload = {"src": settings.get("SMS_FROM"), "dst": _e164(to).lstrip("+"), "text": text}
            if settings.get("DLT_ENTITY_ID"):
                payload |= {"dlt_entity_id": settings.get("DLT_ENTITY_ID"), "dlt_template_id": settings.get("DLT_TEMPLATE_ID", "")}
            r = httpx.post(f"https://api.plivo.com/v1/Account/{aid}/Message/", json=payload,
                           auth=(aid, settings.get("PLIVO_AUTH_TOKEN")), timeout=10)
        if r.status_code >= 300:
            log.warning("SMS via %s failed: HTTP %s", p, r.status_code)
            return False, f"{p} HTTP {r.status_code}"
        return True, p
    except Exception as e:
        log.warning("SMS via %s failed: %s", p, e)
        return False, f"{p} error"
