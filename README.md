# Astra Voice: KYC confirmation calls in the customer's own language

## Run in 60 seconds

```bash
git clone https://github.com/prajwalskandas31-sudo/Astra-KYC-Lab.git
cd Astra-KYC-Lab
docker compose up
```

Open **http://localhost:3000** in **Chrome or Edge** and allow microphone access.

**Demo login: `demo` / `astra-demo`** (demo mode only; also shown on the login screen)

No API keys and no `.env` file are needed. Port 3000 busy? `PORT=3001 docker compose up` (PowerShell: `$env:PORT=3001; docker compose up`). The first start builds the image, so it takes a few minutes longer. No microphone? Type the answers on the call screen.

**What it does:** Astra Voice runs KYC confirmation calls for small brokers, NBFCs and microfinance firms in Kannada, Hindi, Tamil, Telugu or English. It reads a privacy notice, takes recorded consent, checks identity (date of birth or PAN last 4, then an SMS code read-back), reads the KYC details back, and captures spoken corrections for staff to approve, leaving a tamper-evident call record. In this demo the "phone call" runs in the browser and the SMS code appears on screen. Theme: **Livelihoods and small business**. Astra **supports KYC; it does not replace SEBI in-person verification (IPV)** or official KYC.

**Optional settings** (voice provider, real phone calls, SMS, security keys, CRM, costs) are environment variables, all listed in [`.env.example`](.env.example). A feature without its key stays off and says so; the app still runs.

**Submission assets:** [3-minute demo video](docs/submission/Astra-Voice-Demo.mp4) · [pitch deck (PDF)](docs/submission/Astra-Voice-Pitch-Deck.pdf)

