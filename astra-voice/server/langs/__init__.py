"""More Indian languages: Marathi, Bengali, Gujarati, Malayalam, Punjabi and Odia.

Hindi, Kannada, Tamil, Telugu and English live in prompts.py / nlu.py / numbers_indic.py
as before. Each language added here is one self-contained module, so a native-speaker
reviewer can check a whole language in one file:

  CODE, NAME, NATIVE_NAME, SCRIPT   identity ("mr", "Marathi", "मराठी", "Devanagari")
  LOCALE                            browser / phone speech locale ("mr-IN")
  SARVAM_CODE                       Sarvam AI language code (Odia is "od-IN" there)
  REVIEW                            sign-off status shown on the Language review page
  LINES    key -> (native, roman)   every Astra line, same keys as prompts.P
  MONTHS   12 month names, native script
  NUMBERS  word -> 0..99            native script (+ safe romanised spellings)
  HUNDREDS word -> literal value    (शंभर = 100, एकोणीसशे = 1900)
  SCALE_100 / SCALE_1000            "hundred" / "thousand" multiplier words
  WORDS    kind -> set              understanding: yes, no, stop, wait, slow, moods, everyday questions...
  SCOPED   kind -> set / dict       words that mean something else in another language
                                    (Marathi "हो" = yes, but Hindi "हो" = are); used only on
                                    calls in this language
  HOW_ARE_YOU  list of word tuples  all words of one tuple present = "how are you?"

Status: drafted for this project, NOT yet checked by native speakers. Like the
Tamil/Telugu lines, they must be signed off (docs/LANGUAGE_REVIEW.md) before use
with real customers.
"""

from contextvars import ContextVar

from . import bn, gu, ml, mr, odia, pa
from ._table import strip_marks

# The language of the call being handled right now (set by dialogue.Call.handle).
# Words in SCOPED only count when this matches their language.
CALL_LANG: ContextVar[str | None] = ContextVar("astra_call_lang", default=None)

MODULES = (mr, bn, gu, ml, pa, odia)
BY_CODE = {m.CODE: m for m in MODULES}
CODES = tuple(m.CODE for m in MODULES)


def words(kind: str) -> set:
    """Union of one word list across all added languages (safe, unambiguous words only)."""
    out: set = set()
    for m in MODULES:
        out |= set(m.WORDS.get(kind, ()))
    return out


def with_variants(ws) -> set:
    """The words plus their spellings without nukta / zero-width joiners."""
    return set(ws) | {strip_marks(w) for w in ws}


def scoped_now(kind: str):
    """SCOPED words of `kind` for the call currently being handled."""
    return scoped(CALL_LANG.get(), kind)


def scoped(lang: str | None, kind: str):
    """Words of `kind` that only count on a call in `lang` (empty when lang is not an added language)."""
    m = BY_CODE.get(lang or "")
    return m.SCOPED.get(kind, {} if kind == "numbers" else set()) if m else ({} if kind == "numbers" else set())
