"""The phone-audio evaluation tool: channel simulation and scoring (no recordings needed)."""

import csv
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import phone_eval as pe  # noqa: E402


def _tone(freq, rate=16000, secs=0.5):
    return [0.5 * math.sin(2 * math.pi * freq * i / rate) for i in range(int(rate * secs))]


def _rms(x):
    return math.sqrt(sum(s * s for s in x) / len(x))


def test_phone_channel_keeps_voice_band_and_cuts_outside_it():
    voice = pe.phone_channel(_tone(1000), 16000)
    low = pe.phone_channel(_tone(60), 16000)
    high = pe.phone_channel(_tone(6000), 16000)
    assert len(voice) == 8000                      # back at 16 kHz for the STT engine
    assert _rms(voice) > 0.2                       # 1 kHz passes
    assert _rms(low) < 0.5 * _rms(voice)           # mains hum attenuated
    assert _rms(high) < 0.1                        # above 4 kHz is gone after 8 kHz sampling


def test_mulaw_round_trip_is_close():
    x = [i / 100 - 0.5 for i in range(100)]
    y = pe.mulaw(x)
    assert max(abs(a - b) for a, b in zip(x, y)) < 0.02


def test_wer_cer():
    assert pe.wer("haan sahi hai", "haan sahi hai") == (0, 3)
    assert pe.wer("haan sahi hai", "han sahi") == (2, 3)
    assert pe.cer("ಹೌದು", "ಹೌದು")[0] == 0


def test_score_and_report(tmp_path):
    rows = [
        {"file": "a.wav", "lang": "hi", "kind": "dob", "reference": "barah june unnis sau athattar",
         "expected": "match", "value": "1978-06-12", "transcript": "barah june unnis sau athattar"},
        {"file": "b.wav", "lang": "hi", "kind": "yn", "reference": "haan", "expected": "yes", "value": "",
         "transcript": "han"},
    ]
    r = pe.score(rows)
    assert r["hi"]["clips"] == 2 and r["hi"]["intent_n"] == 2
    md = pe.report_md(r, "test", None)
    assert "| hi | 2 |" in md and "need 30" in md


def test_end_to_end_with_provided_transcripts(tmp_path, monkeypatch):
    clip = tmp_path / "hi" / "x.wav"
    pe.write_wav(clip, _tone(440), 16000)
    man = tmp_path / "manifest.csv"
    with man.open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([["file", "lang", "kind", "reference", "expected", "value", "speaker"],
                                 ["hi/x.wav", "hi", "pan", "chaar aath do ek", "match", "4821", "s1"]])
    tr = tmp_path / "t.csv"
    tr.write_text("file,transcript\nhi/x.wav,chaar aath do ek\n", encoding="utf-8")
    monkeypatch.setattr(pe, "EVAL", tmp_path / "eval")
    out = tmp_path / "report.md"
    monkeypatch.setattr(sys, "argv", ["x", "--manifest", str(man), "--transcripts", str(tr), "--out", str(out)])
    assert pe.main() == 0
    assert "100.0% (1)" in out.read_text(encoding="utf-8")
    assert (tmp_path / "eval" / "phone" / "hi" / "x.wav").exists()


def test_template_has_40_clips_per_language(tmp_path, monkeypatch):
    monkeypatch.setattr(pe, "EVAL", tmp_path)
    pe.write_template()
    rows = list(csv.DictReader((tmp_path / "manifest.template.csv").open(encoding="utf-8")))
    for lang in ("en", "hi", "kn", "ta", "te"):
        assert sum(r["lang"] == lang for r in rows) == 40
    # every scripted prompt must be understood by Astra when transcribed perfectly
    wrong = [(r["file"], r["reference"]) for r in rows if pe.intent(r["kind"], r["reference"], r["value"]) != r["expected"]]
    assert not wrong, wrong
