"""Call audio kept by Astra.

When the phone provider reports a finished recording, Astra downloads the audio and keeps its own copy next to
the transcript: data/recordings/<call id>.mp3.enc, encrypted with AES-GCM under a key derived from the data key
(ASTRA_DATA_KEY), with the call id bound in so a file cannot be swapped onto another call. Staff play it from
the call record. The copy is deleted with the call: by the retention purge (RETENTION_DAYS) and on erasure.
If a download fails, the next play fetches it from the provider again and keeps it then.
"""

import logging
import os
import re
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from . import security

log = logging.getLogger("astra.recordings")
_ID = re.compile(r"^[A-Za-z0-9_-]{6,64}$")
_aead = AESGCM(security._derive(b"call-recordings"))
MAX_BYTES = 60 * 1024 * 1024   # about an hour of dual-channel MP3


def _dir() -> Path:
    d = security._data_dir() / "recordings"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _path(call_id: str) -> Path:
    if not _ID.match(call_id or ""):
        raise ValueError("bad call id")
    return _dir() / f"{call_id}.mp3.enc"


def save(call_id: str, audio: bytes) -> int:
    """Store the audio encrypted; returns its size in bytes."""
    if not audio or len(audio) > MAX_BYTES:
        raise ValueError("recording is empty or too large")
    nonce = os.urandom(12)
    path = _path(call_id)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(nonce + _aead.encrypt(nonce, audio, call_id.encode()))
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return len(audio)


def load(call_id: str) -> bytes | None:
    try:
        blob = _path(call_id).read_bytes()
    except (OSError, ValueError):
        return None
    try:
        return _aead.decrypt(blob[:12], blob[12:], call_id.encode())
    except Exception:
        log.error("Recording for call %s could not be decrypted (wrong key or damaged file)", call_id)
        return None


def has(call_id: str) -> bool:
    try:
        return _path(call_id).exists()
    except ValueError:
        return False


def delete(call_id: str) -> bool:
    try:
        _path(call_id).unlink()
        return True
    except (OSError, ValueError):
        return False
