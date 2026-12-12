"""Read the text of a scanned form (a PDF without a text layer, or a photo) with OCRia-nano-1.5.

OCRia-nano-1.5 is LlamaIndex's CPU OCR model. It runs inside their open-source LiteParse parser, on this
server, with no network call once the model is downloaded:

    pip install liteparse
    lit models pull ocria-nano          # about 60 MB, once (offline machines: --from <folder>)

Settings:
    FORMS_OCR=ocria-nano    (default) or off
    LITEPARSE_MODEL_DIR     where the model is kept (default ~/.cache/liteparse/models); set it in Docker

Licence: the OCRia-nano weights have their own licence (free under USD 2M revenue / funding; check it for
commercial use). LiteParse itself is Apache 2.0.
"""

import logging
import os
import tempfile
import threading

log = logging.getLogger("astra.ocr")

BACKEND = "ocria-nano"
# One OCR at a time: it already uses every CPU core, and two at once would only slow both down.
_LOCK = threading.Lock()

SETUP = ("Scanned forms and photos need OCR (OCRia-nano-1.5). On the server run: pip install liteparse, "
         "then: lit models pull ocria-nano. Or upload the original PDF that has text in it.")


class OCRUnavailable(RuntimeError):
    """OCR is switched off or not installed; the message tells the admin what to do."""


def enabled() -> bool:
    return (os.getenv("FORMS_OCR") or BACKEND).strip().lower() not in ("off", "0", "false", "no", "none")


def status() -> dict:
    """For the admin screens: is OCR ready, and if not, why."""
    if not enabled():
        return {"ready": False, "engine": None, "why": "FORMS_OCR=off"}
    try:
        import liteparse  # noqa: F401
    except Exception:
        return {"ready": False, "engine": None, "why": "LiteParse is not installed (pip install liteparse)"}
    return {"ready": True, "engine": "OCRia-nano-1.5 (LiteParse)", "why": ""}


def read_text(data: bytes, suffix: str) -> str:
    """The text of a scanned PDF or a picture, lines in reading order. `suffix`: '.pdf', '.png', '.jpg' ...

    LiteParse decides how to read the file from its extension, so the bytes go to a temporary file with it."""
    if not enabled():
        raise OCRUnavailable("This file is a scan or a photo, and OCR is switched off (FORMS_OCR=off). "
                             "Upload the original PDF that has text in it.")
    try:
        from liteparse import LiteParse
    except Exception as e:
        raise OCRUnavailable(SETUP) from e
    path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(data)
            path = tmp.name
        with _LOCK:
            result = LiteParse(ocr_backend=BACKEND, output_format="text").parse(path)
        return result.text or ""
    except OCRUnavailable:
        raise
    except Exception as e:   # model not downloaded, unreadable image ...
        msg = str(e).lower()
        if "model" in msg and ("pull" in msg or "not found" in msg or "missing" in msg):
            raise OCRUnavailable(SETUP) from e
        log.warning("OCR failed: %s", e)
        raise OCRUnavailable("OCR could not read this file. Try a clearer scan (flat, well lit, 300 dpi) "
                             "or the original PDF.") from e
    finally:
        if path:
            try:
                os.unlink(path)
            except OSError:
                pass
