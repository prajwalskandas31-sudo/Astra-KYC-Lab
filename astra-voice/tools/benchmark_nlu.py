"""NLU accuracy benchmark on noisy, speech-recognition-style utterances.

IMPORTANT: this measures the language-understanding layer on TEXT. It does not
measure speech recognition on 8 kHz phone audio. For that, record real clips and
run tools/phone_eval.py (see eval/README.md).
Run: python tools/benchmark_nlu.py
"""

import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from server import nlu  # noqa: E402

DOB = "1978-06-12"
# (language, kind, utterance, expected)
CASES = [
    ("en", "dob", "12 June 1978", "match"), ("en", "dob", "twelve june nineteen seventy eight", "match"),
    ("en", "dob", "12 6 1978", "match"), ("en", "dob", "uh 12 June... 1978", "match"),
    ("en", "dob", "13 June 1978", "mismatch"), ("en", "dob", "my birthday is somewhere in june", "unclear"),
    ("hi", "dob", "बारह जून 1978", "match"), ("hi", "dob", "12 जून 1978", "match"),
    ("hi", "dob", "barah june unnis sau athattar", "match"),
    ("kn", "dob", "ಜೂನ್ 12 1978", "match"), ("kn", "dob", "12 ಜೂನ್ 1978", "match"),
    ("en", "pan", "4 8 2 1", "match"), ("en", "pan", "four eight two one", "match"),
    ("en", "pan", "4821", "match"), ("en", "pan", "4 8 2 2", "mismatch"),
    ("hi", "pan", "चार आठ दो एक", "match"), ("en", "pan", "my pan is 1 2 3 4 5 6 7 8", "unclear"),
    ("en", "yn", "yes", "yes"), ("en", "yn", "yeah sure go ahead", "yes"), ("en", "yn", "no", "no"),
    ("en", "yn", "no I don't want to", "no"), ("hi", "yn", "haan", "yes"), ("hi", "yn", "हाँ", "yes"),
    ("hi", "yn", "नहीं", "no"), ("kn", "yn", "ಹೌದು", "yes"), ("kn", "yn", "houdu", "yes"),
    ("kn", "yn", "ಇಲ್ಲ", "no"), ("kn", "yn", "beda", "no"), ("en", "yn", "what is the weather", "none"),
    # Hindi spoken years (the bug the first benchmark found) and other spellings STT produces
    ("hi", "dob", "बारह जून उन्नीस सौ अठहत्तर", "match"), ("hi", "dob", "baarah june unnees sau athhattar", "match"),
    ("hi", "dob", "12 जून सन 78", "match"), ("hi", "dob", "बारह छह उन्नीस सौ अठहत्तर", "match"),
    ("hi", "dob", "तेरह जून उन्नीस सौ अठहत्तर", "mismatch"), ("hi", "pan", "chaar aath do ek", "match"),
    ("hi", "pan", "अड़तालीस इक्कीस", "match"), ("hi", "yn", "जी हाँ बिल्कुल", "yes"), ("hi", "yn", "sahi nahi hai", "no"),
    # Kannada
    ("kn", "dob", "ಹನ್ನೆರಡು ಜೂನ್ ಸಾವಿರದ ಒಂಬೈನೂರ ಎಪ್ಪತ್ತೆಂಟು", "match"), ("kn", "dob", "ಹನ್ನೆರಡು ಆರು ಎಪ್ಪತ್ತೆಂಟು", "match"),
    ("kn", "pan", "ನಾಲ್ಕು ಎಂಟು ಎರಡು ಒಂದು", "match"), ("kn", "yn", "ಸರಿಯಿಲ್ಲ", "no"),
    # Tamil
    ("ta", "dob", "பன்னிரண்டு ஜூன் ஆயிரத்து தொள்ளாயிரத்து எழுபத்தெட்டு", "match"), ("ta", "dob", "12 ஜூன் 1978", "match"),
    ("ta", "pan", "நான்கு எட்டு இரண்டு ஒன்று", "match"), ("ta", "yn", "ஆமாம்", "yes"), ("ta", "yn", "இல்லை", "no"),
    ("ta", "yn", "சரியில்லை", "no"), ("ta", "yn", "aama", "yes"),
    # Telugu
    ("te", "dob", "పన్నెండు జూన్ పందొమ్మిది వందల డెబ్బై ఎనిమిది", "match"), ("te", "dob", "12 జూన్ 1978", "match"),
    ("te", "pan", "నాలుగు ఎనిమిది రెండు ఒకటి", "match"), ("te", "yn", "అవును", "yes"), ("te", "yn", "కాదు", "no"),
    ("te", "yn", "avunandi", "yes"),
]


def predict(kind: str, text: str) -> str:
    if kind == "dob":
        return nlu.check_dob(text, DOB)[0]
    if kind == "pan":
        return nlu.check_pan_last4(text, "4821")[0]
    return nlu.yes_no(text) or "none"


def run(cases=CASES) -> dict:
    stats = defaultdict(lambda: [0, 0])
    fails = []
    for lang, kind, text, want in cases:
        got = predict(kind, text)
        for key in (f"{lang}/{kind}", f"{lang}/all", "ALL"):
            stats[key][1] += 1
            stats[key][0] += got == want
        if got != want:
            fails.append((lang, kind, text, want, got))
    return {"stats": dict(stats), "fails": fails}


if __name__ == "__main__":
    r = run()
    for k in sorted(r["stats"]):
        ok, n = r["stats"][k]
        print(f"{k:10s} {ok}/{n}  {100 * ok / n:5.1f}%")
    for f in r["fails"]:
        print("FAIL", f)
