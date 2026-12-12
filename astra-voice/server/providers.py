"""Voice provider selection.

demo   (default) browser Web Speech API for STT + TTS; no key, nothing to download.
sarvam           Sarvam AI STT (saarika) + TTS (bulbul) via server-side proxy; needs SARVAM_API_KEY.
local            reserved for self-hosted AI4Bharat / Whisper models (not bundled in this image).

Any provider that cannot run falls back to demo with a visible warning; startup never fails.
"""

import base64
import os

import httpx

from . import settings
from .prompts import SARVAM_CODES, SPEECH_LOCALES

_FROM_SARVAM = {v[:2]: k for k, v in SARVAM_CODES.items()}   # "od" -> "or"

SARVAM_BASE = os.getenv("SARVAM_BASE_URL", "https://api.sarvam.ai")
SARVAM_TTS_MODEL = os.getenv("SARVAM_TTS_MODEL", "bulbul:v2")
SARVAM_TTS_SPEAKER = os.getenv("SARVAM_TTS_SPEAKER", "anushka")
SARVAM_STT_MODEL = os.getenv("SARVAM_STT_MODEL", "saarika:v2.5")


class ProviderError(Exception):
    pass


def _key() -> str:
    return settings.get("SARVAM_API_KEY", "").strip()


def status() -> dict:
    requested = settings.get("VOICE_PROVIDER", "demo").strip().lower() or "demo"
    warnings: list[str] = []
    active = "demo"
    if requested == "sarvam":
        if _key():
            active = "sarvam"
        else:
            warnings.append("Key not set: VOICE_PROVIDER=sarvam but SARVAM_API_KEY is empty. Using browser voice (demo mode) instead.")
    elif requested == "local":
        warnings.append("The local model provider is not bundled in this image. Using browser voice (demo mode).")
    elif requested != "demo":
        warnings.append(f"Unknown VOICE_PROVIDER '{requested}'. Using browser voice (demo mode).")
    return {"requested": requested, "active": active, "sarvam_key_set": bool(_key()), "warnings": warnings}


def _headers() -> dict:
    key = _key()
    if not key:
        raise ProviderError("SARVAM_API_KEY is not set")
    return {"api-subscription-key": key}


async def sarvam_tts(text: str, lang: str, pace: float = 1.0, sample_rate: int | None = None) -> dict:
    payload = {
        "text": text[:1500],
        "target_language_code": SARVAM_CODES.get(lang, "en-IN"),
        "speaker": SARVAM_TTS_SPEAKER,
        "model": SARVAM_TTS_MODEL,
        "pace": pace,   # slower speech on request (accessibility)
    }
    if sample_rate:   # phone calls: audio at the line's rate (8000 / 16000), so nothing needs resampling
        payload["speech_sample_rate"] = sample_rate
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.post(f"{SARVAM_BASE}/text-to-speech", json=payload, headers=_headers())
        if r.status_code == 400 and sample_rate:   # a model that refuses the rate: take its default, we resample
            payload.pop("speech_sample_rate")
            r = await client.post(f"{SARVAM_BASE}/text-to-speech", json=payload, headers=_headers())
    if r.status_code != 200:
        raise ProviderError(f"Sarvam TTS failed ({r.status_code}): {r.text[:200]}")
    audios = r.json().get("audios") or []
    if not audios:
        raise ProviderError("Sarvam TTS returned no audio")
    return {"audio_base64": audios[0], "mime": "audio/wav"}


async def sarvam_stt(audio: bytes, filename: str, content_type: str, lang: str | None) -> dict:
    # "unknown" lets Sarvam detect the language (used while a phone caller is choosing one)
    data = {"model": SARVAM_STT_MODEL, "language_code": SARVAM_CODES.get(lang or "", "unknown")}
    files = {"file": (filename or "speech.webm", audio, content_type or "audio/webm")}
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(f"{SARVAM_BASE}/speech-to-text", data=data, files=files, headers=_headers())
    if r.status_code != 200:
        raise ProviderError(f"Sarvam STT failed ({r.status_code}): {r.text[:200]}")
    body = r.json()
    code = (body.get("language_code") or "")[:2]
    return {"transcript": body.get("transcript", ""), "lang": _FROM_SARVAM.get(code)}


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()