[![CI](https://github.com/prajwalskandas31-sudo/Astra-KYC-Lab/actions/workflows/ci.yml/badge.svg)](https://github.com/prajwalskandas31-sudo/Astra-KYC-Lab/actions/workflows/ci.yml)

**Team Astra · Scaler × Wispr Flow "India Runs on Voice" · Theme: Livelihoods and small business**

Small brokers, NBFCs and microfinance firms spend whole days phoning customers to confirm KYC details, take consent and chase corrections. Many of those customers have already submitted documents but can't finish app or video KYC: they use keypad phones, have no data, or aren't comfortable in English.

---

## Run without Docker (developers)

```bash
npm run dev          # or: start.bat (Windows) / ./start.sh (macOS, Linux)
```

Needs Python 3.10+ and Node 18+. It creates `.venv`, installs packages, starts the server with auto-reload on http://localhost:3000 (or the next free port) and opens it. Other commands: `npm test` (132 tests), `npm run benchmark`.

**Logins:** with `ADMIN_PASSWORD` empty and demo mode on, use `demo` / `astra-demo`. Set `ADMIN_PASSWORD` to use your own admin login instead (the demo login is then switched off). With `DEMO_MODE=false`, real credentials are required and the demo login is refused. Browsers only allow the microphone on `localhost` or HTTPS.

## Try the demo (3 minutes)

1. Log in with `demo` / `astra-demo`, then click **Browser demo** for **Ramesh Kumar** (Kannada).
2. Astra greets him, gives the safety line and the privacy notice (purpose, retention, grievance contact, "you can say stop at any time") and asks for consent. Say **"ಹೌದು"** (houdu).
3. "Is anyone helping you on this call?" Say **"ಇಲ್ಲ"**, or **"ಹೌದು, ನನ್ನ ಮಗ"** to record an assisted call.
4. Date of birth: **"12 June 1978"**, in any order or language (e.g. "ಹನ್ನೆರಡು ಜೂನ್ ಸಾವಿರದ ಒಂಬೈನೂರ ಎಪ್ಪತ್ತೆಂಟು", "बारह जून उन्नीस सौ अठहत्तर"). A wrong date gets the PAN fallback (**"4 8 2 1"**).
5. Astra sends an SMS code. In demo mode it appears in the **Customer's phone** panel; read the 4 digits back.
6. It reads back the name (**"ಹೌದು"**) and the address (**"ಇಲ್ಲ, 21 MG Road, Hubli"**, then **"ಹೌದು"**).
7. Open **View call record**: transcript, consent, verification, helper, **audit validity**. Approve the correction in **Review queue**; see totals in **Metrics**.

At any point try **"ನಿಲ್ಲಿಸಿ" / "stop"**, **"ಆಮೇಲೆ ಕರೆ ಮಾಡಿ" / "call me later"** or **"ನಿಧಾನವಾಗಿ" / "slowly"**.

## What the call handles

| Situation | What Astra does |
|---|---|
| Consent "no / ಬೇಡ / नहीं / வேண்டாம் / వద్దు" | Polite close, status **Refused** |
| "Stop" in any language, at any time | Ends immediately, status **Refused** (customer stopped) |
| "Call me later / I'm busy" | Ends politely, status **Callback requested**, callback scheduled in the calling window |
| "Slowly please" | Speaks slower for the rest of the call (browser, Sarvam and phone voices) |
| Someone helping (son, daughter…) | Recorded as an assisted call; answers must come from the customer; SMS code still required; flagged for review |
| Date of birth mismatch | Repeats what it heard, asks last 4 PAN digits; PAN mismatch too → **Needs human** |
| DOB/PAN correct | SMS code to the registered mobile must be read back (proves the phone is with the customer); 2 wrong codes → **Needs human**; SMS outage → continues and flags for staff |
| Unclear answer | Rephrases, then offers yes/no or an example, then hands off |
| Silence twice | Ends as **No answer**, retry scheduled |
| "Talk to a person" | Immediate handoff, **Needs human** |
| Other language, or "speak in Tamil" | Switches language and continues |
| Customer says an Aadhaar or full PAN number | Masked before it is stored (`XXXX XXXX 1234`), flagged |
| Missed call to the business number | Matched to the customer, callback scheduled |

Statuses: `Pending`, `Completed`, `Needs human`, `No answer`, `Callback requested`, `Refused`.

## Real-world readiness

| # | Item | Status in code | Still needs people / accounts |
|---|---|---|---|
| 1 | Real phone calls (Twilio, Plivo; Exotel outbound + SMS + missed call) and missed-call callback | Done: outbound calls, speech dialogue webhooks (TwiML / Plivo XML), per-call webhook tokens, Twilio signature check, missed-call webhook → callback worker, calling window | Provider account, number, `PUBLIC_BASE_URL`; a live test call. Exotel speech needs its Voicebot WebSocket bridge (not built) |
| 2 | Accuracy on phone audio | Tooling done: `tools/phone_eval.py` (8 kHz μ-law phone channel, WER/CER, intent accuracy per language), 40-clip recording script per language | **Record 30–50 real clips per language** and run it (`astra-voice/eval/README.md`). No real accuracy numbers exist yet |
| 3 | Hindi spoken-year bug ("unnis sau athattar") | Fixed: full Hindi 1–99 + hundred/thousand words, fuzzy romanisation; Kannada/Tamil/Telugu compound numbers | — |
| 4 | Stronger confirmation | Done: SMS code read-back (hashed, 5-min, single use, never stored in the transcript) + helper question | DLT-registered SMS template |
| 5 | DPDP | Done: spoken notice (purpose, retention, grievance contact, right to stop), daily retention purge, right-to-erasure, Aadhaar/full-PAN masking and CSV refusal | Lawyer review of the notice text; set `GRIEVANCE_CONTACT`, `RETENTION_DAYS` |
| 6 | Staff login, roles, encryption at rest | Done: PBKDF2 passwords, signed HttpOnly SameSite=Strict sessions, lockout, roles (admin / reviewer / agent / auditor), CSRF header, AES-256-GCM on all personal fields, staff activity log | Set `ASTRA_DATA_KEY` from a secrets manager; HTTPS in front |
| 7 | Staff screens | Done: `review.html`, `metrics.html`, `admin.html`, audit validity on the record page | — |
| 8 | Audit anchor the DB admin can't edit | Done: signed, chained anchor log at `ANCHOR_LOG_PATH` + optional `ANCHOR_WEBHOOK_URL` witness; record page detects a rewritten chain | Point `ANCHOR_LOG_PATH` at WORM / another server; give `ANCHOR_SIGNING_KEY` to compliance |
| 9 | Accessibility | Done: slower speech, "call me later", "you can stop anytime" line + stop intent | User testing with older customers |
| 10 | Business case | `docs/BUSINESS_CASE.md`: cost formula (live on Metrics), CRM webhook spec, interview guide | **Real quotes from 3–5 users** and real vendor prices (none invented) |
| 11 | Tamil, Telugu; native check of Hindi/Kannada safety lines | Tamil and Telugu added everywhere | **Native-speaker sign-off** for all four languages: `docs/LANGUAGE_REVIEW.md` |

## Configuration

Everything is optional for the demo. See [`.env.example`](.env.example) for every setting (security keys, anchoring, SMS, telephony, CRM, costs). Before real customers: `DEMO_MODE=false`, `ASTRA_DATA_KEY`, `ADMIN_PASSWORD`, `ANCHOR_LOG_PATH` + `ANCHOR_SIGNING_KEY`, `GRIEVANCE_CONTACT`, HTTPS.

### Phone provider

* **Now: Twilio.** Real calls go through a paid (upgraded) Twilio account. A Twilio *trial* account cannot run Astra's calls: on a trial, a call may only use Twilio's own sample scripts, not this app's webhooks. Calls to India also need India switched on in Twilio's Voice Geo Permissions.
* **Planned for India: Exotel**, once our firm is registered. Exotel needs business KYC before it gives an account and an ExoPhone. The Exotel code stays in place (outbound calls, live audio stream, inbound calls, SMS) and is covered by the tests, but it is **off**: calls use it only when the **Phone call provider** on the Secrets screen is `exotel`, and SMS only when `SMS_PROVIDER` is `exotel`. Switching over is a settings change: provider `exotel`, the Exotel SID, API key and token, and the ExoPhone as the **Calling number**.

### Staff, invites and organisations

* **Sign in with Google, Microsoft or GitHub:** set the provider's client ID and secret (see `.env.example`). Each person logs in once with a password, then presses **Connect Google** (or Microsoft / GitHub) on their profile (Admin page). Admins land on their profile after signing in. `ADMIN_EMAIL` lets the first admin skip the password step with a verified Google or GitHub address.
* **Invites:** on the Admin page, pick a role (and, for the platform admin, an organisation) and create a one-time link (1, 7 or 30 days). The invitee sees the role and organisation before choosing a username and password. An invite stops working if the person who sent it is deactivated or loses the right to manage a team.
* **Organisations:** the platform admin adds organisations and picks which features each can use (Customers, Calls, Workflows, Forms, Review queue, Metrics). Invite an **Organisation admin** to run one: they manage their own customers, calls, workflows, review queue and team, and see nothing of other organisations. Switching a feature off removes it for everyone in that organisation; switching the organisation off signs its people out. A missed call or incoming call from one of an organisation's customers runs that organisation's own switched-on workflow (none if its Workflows feature is off).
* **Call language per customer:** the language picker in the Customers table overrides the PIN code / city in the address. *Auto* shows which language the address picks, and why.

## Architecture

```
Browser (staff)                    FastAPI :3000 (one process: API + UI)                 Outside
┌─────────────────────────┐  text  ┌──────────────────────────────────────────────┐
│ call.html  mic → STT     │──────▶│ main.py     auth, roles, API, webhooks         │◀── Twilio / Plivo (speech webhooks)
│ review / metrics / admin │◀──────│ dialogue.py state machine (consent…SMS code…)  │◀── missed-call webhook
└─────────────────────────┘        │ nlu.py + numbers_indic.py  kn/hi/ta/te/en      │──▶ SMS (demo/Twilio/Exotel/Plivo)
                                   │ prompts.py  5 languages, review status         │──▶ CRM webhook (signed)
                                   │ db.py       SQLite, AES-GCM encrypted fields   │──▶ anchor log / witness webhook
                                   │ audit.py + anchors.py  hash chain + anchors    │
                                   │ jobs.py     callbacks, retention, CRM          │
                                   └──────────────────────────────────────────────┘
```

```
astra-voice/
  server/  main · dialogue · nlu · numbers_indic · prompts · db · security · anchors · audit
           telephony · sms · jobs · metrics · review · providers
  web/     index (customers) · call · record · review · metrics · admin · login
  tools/   benchmark_nlu.py (text) · phone_eval.py (phone audio)
  eval/    recording protocol + 200-clip manifest template
  tests/   132 tests
scripts/dev.mjs   one-command launcher (npm run dev)
docs/             BUSINESS_CASE.md · LANGUAGE_REVIEW.md · AUDIT_AND_PROGRESS.md
```

## Repository notes

- `kyc-voice-lab/` is an earlier English-only experiment kept for reference. Its `npm run dev` now starts Astra; the old Next.js app is `npm run dev:legacy` (port 3005).
- CI runs the tests and a fresh `docker compose up` with no `.env`, logs in and completes a call through the API, including the SMS code and the anchor check.
