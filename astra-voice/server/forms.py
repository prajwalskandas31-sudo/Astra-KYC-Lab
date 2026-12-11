"""Read a numbered paper form (PDF) into a list of boxes Astra can explain.

A form must have a text layer (not a scan) and number its boxes 1, 2, 3 ...
in order, with choices marked (a), (b), (c):

    5. Gender  (a) Male  (b) Female  (c) Other

Each box becomes {"n": 5, "label": "Gender", "section": "PERSONAL DETAILS",
"kind": "gender", "options": [{"letter": "a", "label": "Male"}, ...]}.
`kind` picks the spoken explanation in form_prompts.py; an unknown label gets
"generic".
"""

import io
import math
import re

MAX_PDF_BYTES = 5 * 1024 * 1024
MAX_PAGES = 10
MAX_FIELDS = 100

# First match wins, so the specific ones come first.
_KINDS = [(re.compile(p, re.I), k) for p, k in (
    (r"\brs\.?\s*\d+\s*x\b", "notes"),
    (r"cheque\s*(no|num)", "cheque_number"),
    (r"cheque\s*date", "cheque_date"),
    (r"in words", "amount_words"),
    (r"nominee", "nominee"),
    (r"relation", "relationship"),
    (r"(date of birth|birth date|\bdob\b)", "dob"),
    (r"(father|mother|parent|guardian)", "parent_name"),
    (r"(depositor|presented by|bearer)", "depositor"),
    (r"account\s*holder", "account_holder"),
    (r"(account|a/c)\s*(no|num)", "account_number"),
    (r"(account|a/c)\s*type|type of account", "account_type"),
    (r"(first|initial|opening)\s*deposit", "first_deposit"),
    (r"(nationality|citizenship)", "nationality"),
    (r"(gender|\bsex\b)", "gender"),
    (r"marital", "marital"),
    (r"(occupation|profession)", "occupation"),
    (r"income", "income"),
    (r"e-?mail", "email"),
    (r"\bpin\b|postal code", "pin_code"),
    (r"(mobile|phone|contact no)", "mobile"),
    (r"address", "address"),
    (r"(city|town)", "city"),
    (r"\bstate\b", "state"),
    (r"services?\b", "services"),
    (r"\bid\b.*(no|num)", "id_number"),
    (r"\b(id|identity)\b.*(proof|type|card)", "id_proof"),
    (r"(i want to|transaction type)", "txn_type"),
    (r"payment|mode of", "payment_mode"),
    (r"amount", "amount"),
    (r"purpose", "purpose"),
    (r"branch", "branch"),
    (r"(signature|\bsign\b)", "signature"),
    (r"\bplace\b", "place"),
    (r"^date\b|today", "date"),
    (r"^(full |applicant'?s? |your |customer )?name\b", "full_name"),
)]
MULTI_CHOICE = {"services"}

_NUM = re.compile(r"(?:^|\s)(\d{1,3})[.)]\s+(?=\S)")
_OPT = re.compile(r"\(([a-h])\)\s*")


class FormError(ValueError):
    """The PDF cannot be used; the message is shown to the admin."""


def kind_of(label: str) -> str:
    return next((k for rx, k in _KINDS if rx.search(label)), "generic")


KINDS = list(dict.fromkeys([k for _, k in _KINDS] + ["generic"]))
MAX_LABEL, MAX_HELP = 120, 400


def clean_fields(fields, langs) -> list[dict]:
    """Boxes typed in the form designer -> the same shape parse_pdf() produces (numbered 1, 2, 3 ...).

    Each box: label, optional section, kind (blank = guessed from the label), options [{label}],
    and optional spoken help per language {lang: text} that replaces the built-in explanation."""
    if not isinstance(fields, list) or not fields:
        raise FormError("Add at least one box")
    if len(fields) > MAX_FIELDS:
        raise FormError(f"A form can have at most {MAX_FIELDS} boxes")
    out = []
    for i, f in enumerate(fields, start=1):
        if not isinstance(f, dict):
            raise FormError(f"Box {i} is not valid")
        label = re.sub(r"\s+", " ", str(f.get("label") or "")).strip()
        if not label or len(label) > MAX_LABEL:
            raise FormError(f"Box {i}: the label must be 1-{MAX_LABEL} characters")
        kind = f.get("kind") or kind_of(label)
        if kind not in KINDS:
            raise FormError(f"Box {i}: unknown kind {str(kind)[:30]!r}")
        opts = f.get("options") or []
        if not isinstance(opts, list) or len(opts) > 12:
            raise FormError(f"Box {i}: at most 12 choices")
        options = []
        for j, o in enumerate(opts):
            text = re.sub(r"\s+", " ", str((o.get("label") if isinstance(o, dict) else o) or "")).strip()[:60]
            if text:
                options.append({"letter": "abcdefghijkl"[len(options)], "label": text})
        help_ = f.get("help") or {}
        if not isinstance(help_, dict) or set(help_) - set(langs):
            raise FormError(f"Box {i}: help text in an unknown language")
        help_ = {k: str(v).strip()[:MAX_HELP] for k, v in help_.items() if str(v or "").strip()}
        box = {"n": i, "label": label, "section": str(f.get("section") or "").strip()[:80],
               "kind": kind, "options": options}
        if help_:
            box["help"] = help_
        if isinstance(f.get("box"), dict):   # where the box sits on the uploaded PDF (page, x, y, w, h in %)
            b = f["box"]
            try:
                page = int(b.get("page", 1))
                x, y, w, h = (float(b[k]) for k in ("x", "y", "w", "h"))
            except (KeyError, TypeError, ValueError, OverflowError):
                raise FormError(f"Box {i}: bad position on the page")
            if not all(math.isfinite(v) for v in (x, y, w, h)):
                raise FormError(f"Box {i}: bad position on the page")
            x, y = max(0.0, min(99.5, x)), max(0.0, min(99.5, y))
            w, h = min(100.0 - x, w), min(100.0 - y, h)
            if w < 0.5 or h < 0.5:
                raise FormError(f"Box {i}: the box is too small; draw it over the space to fill in")
            box["box"] = {"page": max(1, min(MAX_PAGES, page)), "x": round(x, 2), "y": round(y, 2), "w": round(w, 2), "h": round(h, 2)}
        out.append(box)
    return out


