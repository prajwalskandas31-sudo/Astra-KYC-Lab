# Astra phone calls through Exotel

Exotel does not turn speech into text for us. It streams the call's raw audio to Astra over a WebSocket
(its **Voicebot** applet, or the **Connect Voice AI** API) and plays back the audio Astra sends. Astra then:

1. listens for the caller to finish speaking (silence detection on the audio),
2. turns the speech into text with **Sarvam** (`saarika`),
3. runs the usual conversation logic (the same as the browser and Twilio calls),
4. turns the reply into speech with **Sarvam** (`bulbul`) and streams it back.

The caller can talk over Astra: after about 0.4 s of speech, Astra stops and listens. Keypad presses are passed
to the conversation as typed digits.

Code: `astra-voice/server/exotel_stream.py` (audio and turn-taking), the `/api/telephony/exotel/stream`
WebSocket and its helpers in `main.py`, and `place_call` in `telephony.py`.

## What you need

| What | Where |
|---|---|
| Exotel account SID, API key, API token | Exotel → Developer settings → API Settings |
| Exotel API host | `api.exotel.com` (Singapore accounts) or `api.in.exotel.com` (Mumbai accounts). If calls fail with HTTP 401 or 404, try the other one. |
| Calling number | Your ExoPhone in +91 form, e.g. `+919513886363` |
| Sarvam API key | dashboard.sarvam.ai (needed: without it Exotel calls are disabled) |
| Public address | `PUBLIC_BASE_URL=https://voice.astraconsultants.in` (Caddy already passes WebSockets through) |
| Webhook secret | `WEBHOOK_SECRET` in the server's `.env` (only for flows and incoming calls) |

On the **Secrets** screen: Phone call provider `exotel`, Exotel SID, API key, API token, Exotel API host, Calling
number, Sarvam API key. Restart the server after changing `.env`.

The server needs the new `websockets` package (in `requirements.txt`): rebuild the Docker image when you deploy.

## Trial account limits (Exotel free trial)

- Calls only to **whitelisted numbers** (up to 10): Exotel → Settings → whitelist numbers, each confirmed by OTP.
  Whitelist every phone you will call in the demo.
- 7 days and the trial credit (₹500 on this account). Calls show the trial ExoPhone as caller ID.
- Exotel's docs do not say whether streaming (Voicebot / Connect Voice AI) works on trial accounts. Test it with
  one call before the demo.

## Mode 1 (default): calls stream straight to Astra

Leave **Exotel flow URL** empty. Astra places the call with Exotel's Connect API using
`StreamUrl=wss://voice.astraconsultants.in/api/telephony/exotel/stream?...` and `StreamType=bidirectional`.
Nothing to set up in Exotel's flow builder.

If Exotel refuses this (for example "feature not enabled"), use mode 2.

## Mode 2: calls go through an Exotel flow with a Voicebot applet

1. Exotel → App Bazaar → create a flow (or edit the Landing Flow):
   **Call Start → Voicebot → Hangup**.
2. Voicebot applet URL:
   `wss://voice.astraconsultants.in/api/telephony/exotel/stream?key=<WEBHOOK_SECRET>&sample-rate=16000`
3. Save, then copy the flow's URL (`https://my.exotel.com/<sid>/exoml/start_voice/<app id>`) into
   **Exotel flow URL** on the Secrets screen.

Astra finds the call by Exotel's call SID. Assign the same flow to your ExoPhone and customers who ring the
number (trial number: dial it and enter the PIN) reach Astra too; it asks which language they want, then helps
with forms, as on Twilio.

## Testing

1. Whitelist your own phone in Exotel.
2. In Astra, start a test call (or a phone call to a customer whose number is whitelisted).
3. Your phone rings from the ExoPhone; Astra greets you. Answer and talk.
4. Server log lines start with `astra.exotel`; the call's transcript appears on its record page as usual.

## Tuning (`.env`)

| Setting | Default | Meaning |
|---|---|---|
| `EXOTEL_STREAM_RATE` | 16000 | audio rate asked of Exotel (8000 or 16000) |
| `EXOTEL_END_SILENCE_MS` | 900 | quiet after speech that ends the caller's turn |
| `EXOTEL_BARGE_IN_MS` | 400 | caller speech that stops Astra mid-sentence |
| `EXOTEL_MIN_LEVEL` | 500 | lowest audio level counted as speech (raise it on noisy lines) |

## Not done yet

- No call recording on Exotel calls.
- Each turn waits for the caller to stop, then runs speech-to-text, the model and text-to-speech in turn, so
  replies take about 1.5–4 s. Streaming speech recognition would cut that.
