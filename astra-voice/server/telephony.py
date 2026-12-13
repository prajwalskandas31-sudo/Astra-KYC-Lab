"""Real phone calls (PSTN) and missed-call callbacks.

TELEPHONY_PROVIDER
  none    (default) calls run in the browser simulator only.
  twilio  Outbound calls + speech dialogue via TwiML <Gather input="speech">.
          TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TELEPHONY_FROM (your Twilio number).
  plivo   Outbound calls + speech dialogue via Plivo XML <GetInput inputType="speech">.
          PLIVO_AUTH_ID, PLIVO_AUTH_TOKEN, TELEPHONY_FROM.
  exotel  Speech dialogue over Exotel's bidirectional audio stream (exotel_stream.py): Exotel sends the call's
          audio to wss://PUBLIC_BASE_URL/api/telephony/exotel/stream, Sarvam turns it into text and back
          (SARVAM_API_KEY), and Astra's usual turn logic decides what to say.
          Outbound: without EXOTEL_FLOW_URL the call is placed with Exotel's "Connect Voice AI" API (StreamUrl),
          which streams straight to us. With EXOTEL_FLOW_URL the customer is connected to that flow instead; put a
          Voicebot applet in it whose URL is .../api/telephony/exotel/stream?key=WEBHOOK_SECRET (we find the call
          by Exotel's call SID). The same applet on an inbound flow lets customers ring Astra.
          EXOTEL_SID, EXOTEL_API_KEY, EXOTEL_API_TOKEN, EXOTEL_SUBDOMAIN (api.exotel.com or api.in.exotel.com),
          TELEPHONY_FROM (your ExoPhone), PUBLIC_BASE_URL.

PUBLIC_BASE_URL  https URL the provider can reach (e.g. https://kyc.example.com or an ngrok URL).

Calling number: an organisation that uses the platform's phone account can be given a dedicated number
(Organisation page: the org admin requests it, a platform admin assigns it). From then on every call to that
organisation's customers comes from that number only, and the number is never used for anyone else. An
organisation with its own phone account (Secrets screen) calls from its own TELEPHONY_FROM.

Hard stop: every outbound call carries a provider time limit that ends it at the close of the calling hours
(hours.py), and no call starts in the last MIN_CALL_SECONDS before it.

Every webhook URL carries a per-call HMAC token, so nobody can drive a call by
guessing its ID. Twilio requests are additionally checked with X-Twilio-Signature
when TWILIO_AUTH_TOKEN is set. The missed-call webhook needs ?key=WEBHOOK_SECRET.

Missed call: the customer gives a missed call to TELEPHONY_FROM. The provider
calls /api/telephony/missed-call; we reject the call (customer is not charged),
match the number to a customer through the encrypted-phone blind index and
schedule a callback. The callback worker dials them back.
"""

import base64
import hashlib
import hmac
import logging
import os
import time
from urllib.parse import urlencode
import re
from xml.sax.saxutils import escape as _escape

# Characters XML 1.0 cannot carry (control codes, U+FFFE/FFFF). One pasted into a customer's name would make
# the whole answer unreadable to the phone network, and every call to that person would drop.
_XML_BAD = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def escape(text: str) -> str:
    return _escape(_XML_BAD.sub("", text or ""), {'"': "&quot;"})

import httpx

from . import hours, security, settings
from .prompts import SPEECH_LOCALES

log = logging.getLogger("astra.telephony")

# Voices are configurable because provider voice catalogues change.
TWILIO_VOICES = {"en": "Polly.Aditi", "hi": "Polly.Aditi", "kn": "Google.kn-IN-Standard-A",
                 "ta": "Google.ta-IN-Standard-A", "te": "Google.te-IN-Standard-A",
                 "mr": "Google.mr-IN-Standard-A", "bn": "Google.bn-IN-Standard-A", "gu": "Google.gu-IN-Standard-A",
                 "ml": "Google.ml-IN-Standard-A", "pa": "Google.pa-IN-Standard-A",
                 # Odia: no stock Twilio voice is known to work; set TWILIO_VOICE_OR to one your account supports.
                 "or": "Polly.Aditi"}
