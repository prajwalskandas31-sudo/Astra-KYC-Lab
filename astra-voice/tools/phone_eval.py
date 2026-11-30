"""Accuracy on phone-quality audio, per language.

What it does
  1. Reads eval/manifest.csv (one row per recorded clip, see eval/README.md).
  2. Turns each clip into what a phone line delivers: 8 kHz, 300-3400 Hz band,
     G.711 mu-law companding, optional background noise (--snr).
  3. Transcribes it with the configured speech-to-text (Sarvam if SARVAM_API_KEY
     is set), or reads transcripts you produced elsewhere (--transcripts CSV with
     columns file,transcript, e.g. from browser STT, Twilio or Google).
  4. Reports per language: word error rate (WER), character error rate (CER)
     and how often Astra's understanding got the right answer (intent accuracy:
     yes/no, date of birth match, PAN digits).

Usage
  python tools/phone_eval.py                       # transcribe with Sarvam, write eval/report.md
  python tools/phone_eval.py --transcripts t.csv   # score transcripts from another STT
  python tools/phone_eval.py --simulate-only       # just write phone-quality WAVs to eval/phone/
  python tools/phone_eval.py --snr 15              # add street-level noise at 15 dB SNR
  python tools/phone_eval.py --template            # write eval/manifest.template.csv + recording script

Only the Python standard library is needed for simulation and scoring.
"""

import argparse
import asyncio
import csv
import math
import random
import struct
import sys
import wave
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from server import nlu  # noqa: E402

EVAL = ROOT / "eval"
PHONE_RATE = 8000
STT_RATE = 16000


# ------------------------------------------------------------------ audio I/O and phone channel
def read_wav(path: Path) -> tuple[list[float], int]:
    with wave.open(str(path), "rb") as w:
        ch, width, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if width != 2:
        raise ValueError(f"{path.name}: need 16-bit PCM WAV (got {8 * width}-bit). Convert with: ffmpeg -i in -ac 1 -ar 16000 -sample_fmt s16 out.wav")
    samples = struct.unpack(f"<{len(raw) // 2}h", raw)
    if ch > 1:
        samples = [sum(samples[i:i + ch]) / ch for i in range(0, len(samples), ch)]
    return [s / 32768.0 for s in samples], rate


