"""Shared helper for the language modules."""


import unicodedata

NUKTAS = "\u093c\u09bc\u0a3c\u0abc\u0b3c"   # Devanagari, Bengali, Gurmukhi, Gujarati, Odia
# Letters with a built-in nukta (ਫ਼, য়, ଡ଼, क़) -> base letter; nukta signs and zero-width joiners -> nothing.
_PRECOMPOSED = [chr(c) for c in range(0x0900, 0x0B80)
                if unicodedata.decomposition(chr(c)).split()[1:] and
                chr(int(unicodedata.decomposition(chr(c)).split()[-1], 16)) in NUKTAS]
_DROP = {ord(c): None for c in NUKTAS + "\u200c\u200d"}
_DROP.update({ord(c): chr(int(unicodedata.decomposition(c).split()[0], 16)) for c in _PRECOMPOSED})


def strip_marks(word: str) -> str:
    """The word without nukta signs and zero-width joiners (STT writes them either way)."""
    return word.translate(_DROP)


def number_table(table: str) -> dict[str, int]:
    """Parse rows of 'value native [more spellings, space- or |-separated]' into {word: value}.

    Spellings that differ only by a nukta (ਲ਼ / ਲ) or a zero-width joiner are added too,
    because speech recognisers write them either way.
    """
    out: dict[str, int] = {}
    for row in table.strip().splitlines():
        parts = row.split()
        if len(parts) < 2:
            continue
        value = int(parts[0])
        words = [parts[1]] + [w for p in parts[2:] for w in p.split("|")]
        for w in words:
            w = w.strip()
            if not w:
                continue
            out[w] = value
            plain = strip_marks(w)
            out.setdefault(plain, value)
    return out