for _l in list(TWILIO_VOICES):
    TWILIO_VOICES[_l] = os.getenv(f"TWILIO_VOICE_{_l.upper()}", TWILIO_VOICES[_l])

GATHER_TIMEOUT = int(os.getenv("TELEPHONY_SILENCE_SECONDS") or "6")
WRITING_TIMEOUT = 20   # form help: the customer is writing, so wait longer before speaking again


def provider() -> str:
    return (settings.get("TELEPHONY_PROVIDER", "none").strip().lower() or "none")


def dedicated_number(org_id: str | None) -> str | None:
    """The number assigned to this organisation by a platform admin, if any."""
    if not org_id:
        return None
    from .db import Organization, SessionLocal   # late import: db imports security, not telephony
    try:
        with SessionLocal() as db:
            org = db.get(Organization, org_id)
            return org.calling_number if org and org.calling_number else None
    except Exception:
        return None


def calling_number() -> str:
    """The caller ID for the current organisation's calls: its own account's number, else its dedicated
    number on the platform account, else the platform's number."""
    org = settings.current_org()
    if org and not settings.bundle_owner("TELEPHONY_FROM", org):
        n = dedicated_number(org)
        if n:
            return n
    return settings.get("TELEPHONY_FROM")


def base_url() -> str:
    # platform level only (Secrets screen, then .env): an organisation never redirects the webhooks
    return settings.get("PUBLIC_BASE_URL", "", org_id=None).strip().rstrip("/")


def status() -> dict:
    p = provider()
    need = {
        "twilio": ["TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TELEPHONY_FROM", "PUBLIC_BASE_URL"],
        "plivo": ["PLIVO_AUTH_ID", "PLIVO_AUTH_TOKEN", "TELEPHONY_FROM", "PUBLIC_BASE_URL"],
        "exotel": ["EXOTEL_SID", "EXOTEL_API_KEY", "EXOTEL_API_TOKEN", "TELEPHONY_FROM", "PUBLIC_BASE_URL"],
    }.get(p, [])
    missing = [k for k in need if not (calling_number() if k == "TELEPHONY_FROM"
                                       else base_url() if k == "PUBLIC_BASE_URL" else settings.get(k))]
    warnings = []
    if p == "none" and settings.get("TWILIO_ACCOUNT_SID"):
        warnings.append("Twilio keys are saved but the Phone call provider is 'none'. Choose twilio on the Secrets screen.")
    if p not in ("none", "twilio", "plivo", "exotel"):
        warnings.append(f"Unknown TELEPHONY_PROVIDER '{p}'. Phone calls are disabled.")
    elif missing:
        warnings.append(f"TELEPHONY_PROVIDER={p} but {', '.join(missing)} not set. Phone calls are disabled.")
    bad_token = p == "twilio" and settings.get("TWILIO_AUTH_TOKEN").startswith("SK")
    if bad_token:
        warnings.append("The Twilio Auth Token is an API key SID (starts with SK). Twilio will refuse it: "
                        "paste the Auth Token from Account Info instead.")
    if p != "none" and not os.getenv("WEBHOOK_SECRET"):
        warnings.append("WEBHOOK_SECRET not set: the missed-call webhook is disabled.")
    if p == "exotel" and base_url() and not base_url().startswith("https://"):
        warnings.append("PUBLIC_BASE_URL should start with https://: Exotel streams call audio only to a secure (wss) address.")
    no_voice = p == "exotel" and not settings.get("SARVAM_API_KEY", "").strip()
    if no_voice:
        warnings.append("Exotel calls need SARVAM_API_KEY: Exotel streams raw audio, and Sarvam turns it into text "
                        "and back. Without it Exotel calls are disabled.")
    ready = p in ("twilio", "plivo", "exotel") and not missing and not bad_token and not no_voice
    org = settings.current_org()
    return {"provider": p, "ready": ready, "speech_dialogue": ready,
            "missed_call": ready and bool(os.getenv("WEBHOOK_SECRET")), "warnings": warnings,
            "number": calling_number() if ready else "",
            "dedicated": bool(ready and org and not settings.bundle_owner("TELEPHONY_FROM", org) and dedicated_number(org)),
            "hours": hours.fmt(hours.window(org)), "open_now": hours.can_start(org_id=org)}