def write_wav(path: Path, samples: list[float], rate: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(struct.pack(f"<{len(samples)}h", *(int(max(-1.0, min(1.0, s)) * 32767) for s in samples)))


def resample(x: list[float], src: int, dst: int) -> list[float]:
    """Linear-interpolation resampler (good enough for telephone-band evaluation)."""
    if src == dst or not x:
        return list(x)
    n = int(len(x) * dst / src)
    out = []
    for i in range(n):
        pos = i * src / dst
        j = int(pos)
        frac = pos - j
        a = x[j]
        b = x[j + 1] if j + 1 < len(x) else a
        out.append(a + (b - a) * frac)
    return out


def _one_pole(x: list[float], rate: int, cutoff: float, high: bool) -> list[float]:
    rc = 1.0 / (2 * math.pi * cutoff)
    dt = 1.0 / rate
    out, prev_y, prev_x = [], 0.0, 0.0
    if high:
        a = rc / (rc + dt)
        for s in x:
            prev_y = a * (prev_y + s - prev_x)
            prev_x = s
            out.append(prev_y)
    else:
        a = dt / (rc + dt)
        for s in x:
            prev_y = prev_y + a * (s - prev_y)
            out.append(prev_y)
    return out


def mulaw(x: list[float], mu: float = 255.0) -> list[float]:
    """G.711 mu-law encode -> 8-bit quantise -> decode."""
    out = []
    for s in x:
        s = max(-1.0, min(1.0, s))
        y = math.copysign(math.log1p(mu * abs(s)) / math.log1p(mu), s)
        q = round((y + 1) * 127.5) / 127.5 - 1          # 256 levels
        out.append(math.copysign((math.pow(1 + mu, abs(q)) - 1) / mu, q))
    return out


def add_noise(x: list[float], snr_db: float, seed: int = 7) -> list[float]:
    rng = random.Random(seed)
    p_sig = sum(s * s for s in x) / max(1, len(x))
    if p_sig == 0:
        return x
    sigma = math.sqrt(p_sig / (10 ** (snr_db / 10)))
    return [s + rng.gauss(0, sigma) for s in x]


def fir_lowpass(x: list[float], rate: int, cutoff: float, taps: int = 101) -> list[float]:
    """Windowed-sinc (Hamming) low-pass. Used as the anti-alias filter before going to 8 kHz."""
    fc = cutoff / rate
    mid = taps // 2
    h = []
    for n in range(taps):
        k = n - mid
        sinc = 2 * fc if k == 0 else math.sin(2 * math.pi * fc * k) / (math.pi * k)
        h.append(sinc * (0.54 - 0.46 * math.cos(2 * math.pi * n / (taps - 1))))
    total = sum(h)
    h = [v / total for v in h]
    out = []
    for i in range(len(x)):
        acc = 0.0
        for j, c in enumerate(h):
            idx = i + mid - j
            if 0 <= idx < len(x):
                acc += c * x[idx]
        out.append(acc)
    return out


def phone_channel(x: list[float], rate: int, snr_db: float | None = None) -> list[float]:
    """Simulate a narrowband phone call; returns 16 kHz audio for the STT engine."""
    y = fir_lowpass(x, rate, 3400)          # telephone band upper edge + anti-alias
    y = resample(y, rate, PHONE_RATE)
    y = _one_pole(y, PHONE_RATE, 300, high=True)
    if snr_db is not None:
        y = add_noise(y, snr_db)
    y = mulaw(y)
    return resample(y, PHONE_RATE, STT_RATE)


# ------------------------------------------------------------------ scoring
def _edit(a: list, b: list) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def _norm(t: str) -> str:
    return " ".join(nlu.tokens(t))


def wer(ref: str, hyp: str) -> tuple[int, int]:
    r, h = _norm(ref).split(), _norm(hyp).split()
    return _edit(r, h), max(1, len(r))


def cer(ref: str, hyp: str) -> tuple[int, int]:
    r, h = _norm(ref).replace(" ", ""), _norm(hyp).replace(" ", "")
    return _edit(list(r), list(h)), max(1, len(r))


def intent(kind: str, text: str, expected_value: str) -> str:
    """What Astra concludes from the transcript."""
    if kind == "yn":
        return nlu.yes_no(text) or "none"
    if kind == "dob":
        return nlu.check_dob(text, expected_value)[0]
    if kind == "pan":
        return nlu.check_pan_last4(text, expected_value)[0]
    if kind == "code":
        return "match" if nlu.digit_string(text) == expected_value else "mismatch"
    return "n/a"


def score(rows: list[dict]) -> dict:
    per = defaultdict(lambda: {"clips": 0, "w_err": 0, "w_n": 0, "c_err": 0, "c_n": 0, "int_ok": 0, "int_n": 0, "fails": []})
    for r in rows:
        d = per[r["lang"]]
        d["clips"] += 1
        e, n = wer(r["reference"], r["transcript"])
        d["w_err"] += e
        d["w_n"] += n
        e, n = cer(r["reference"], r["transcript"])
        d["c_err"] += e
        d["c_n"] += n
        if r.get("kind") in ("yn", "dob", "pan", "code") and r.get("expected"):
            got = intent(r["kind"], r["transcript"], r.get("value", ""))
            d["int_n"] += 1
            if got == r["expected"]:
                d["int_ok"] += 1
            else:
                d["fails"].append((r["file"], r["kind"], r["transcript"], r["expected"], got))
    out = {}
    for lang, d in sorted(per.items()):
        out[lang] = {"clips": d["clips"], "wer": round(d["w_err"] / d["w_n"], 3), "cer": round(d["c_err"] / d["c_n"], 3),
                     "intent_accuracy": round(d["int_ok"] / d["int_n"], 3) if d["int_n"] else None,
                     "intent_n": d["int_n"], "fails": d["fails"]}
    return out


def report_md(results: dict, stt: str, snr: float | None, min_clips: int = 30) -> str:
    lines = ["# Phone-audio accuracy report", "",
             f"STT: **{stt}** · channel: 8 kHz, 300-3400 Hz, G.711 mu-law" + (f", noise at {snr} dB SNR" if snr is not None else ""), "",
             "| Language | Clips | WER | CER | Intent accuracy | Enough clips? |", "|---|---|---|---|---|---|"]
    for lang, r in results.items():
        ia = "—" if r["intent_accuracy"] is None else f"{r['intent_accuracy'] * 100:.1f}% ({r['intent_n']})"
        lines.append(f"| {lang} | {r['clips']} | {r['wer'] * 100:.1f}% | {r['cer'] * 100:.1f}% | {ia} | "
                     f"{'yes' if r['clips'] >= min_clips else f'no (need {min_clips})'} |")
    lines += ["", "WER/CER compare the transcript to what the speaker actually said. Intent accuracy is what matters for the call: "
              "did Astra reach the right yes/no, date-of-birth or digit decision.", ""]
    for lang, r in results.items():
        if r["fails"]:
            lines += [f"## Intent errors: {lang}", "", "| Clip | Kind | Transcript | Expected | Got |", "|---|---|---|---|---|"]
            lines += [f"| {f} | {k} | {t} | {e} | {g} |" for f, k, t, e, g in r["fails"]]
            lines.append("")
    return "\n".join(lines)


# ------------------------------------------------------------------ recording template
PROMPTS = {
    "yn": {"en": ["yes", "no", "yes that is correct", "no that is wrong", "okay go ahead"],
           "hi": ["हाँ", "नहीं", "हाँ जी सही है", "नहीं गलत है", "ठीक है"],
           "kn": ["ಹೌದು", "ಇಲ್ಲ", "ಹೌದು ಸರಿ ಇದೆ", "ಇಲ್ಲ ತಪ್ಪು", "ಸರಿ ಮುಂದುವರಿಸಿ"],
           "ta": ["ஆமாம்", "இல்லை", "ஆமாம் சரி", "இல்லை தவறு", "சரி தொடருங்கள்"],
           "te": ["అవును", "కాదు", "అవును సరైనది", "కాదు తప్పు", "సరే కొనసాగించండి"]},
}


def write_template() -> None:
    EVAL.mkdir(exist_ok=True)
    rows = []
    dob_spoken = {
        "en": ["12 June 1978", "twelve june nineteen seventy eight", "June 12 1978", "12 6 1978"],
        "hi": ["बारह जून उन्नीस सौ अठहत्तर", "12 जून 1978", "बारह जून सन अठहत्तर", "बारह छह उन्नीस सौ अठहत्तर"],
        "kn": ["ಹನ್ನೆರಡು ಜೂನ್ ಸಾವಿರದ ಒಂಬೈನೂರ ಎಪ್ಪತ್ತೆಂಟು", "12 ಜೂನ್ 1978", "ಜೂನ್ ಹನ್ನೆರಡು 1978", "ಹನ್ನೆರಡು ಆರು ಎಪ್ಪತ್ತೆಂಟು"],
        "ta": ["பன்னிரண்டு ஜூன் ஆயிரத்து தொள்ளாயிரத்து எழுபத்தெட்டு", "12 ஜூன் 1978", "ஜூன் 12 1978", "12 6 1978"],
        "te": ["పన్నెండు జూన్ పందొమ్మిది వందల డెబ్బై ఎనిమిది", "12 జూన్ 1978", "జూన్ 12 1978", "12 6 1978"],
    }
    pan = {"en": ["four eight two one", "4 8 2 1"], "hi": ["चार आठ दो एक", "अड़तालीस इक्कीस"],
           "kn": ["ನಾಲ್ಕು ಎಂಟು ಎರಡು ಒಂದು", "4 8 2 1"], "ta": ["நான்கு எட்டு இரண்டு ஒன்று", "4 8 2 1"],
           "te": ["నాలుగు ఎనిమిది రెండు ఒకటి", "4 8 2 1"]}
    for lang in ("en", "hi", "kn", "ta", "te"):
        n = 0
        # 40 clips per language: 5 yes/no x 2 speakers x 2 takes, 4 dates x 3 takes, 2 PAN x 3 takes, 2 free speech x ...
        for take in range(4):
            for i, t in enumerate(PROMPTS["yn"][lang]):
                exp = "no" if i in (1, 3) else "yes"
                rows.append([f"{lang}/yn_{i}_{take}.wav", lang, "yn", t, exp, "", "speaker id here"])
                n += 1
        for take in range(3):
            for i, t in enumerate(dob_spoken[lang]):
                rows.append([f"{lang}/dob_{i}_{take}.wav", lang, "dob", t, "match", "1978-06-12", "speaker id here"])
                n += 1
        for take in range(4):
            for i, t in enumerate(pan[lang]):
                rows.append([f"{lang}/pan_{i}_{take}.wav", lang, "pan", t, "match", "4821", "speaker id here"])
                n += 1
        assert n == 40, n
    with (EVAL / "manifest.template.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["file", "lang", "kind", "reference", "expected", "value", "speaker"])
        w.writerows(rows)
    print(f"Wrote {EVAL / 'manifest.template.csv'} ({len(rows)} clips: 40 per language)")


# ------------------------------------------------------------------ main
async def _transcribe(path: Path, lang: str) -> str:
    from server import providers
    data = path.read_bytes()
    r = await providers.sarvam_stt(data, path.name, "audio/wav", lang)
    return r.get("transcript", "")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", default=str(EVAL / "manifest.csv"))
    ap.add_argument("--transcripts", help="CSV file,transcript from another STT engine")
    ap.add_argument("--snr", type=float, default=None, help="add noise at this SNR in dB (e.g. 15)")
    ap.add_argument("--simulate-only", action="store_true")
    ap.add_argument("--template", action="store_true")
    ap.add_argument("--out", default=str(EVAL / "report.md"))
    a = ap.parse_args()
    if a.template:
        write_template()
        return 0
    man = Path(a.manifest)
    if not man.exists():
        print(f"No manifest at {man}. Run with --template, record the clips, then save it as manifest.csv.")
        return 1
    rows = list(csv.DictReader(man.open(encoding="utf-8")))
    given = {}
    if a.transcripts:
        given = {r["file"]: r["transcript"] for r in csv.DictReader(open(a.transcripts, encoding="utf-8"))}
    stt = "provided transcripts" if given else "Sarvam (saarika)"
    if not given and not a.simulate_only:
        import os
        if not os.getenv("SARVAM_API_KEY"):
            print("Set SARVAM_API_KEY to transcribe, or pass --transcripts with another engine's output.")
            return 1
    done = []
    for r in rows:
        src = man.parent / r["file"]
        if not src.exists():
            print(f"missing clip: {src}")
            continue
        x, rate = read_wav(src)
        phone = EVAL / "phone" / r["file"]
        write_wav(phone, phone_channel(x, rate, a.snr), STT_RATE)
        if a.simulate_only:
            continue
        r["transcript"] = given.get(r["file"]) if given else asyncio.run(_transcribe(phone, r["lang"]))
        done.append(r)
    if a.simulate_only:
        print(f"Phone-quality clips written to {EVAL / 'phone'}")
        return 0
    results = score(done)
    Path(a.out).write_text(report_md(results, stt, a.snr), encoding="utf-8")
    for lang, res in results.items():
        acc = "—" if res["intent_accuracy"] is None else f"{res['intent_accuracy'] * 100:.1f}%"
        print(f"{lang}: {res['clips']} clips  WER {res['wer'] * 100:.1f}%  CER {res['cer'] * 100:.1f}%  intent {acc}")
    print(f"Report: {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
