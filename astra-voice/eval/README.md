# Phone-audio accuracy evaluation

**Goal:** before real customers, measure how well Astra understands each language
over a phone line. Record **30 to 50 clips per language** (the template has 40),
then report word error rate (WER), character error rate (CER) and **intent
accuracy**: how often Astra reached the right decision.

Nothing here is measured yet. The numbers only mean something once real people
have recorded real clips.

## 1. Record

1. Copy `manifest.template.csv` to `manifest.csv`.
2. Recruit **at least 3 speakers per language** (mix of gender and age, include
   at least one 50+ speaker and one from a rural area). Put their anonymous id
   (`kn-s1`, `kn-s2`, …) in the `speaker` column. Get written consent and do not
   record names, real dates of birth or real PAN numbers: the scripts use the
   test record (12 June 1978, PAN last 4 = 4821).
3. Each speaker reads the `reference` text in their own natural way (code-mixing
   is fine: then correct the `reference` column to what they actually said).
4. Record on a **real phone call** where possible (call a phone that records, or
   use the Twilio/Plivo setup and download the recordings). Otherwise record on a
   phone's voice recorder in a normal room; the tool simulates the phone line.
5. Save as 16-bit mono WAV at the path in the `file` column (e.g. `hi/dob_0_1.wav`).
   Convert with `ffmpeg -i in.m4a -ac 1 -ar 16000 -sample_fmt s16 out.wav`.

## 2. Run

```bash
# from astra-voice/
python tools/phone_eval.py                        # uses Sarvam STT (SARVAM_API_KEY)
python tools/phone_eval.py --snr 15               # same, with street noise added
python tools/phone_eval.py --transcripts t.csv    # score another engine's transcripts (file,transcript)
python tools/phone_eval.py --simulate-only        # write phone-quality WAVs to eval/phone/ to listen to
```

The phone channel simulated: anti-alias low-pass at 3.4 kHz, 8 kHz sampling,
300 Hz high-pass, G.711 μ-law. Real-call recordings are better than simulation;
use both.

## 3. Report

`eval/report.md` gets a table per language plus every clip where Astra got the
intent wrong. Publish it with the date, STT engine and model version.

Suggested go-live bar per language (decide with your compliance team):

| Metric | Bar |
|---|---|
| Clips | ≥ 30 from ≥ 3 speakers |
| Intent accuracy, yes/no | ≥ 97% |
| Intent accuracy, date of birth / digits | ≥ 90% (failures must end in "unclear", never a wrong "match") |
| Wrong "match" on a mismatch clip | 0 |

Track the live equivalent on the **Metrics** page ("Unclear answers" per language).