# ------------------------------------------------------------------ per-call webhook tokens
def call_token(call_id: str) -> str:
    return hmac.new(security._derive(b"telephony-webhooks"), call_id.encode(), hashlib.sha256).hexdigest()[:32]


def check_token(call_id: str, token: str) -> bool:
    return bool(token) and hmac.compare_digest(call_token(call_id), token)


def webhook_url(kind: str, call_id: str, p: str | None = None) -> str:
    p = p or provider()
    return f"{base_url()}/api/telephony/{p}/{kind}?{urlencode({'call_id': call_id, 't': call_token(call_id)})}"


def twilio_signature_ok(url: str, params: dict, signature: str) -> bool:
    """https://www.twilio.com/docs/usage/security#validating-requests"""
    token = settings.get("TWILIO_AUTH_TOKEN", "")
    if not token:
        return True
    payload = url + "".join(k + params[k] for k in sorted(params))
    want = base64.b64encode(hmac.new(token.encode(), payload.encode(), hashlib.sha1).digest()).decode()
    return hmac.compare_digest(want, signature or "")


def record_calls() -> bool:
    """Twilio calls are recorded unless RECORD_CALLS=off (the greeting already says the call is recorded)."""
    return provider() == "twilio" and settings.get("RECORD_CALLS", "on").strip().lower() not in ("off", "0", "false", "no")


def start_recording(call_sid: str, call_id: str, org_id: str | None = None) -> bool:
    """Start recording a call already in progress (incoming calls). Twilio only."""
    with settings.use_org(org_id):
        sid, token = settings.get("TWILIO_ACCOUNT_SID"), settings.get("TWILIO_AUTH_TOKEN")
        if not (record_calls() and sid and token and re.fullmatch(r"CA[0-9a-f]{32}", call_sid or "")):
            return False
        try:
            r = httpx.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Calls/{call_sid}/Recordings.json",
                           data={"RecordingChannels": "dual", "RecordingStatusCallback": webhook_url("recording", call_id),
                                 "RecordingStatusCallbackEvent": "completed"}, auth=(sid, token), timeout=15)
        except httpx.HTTPError as e:
            log.warning("Could not start recording call %s: %s", call_id, e)
            return False
        if r.status_code >= 300:
            log.warning("Twilio would not record call %s: HTTP %s", call_id, r.status_code)
        return r.status_code < 300


def fetch_recording(recording_sid: str) -> tuple[bytes, str] | None:
    """The call audio from Twilio (MP3), with the account's credentials. None if it is not available."""
    sid, token = settings.get("TWILIO_ACCOUNT_SID"), settings.get("TWILIO_AUTH_TOKEN")
    if not (sid and token and re.fullmatch(r"RE[0-9a-f]{32}", recording_sid or "")):
        return None
    try:
        r = httpx.get(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Recordings/{recording_sid}.mp3",
                      auth=(sid, token), timeout=30, follow_redirects=True)
    except httpx.HTTPError as e:
        log.warning("Could not fetch recording %s: %s", recording_sid, e)
        return None
    if r.status_code != 200:
        log.warning("Twilio recording %s: HTTP %s", recording_sid, r.status_code)
        return None
    return r.content, "audio/mpeg"


# ------------------------------------------------------------------ outbound
def _e164(phone: str) -> str:
    d = "".join(ch for ch in phone if ch.isdigit())
    return "+" + ("91" + d if len(d) == 10 else d)