def extract_text(data: bytes) -> str:
    from pypdf import PdfReader

    if not data.startswith(b"%PDF"):
        raise FormError("This is not a PDF file")
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise FormError("This PDF is password-protected. Upload an unlocked copy.")
        if len(reader.pages) > MAX_PAGES:
            raise FormError(f"This PDF has more than {MAX_PAGES} pages")
        text = "\n".join(p.extract_text() or "" for p in reader.pages)
    except FormError:
        raise
    except Exception as e:
        raise FormError("This PDF could not be read") from e
    if not text.strip():
        raise FormError("This PDF has no readable text (it looks like a scan). Upload the original PDF.")
    return text


def _is_heading(line: str) -> bool:
    """'PERSONAL DETAILS', 'CASH NOTES (number of notes)', 'DECLARATION: The details above are true.'"""
    head = re.split(r"[:(]", line)[0].strip()
    return len(head) > 3 and head.isupper() and not head[0].isdigit()


def parse_text(text: str) -> dict:
    """{'code', 'title', 'fields'} from the text of a numbered form."""
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    title = lines[0] if lines else "Form"
    m = re.match(r"form\s+([A-Za-z0-9]{1,4})\b\s*[:\-–]?\s*(.*)", title, re.I)
    code, name = (m.group(1).upper(), m.group(2).strip()) if m else ("", title)

    fields: list[dict] = []
    section = ""
    for ln in lines[1:]:
        # Accept a number only if it is the next one expected, so "2. " inside other text is not a box.
        marks, want = [], len(fields) + 1
        for mt in _NUM.finditer(ln):
            if int(mt.group(1)) == want:
                marks.append(mt)
                want += 1
        if not marks and _is_heading(ln):
            section = re.split(r"[:(]", ln)[0].strip()
            continue
        before = ln[:marks[0].start()] if marks else ln
        if fields and _OPT.search(before):
            _add_options(fields[-1], before)
        for i, mt in enumerate(marks):
            chunk = ln[mt.end():marks[i + 1].start() if i + 1 < len(marks) else len(ln)]
            opt = _OPT.search(chunk)
            label = (chunk[:opt.start()] if opt else chunk).strip(" _.:")
            fields.append({"n": len(fields) + 1, "label": label[:80], "section": section,
                           "kind": kind_of(label), "options": []})
            if opt:
                _add_options(fields[-1], chunk)
    if not fields:
        raise FormError("No numbered boxes were found. Boxes must be numbered 1. 2. 3. in order.")
    if len(fields) > MAX_FIELDS:
        raise FormError(f"This form has more than {MAX_FIELDS} boxes")
    return {"code": code, "title": (name or title)[:80], "fields": fields}


def _add_options(field: dict, text: str) -> None:
    marks = list(_OPT.finditer(text))
    for i, m in enumerate(marks):
        label = text[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(text)].strip(" _.")
        if label:
            field["options"].append({"letter": m.group(1), "label": label[:40]})


def parse_pdf(data: bytes) -> dict:
    return parse_text(extract_text(data))


# ---------------------------------------------------------------- rupees in words
_ONES = ("ZERO ONE TWO THREE FOUR FIVE SIX SEVEN EIGHT NINE TEN ELEVEN TWELVE THIRTEEN FOURTEEN FIFTEEN "
         "SIXTEEN SEVENTEEN EIGHTEEN NINETEEN").split()
_TENS = "_ _ TWENTY THIRTY FORTY FIFTY SIXTY SEVENTY EIGHTY NINETY".split()


def _words(n: int) -> str:
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + (f" {_ONES[n % 10]}" if n % 10 else "")
    for size, name in ((10_000_000, "CRORE"), (100_000, "LAKH"), (1000, "THOUSAND"), (100, "HUNDRED")):
        if n >= size:
            rest = n % size
            return f"{_words(n // size)} {name}" + (f" {_words(rest)}" if rest else "")
    return ""


def rupees_in_words(n: int) -> str:
    """5250 -> 'FIVE THOUSAND TWO HUNDRED FIFTY RUPEES ONLY' (lakh / crore system)."""
    return f"{_words(n)} RUPEE{'' if n == 1 else 'S'} ONLY"
