# Natural turn-taking: barge-in, side conversations and resume

*Built Dec 2026. Code: `server/dialogue.py` (engine), `server/nlu.py` (side intents), `server/prompts.py` (clauses + new lines), `web/js/bargein.js` (mic VAD), `web/js/voice.js` (clause-by-clause speech), `web/js/call.js`. Tests: `tests/test_turntaking.py`.*

## What the customer experiences

```
Astra:    "...I have just sent an SMS with a 4-digit call code. Please read the—"
Customer: "wait, will you call me tomorrow too?"        ← talks over Astra; she stops at once
Astra:    "Yes, we can call you again if you would like. You can say call me later at any time."
Customer: "okay"
Astra:    "Shall we continue?"                           ← never assumes the side talk is over
Customer: "yes"
Astra:    "To pick up where I left off: I have just sent an SMS with a 4-digit call code.
           Please read the 4 digits to me."             ← resumes at the sentence she was cut on
```

The same works in Kannada, Hindi, Tamil and Telugu, for any number of side turns, and if the customer switches language during the side conversation Astra resumes in the new language.

| Customer does this while Astra is speaking | Astra does this |
|---|---|
| Says "mm-hmm", "okay", "haan ji", "ಹೂಂ" | Carries on from the start of the sentence she was on |
| Noise (cough, door, TV): mic fired, no words | Carries on; after 3 in a row, interruptions switch off for that call |
| Asks a side question: who are you / why are you calling / is this fraud / how long / will you call tomorrow | Answers, stays in the side conversation, then asks "Shall we continue?" |
| "Wait", "one minute", "ruko", "ಒಂದು ನಿಮಿಷ" | "Take your time, say continue when ready" |
| "Yes" / "go on" / "aage badhiye" / "ಮುಂದುವರಿಸಿ" after the check-in | Resumes with a short bridge, at the cut sentence |
| "No" to "shall we continue?" | Offers a callback; "no" again returns to the check-in |
| Gives the answer early (date of birth, call code) | Takes it, even mid-question or mid-side-conversation |
| "Stop", "talk to a person", "call me later" | Same as before, at any point, side conversation or not |
| 6 side turns without resuming | Ends politely with a callback |

## Talking like a person

**Astra never ends the call on her own while the customer is talking.** The call ends only when the customer
asks (“stop”, “cut the call”, “phone rakh do”, “ಕಾಲ್ ಕಟ್ ಮಾಡಿ”, “call me later”, “give me a person”), when the
identity check or SMS code fails twice (a security rule), when the KYC is finished, or after three silences
in a row (“couldn't hear you” → “are you still there?” → goodbye). Where the old engine said “too many unclear
answers, goodbye”, Astra now offers choices: carry on, a staff call, or a call back later.

- **Mood** (`server/brain.py`): angry, worried, confused, busy, sad, from words in all five languages.
  Astra says a fitting line once (“I'm really sorry for the trouble, I'll keep this quick”), not every turn.
  Sad news (“my father passed away”) changes the plan: she offers to call another time. Moods are kept in
  the call record (`moods`) for staff.
- **Everyday questions** with reviewed answers: which details are needed, why KYC, what if I don't, is there a
  fee, where did you get my number, branch visit, is my data safe, SMS code not received, how are you,
  thank you, what time is it. “How are you?” / “thanks” get a reply and the call carries straight on.
- **Check-ins vary**: “Shall we continue?”, “Shall we go back to your KYC now?”, “Can we carry on from where we stopped?”.
- **English in Indian scripts** (“ಡೀಟೇಲ್ಸ್ ಬೇಕು”, “कॉल कट करो”) is understood (`nlu.LOANS`).
- **Optional conversation model** (`server/llm.py`, `ASTRA_LLM=claude`): anything open-ended the rules can't
  place — small talk, the weather, a story about their day, an odd question — goes to Claude, which replies
  in the call's language and decides whether the customer wants to go on, stop, a callback or a person. The
  rule engine still runs every KYC step. The model gets only the call language, the current step, Astra's
  question and a short redacted history: never the customer record, and nothing at the SMS-code step; digit
  runs are masked, and replies containing digits are thrown away. If the model is slow, down or refuses,
  Astra uses her offline answers. Its replies are not pre-reviewed lines: keep it off where every sentence
  must be approved in advance.

## Compliance rules (do not relax without legal review)

1. **Consent needs the whole notice.** "Yes" said over the privacy notice is a backchannel, not consent. Anything else said there gets "let me finish the notice first" and the notice continues from the cut sentence.
2. **A yes inside a side conversation never answers a KYC question.** The customer hears the paused question again before any yes counts. "Yes, but who are you?" is a question, not consent.
3. **Only whole sentences are replayed.** Astra never resumes mid-word. The record shows exactly where she was cut ("talked over Astra at sentence 3 of 7").
4. **Every side turn is in the audit chain**, tagged `digression` / `backchannel` / `noise` in the record (`kind` column, not part of the hash). The record page marks them, and `turn_taking` gives counts.

## How it works

**Clauses.** `prompts.line()` splits every line into sentences, aligned across native script, romanised and English (if the counts differ, the whole line is one clause). The API returns `say.clauses`; the browser speaks them one at a time and knows which one is playing.

**Barge-in (browser).** `bargein.js` keeps the mic open while Astra speaks (`echoCancellation`, `noiseSuppression`, `autoGainControl` on), measures energy every 20 ms and fires when it sees ~240 ms of speech in a 300 ms window above three thresholds: an absolute minimum, 3.2× the learned noise floor, and (in *Speakers* mode) 2.2× the level of Astra's own voice leaking into the mic. The first 600 ms of each utterance are ignored (150 ms with a headset). Stopping is local: no server round trip. Listening starts in the same moment (not after Astra's audio winds down), and the detector keeps the last 1.5 s of microphone audio while Astra speaks: with server speech-to-text (Sarvam) that pre-roll goes in front of the recording, so the words that caused the barge-in ("ಹೌದು", "stop", "who are you?") reach the transcript instead of being lost. The client then sends the answer with `interrupted_at` = the clause index. After a barge-in the customer gets 4 s to speak before it counts as noise; a pause ends an answer after 0.9 s on yes/no questions and 1.3 s otherwise (people often pause after the first word in Kannada, Hindi and Tamil).