def _twilio_error(r) -> str:
    """Twilio's own reason (e.g. an unverified number on a trial account), so staff know what to fix."""
    if r.status_code == 401:
        return ("Twilio refused the Account SID and Auth Token (HTTP 401). On the Secrets screen paste the Auth Token "
                "from the Twilio Console home page, Account Info (32 characters, not an SK... API key)")
    try:
        body = r.json()
    except ValueError:
        body = {}
    msg = str(body.get("message") or "")[:300]
    if "trial accounts have limited parameter access" in msg.lower():
        # https://www.twilio.com/docs/usage/trials/try-out-voice: API calls from a trial may only use Twilio's sample
        # scripts, never this app's own webhook, so no Astra call can be placed until the account is upgraded.
        return ("Twilio trial accounts cannot place Astra's calls: a trial may only dial Twilio's own sample scripts, "
                "not this app. Upgrade the Twilio account (add a payment method / credit) and try again")
    return f"Twilio HTTP {r.status_code}" + (f" (error {body.get('code')}): {msg}" if msg else "")


def exotel_number(number: str) -> str:
    """An ExoPhone as Exotel writes it: +919513886363 -> 09513886363 (other forms are passed through)."""
    d = "".join(ch for ch in number if ch.isdigit())
    return "0" + d[2:] if number.startswith("+91") and len(d) == 12 else number


class DialFailure(str):
    """Why a call could not be placed (the text staff see, as before) and whether trying again later can help.

    Only the provider being down or busy (HTTP 5xx, 429, no answer from its API) is worth a retry. Everything else
    is the account's set-up (wrong key, calling number not on the account, India not allowed, a trial account) or a
    bad customer number: it fails the same way every time until a person fixes it, so it is not retried."""
    retry: bool

    def __new__(cls, reason: str, retry: bool) -> "DialFailure":
        s = super().__new__(cls, reason)
        s.retry = retry
        return s


def can_retry(reason: str) -> bool:
    """Whether a failed dial may be tried again later (plain strings, from older code, count as retryable)."""
    return getattr(reason, "retry", True)


def _transient(status_code: int) -> bool:
    return status_code == 429 or status_code >= 500


# Twilio, Plivo and Exotel all refuse a call time limit above 4 hours (Twilio: error 13216 "Invalid TimeLimit
# value"). The limit is the seconds left until the calling window's hard stop, which is more than 4 hours for any
# call placed early in the day, so it is capped. A KYC call never needs 4 hours; the hard stop still holds.
MAX_CALL_SECONDS = 14400

STREAM_RATE = int(os.getenv("EXOTEL_STREAM_RATE") or "16000")   # 16 kHz audio gives speech-to-text more to work with


def stream_url(call_id: str = "", key: str = "") -> str:
    """The WebSocket Exotel streams a call's audio to: per-call token for calls we place, or the webhook key for a
    Voicebot applet in a flow (e.g. customers who ring in)."""
    q = {"sample-rate": STREAM_RATE}
    q |= {"call_id": call_id, "t": call_token(call_id)} if call_id else {"key": key}
    base = base_url()
    ws = "wss://" + base[len("https://"):] if base.startswith("https://") else "ws://" + base.split("://", 1)[-1]
    return f"{ws}/api/telephony/exotel/stream?{urlencode(q)}"


def twilio_live_audio() -> bool:
    """Twilio calls stream their audio both ways to Astra (Media Streams) instead of Twilio's <Gather>/<Say> turns.

    With <Gather>, the caller can only cut in when Twilio's recogniser notices speech, which on a phone line in
    Kannada it often does not, and Indic lines are read by a stock robotic voice. Over the stream, the same engine as
    Exotel calls runs (exotel_stream.py): Astra stops within ~0.4 s when the caller talks, and Sarvam hears and speaks
    the Indian languages. Needs the Sarvam API key; on by default when it is set."""
    return (provider() == "twilio" and bool(settings.get("SARVAM_API_KEY", "").strip())
            and settings.get("TWILIO_LIVE_AUDIO", "on").strip().lower() != "off" and not twilio_trial())


_TRIAL_CACHE: dict[str, tuple[float, bool]] = {}   # account SID -> (checked at, is a trial)
TRIAL_RECHECK_S = 3600   # a full account stays full: ask again hourly
TRIAL_RECHECK_TRIAL_S = 300   # a trial may be upgraded any minute: notice it within five


def twilio_trial() -> bool:
    """Is the Twilio account still a free trial? A trial replaces <Stream> with "this verb is not available on trial
    accounts" (twilio.com/docs/usage/trials/try-out-voice), so a caller would hear that instead of Astra: trial calls
    keep <Gather>/<Say>. Asked once an hour per account; if Twilio can't be reached, assume a full account."""
    sid = settings.get("TWILIO_ACCOUNT_SID", "").strip()
    if not sid:
        return False
    now = time.monotonic()
    hit = _TRIAL_CACHE.get(sid)
    if hit and now - hit[0] < (TRIAL_RECHECK_TRIAL_S if hit[1] else TRIAL_RECHECK_S):
        return hit[1]
    trial = False
    try:
        r = httpx.get(f"https://api.twilio.com/2010-04-01/Accounts/{sid}.json",
                      auth=(sid, settings.get("TWILIO_AUTH_TOKEN", "")), timeout=4)
        trial = r.status_code == 200 and str(r.json().get("type", "")).lower() == "trial"
    except Exception as e:   # never block a call on this check
        log.info("Could not ask Twilio for the account type (%s); assuming a full account", type(e).__name__)
    _TRIAL_CACHE[sid] = (now, trial)
    return trial


def twilio_stream_twiml(call_id: str) -> str:
    """Connect the call to Astra's audio stream. Twilio allows no query string on a stream URL, so the call and its
    token travel as <Parameter>s and arrive in the stream's start message."""
    base = base_url()
    ws = "wss://" + base[len("https://"):] if base.startswith("https://") else "ws://" + base.split("://", 1)[-1]
    return ('<?xml version="1.0" encoding="UTF-8"?><Response><Connect>'
            f'<Stream url="{escape(ws)}/api/telephony/twilio/stream">'
            f'<Parameter name="call_id" value="{escape(call_id)}"/>'
            f'<Parameter name="t" value="{escape(call_token(call_id))}"/>'
            '</Stream></Connect>'
            # When the stream closes Twilio goes on to the next verb. Without one it hangs up, so a stream that never
            # connected (or a voice that failed) left the caller in silence and then cut the call. This brings them
            # back to Astra, which carries on with Twilio's own voice, or says goodbye if the call has ended.
            f'<Redirect method="POST">{escape(webhook_url("answer", call_id, "twilio") + "&fallback=1")}</Redirect>'
            '</Response>')


def _exotel_error(r) -> str:
    """Exotel's own reason, so staff know what to fix (e.g. a number not whitelisted on a trial account)."""
    if r.status_code == 401:
        return ("Exotel refused the API key and token (HTTP 401). Copy both from Exotel: Developer settings, API "
                "Settings; and check the API host (api.exotel.com, or api.in.exotel.com for Mumbai accounts)")
    msg = ""
    try:
        body = r.json()
        ex = body.get("RestException") or body
        msg = str(ex.get("Message") or ex.get("message") or "")[:300]
    except ValueError:
        msg = (r.text or "")[:300]
    return f"Exotel HTTP {r.status_code}" + (f": {msg}" if msg else "")