Staff pick the mode before the call: **Speakers (echo-safe)**, **Headset (more sensitive)**, or **Off**. The customer interrupts simply by speaking during the call. (On a machine with no mic, typing an answer while Astra talks has the same effect.)

**Digression stack (server).** On a side remark, the paused utterance and cut point are pushed onto `state["digression"]["stack"]`. While it is active, turns go to the side-turn handler, not the KYC steps. Resuming pops the frame and replays from the cut clause (or regenerates the remaining lines in the new language). Preface lines such as "Sorry, I didn't understand" or the resume bridge itself are not replayed.

**Phone calls (Twilio/Exotel).** Twilio calls with a Sarvam key, and all Exotel calls, run on the live audio engine (`server/exotel_stream.py`): server-side VAD stops Astra after 0.4 s of caller speech and keeps 300 ms of pre-roll plus the barge-in speech for speech-to-text, so phone calls already behave like the browser fix above. Without a Sarvam key (or with `TWILIO_LIVE_AUDIO=off`), Twilio falls back to `<Gather>`, where barge-in position isn't reported and a resume replays the question line.

## Tuning

| Setting | Where | Default | Raise it if… |
|---|---|---|---|
| `TRIGGER_MS` | `bargein.js` | 240 ms | coughs/clicks stop Astra |
| `ECHO_FACTOR` | `bargein.js` | 2.2 | Astra stops herself on laptop speakers |
| `GRACE_MS.speaker` | `bargein.js` | 600 ms | Astra stops right as she starts talking |
| `FALSE_BARGE_LIMIT` | `dialogue.py` | 3 | noisy places switch barge-in off too soon |
| `MAX_SIDE_TURNS` | `dialogue.py` | 6 | Astra offers choices too often in long side conversations (she never hangs up) |
| `MAX_SILENCES` | `dialogue.py` | 3 | dead-line detection ends calls too soon |

## Compared with the design notes (BARGE_IN_ARCHITECTURE.md, ASTRA_REALTIME_TURNTAKING_IMPLEMENTATION.md)

Built: §7 steps 1–3 (VAD barge-in + instant stop, resume the cut question, backchannel filtering), the §8 digression stack with explicit check-in and clause-level resume, the "yes, continue" intent list in 5 languages, the `digression` turn tag, WebRTC AEC/NS/AGC constraints, per-clause TTS with prefetch (Sarvam), and noise-robust triggering (sustained-speech window, adaptive floor, echo guard).

Not built yet, in order of value:

1. **Learned VAD** (Silero in the browser via `@ricky0123/vad-web`, or server-side on phone audio). The energy VAD is tuned, but a learned model is far better at telling speech from TV or traffic. It needs an ONNX asset and a decision about bundling or a CDN.
2. **Streaming STT.** With the browser's own recogniser (demo mode, no Sarvam key) audio can't be handed over, so the first ~300 ms ("wait—") of a barge-in can still be lost; Sarvam mode sends the pre-roll. The server copes (side intents don't depend on the first word), but streaming partials would also allow a "duck, then decide" pattern for backchannels.
3. **Twilio Media Streams / Plivo Audio Streams** for exact-sentence resume on real calls (needs a WebSocket audio bridge, VAD on 8 kHz μ-law, and RNNoise).
4. **Exotel Voicebot bridge**, still blocked as before.
5. **Measurement:** record noisy and overlapping-speech clips for `eval/`, and add barge-in latency (VAD fire → TTS stop) to `npm run benchmark`.

**Native review:** the new lines (`resume_bridge`, `continue_check`, `finish_notice_first`, `side_*`, `resume_declined`) are on the Language review page with everything else. They need the same native-speaker sign-off.