def place_call(to_phone: str, call_id: str) -> tuple[bool, str]:
    """Start a real phone call. Returns (ok, provider call id or error)."""
    st = status()
    if not st["ready"]:
        return False, DialFailure("telephony not configured", retry=False)
    org = settings.current_org()
    limit = hours.seconds_left(org_id=org)
    if limit < hours.MIN_CALL_SECONDS:   # hard stop: never start a call that would run past closing time
        return False, DialFailure("outside calling hours", retry=True)
    limit = min(limit, MAX_CALL_SECONDS)   # providers refuse more than 4 hours (Twilio error 13216)
    caller_id = calling_number()
    p = provider()
    try:
        if p == "twilio":
            sid = settings.get("TWILIO_ACCOUNT_SID")
            base = {"To": _e164(to_phone), "From": caller_id,
                    "Url": webhook_url("answer", call_id), "Method": "POST",
                    "TimeLimit": str(limit)}   # the hard stop at the end of the calling window
            status_cb = {"StatusCallback": webhook_url("status", call_id), "StatusCallbackEvent": "completed", "Timeout": "30"}
            # Twilio keeps the audio; we keep only its recording id and stream it to signed-in staff.
            rec = ({"Record": "true", "RecordingChannels": "dual",
                    "RecordingStatusCallback": webhook_url("recording", call_id),
                    "RecordingStatusCallbackEvent": "completed"} if record_calls() else {})
            # One request. Retrying with fewer options (no recording, a 10-minute limit) never helped: a trial
            # account cannot run this app's calls at all, only Twilio's sample scripts, and the retries made every
            # error take seconds to appear. The error now says to upgrade (see _twilio_error).
            r = httpx.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Calls.json",
                           data=base | status_cb | rec, auth=(sid, settings.get("TWILIO_AUTH_TOKEN")), timeout=15)
            if r.status_code < 300:
                return True, r.json().get("sid", "")
            return False, DialFailure(_twilio_error(r), retry=_transient(r.status_code))
        if p == "plivo":
            aid = settings.get("PLIVO_AUTH_ID")
            r = httpx.post(f"https://api.plivo.com/v1/Account/{aid}/Call/",
                           json={"from": caller_id.lstrip("+"), "to": _e164(to_phone).lstrip("+"),
                                 "answer_url": webhook_url("answer", call_id), "answer_method": "POST",
                                 "hangup_url": webhook_url("status", call_id), "ring_timeout": 30,
                                 "time_limit": limit},
                           auth=(aid, settings.get("PLIVO_AUTH_TOKEN")), timeout=15)
            if r.status_code < 300:
                return True, str(r.json().get("request_uuid", ""))
            return False, DialFailure(f"plivo HTTP {r.status_code}", retry=_transient(r.status_code))
        # exotel: stream the call straight to us ("Connect Voice AI"), or connect it to a flow whose Voicebot
        # applet streams to us (EXOTEL_FLOW_URL). Either way the conversation runs in exotel_stream.py.
        sid = settings.get("EXOTEL_SID")
        sub = settings.get("EXOTEL_SUBDOMAIN", "api.exotel.com").strip() or "api.exotel.com"
        data = {"From": _e164(to_phone), "CallerId": exotel_number(caller_id),
                "TimeLimit": limit,   # already capped at MAX_CALL_SECONDS: Exotel refuses more than 4 hours
                "CustomField": call_id, "StatusCallback": webhook_url("status", call_id, "exotel")}
        flow = settings.get("EXOTEL_FLOW_URL", "").strip()
        if flow:
            data["Url"] = flow
        else:
            data |= {"StreamUrl": stream_url(call_id), "StreamType": "bidirectional"}
        r = httpx.post(f"https://{sub}/v1/Accounts/{sid}/Calls/connect.json", data=data,
                       auth=(settings.get("EXOTEL_API_KEY"), settings.get("EXOTEL_API_TOKEN")), timeout=15)
        if r.status_code < 300:
            try:
                return True, str((r.json().get("Call") or {}).get("Sid", ""))
            except ValueError:
                return True, ""
        return False, DialFailure(_exotel_error(r), retry=_transient(r.status_code))
    except Exception as e:   # the provider's API did not answer (network, timeout): worth another try later
        log.warning("Outbound call via %s failed: %s", p, e)
        return False, DialFailure(f"{p} error", retry=True)


# ------------------------------------------------------------------ XML for each turn
def _speak_twiml(text: str, lang: str, slow: bool, audio_url: str | None) -> str:
    if audio_url:
        return f"<Play>{escape(audio_url)}</Play>"
    body = escape(text)
    if slow:
        body = f'<prosody rate="80%">{body}</prosody>'
    return f'<Say language="{SPEECH_LOCALES.get(lang, "en-IN")}" voice="{escape(TWILIO_VOICES.get(lang, "Polly.Aditi"))}">{body}</Say>'


def response_xml(kind: str, say_text: str, lang: str, call_id: str, ended: bool,
                 slow: bool = False, audio_url: str | None = None, wait: int = 0,
                 parts: list[dict] | None = None, hints: str | None = None) -> str:
    """TwiML (twilio) or Plivo XML: speak the line, then listen for speech (unless the call ended).

    `parts`: [{"lang", "text"}] for a line in several languages ("which language?"), each spoken in its own voice.
    `hints`: words the speech recogniser should expect, such as language names."""
    p = kind
    wait = wait or GATHER_TIMEOUT
    locale = SPEECH_LOCALES.get(lang, "en-IN")
    parts = None if audio_url else [x for x in (parts or []) if x.get("text")]
    if p == "twilio":
        speak = ("".join(_speak_twiml(x["text"], x["lang"], slow, None) for x in parts) if parts
                 else _speak_twiml(say_text, lang, slow, audio_url))
        if ended:
            return f'<?xml version="1.0" encoding="UTF-8"?><Response>{speak}<Hangup/></Response>'
        action = escape(webhook_url("turn", call_id, p))
        hint = f' hints="{escape(hints)}"' if hints else ""
        return ('<?xml version="1.0" encoding="UTF-8"?><Response>'
                f'<Gather input="speech" language="{locale}"{hint} speechTimeout="auto" timeout="{wait}" '
                f'action="{action}" method="POST" actionOnEmptyResult="true">{speak}</Gather>'
                f'<Redirect method="POST">{action}</Redirect></Response>')
    # plivo
    if audio_url:
        speak = f"<Play>{escape(audio_url)}</Play>"
    elif parts:
        speak = "".join(f'<Speak language="{SPEECH_LOCALES.get(x["lang"], "en-IN")}">{escape(x["text"])}</Speak>'
                        for x in parts)
    else:
        speak = f'<Speak language="{locale}">{escape(say_text)}</Speak>'
    if ended:
        return f'<?xml version="1.0" encoding="UTF-8"?><Response>{speak}<Hangup/></Response>'
    action = escape(webhook_url("turn", call_id, p))
    return ('<?xml version="1.0" encoding="UTF-8"?><Response>'
            f'<GetInput action="{action}" method="POST" inputType="speech" language="{locale}" '
            f'executionTimeout="{wait + 15}" speechEndTimeout="auto" redirect="true">{speak}</GetInput>'
            f'<Redirect method="POST">{action}</Redirect></Response>')


def parse_speech(kind: str, form: dict) -> tuple[str, float | None]:
    """(transcript, confidence) from a provider's turn webhook."""
    if kind == "twilio":
        text, conf = form.get("SpeechResult", ""), form.get("Confidence")
    else:
        text, conf = form.get("Speech", ""), form.get("SpeechConfidenceScore")
    try:
        confidence = float(conf) if conf not in (None, "") else None
    except ValueError:
        confidence = None
    return (text or "").strip(), confidence


def reject_xml(kind: str) -> str:
    """Reply to a missed call: reject it so the customer is not charged."""
    if kind == "twilio":
        return '<?xml version="1.0" encoding="UTF-8"?><Response><Reject reason="busy"/></Response>'
    if kind == "plivo":
        return '<?xml version="1.0" encoding="UTF-8"?><Response><Hangup reason="rejected"/></Response>'
    return ""  # Exotel passthru applets only need HTTP 200
