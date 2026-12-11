# Astra Voice: handoff and next steps

*Status as of 30 Nov 2026 · branch `main` · repo https://github.com/jkteerth/Astra-KYC-Lab*

## 1. What the product is

Astra Voice phones customers of small brokers, NBFCs and MFIs and confirms their KYC details by voice in **Kannada, Hindi, Tamil, Telugu or English**. It reads a privacy notice and takes consent, verifies identity, reads back the name and address, and captures corrections. Staff approve the corrections, and every call leaves a tamper-evident record. It supports KYC; it does **not** replace SEBI IPV or official KYC.

**Call flow:** greeting + safety line + privacy notice → consent → "is anyone helping you?" → date of birth (PAN last 4 if it doesn't match) → SMS code read-back → confirm name → confirm address (correction + repeat-back) → close.
At any point the customer can say **stop**, **call me later**, **slowly**, **talk to a person**, or switch language.

**Outcomes:** Completed · Needs human · No answer · Callback requested · Refused.

## 2. How to run and check it

```bash
npm run dev     # backend + UI on http://localhost:3000 (uses the next free port if busy)
npm test        # 195 automated tests
npm run benchmark
```

- **Login:** `ADMIN_USERNAME` / `ADMIN_PASSWORD` from `.env` (reset on every start). Without them, the password is in `astra-voice/data/FIRST_ADMIN_PASSWORD.txt`.
- **Demo:** Customers → **Start call** (Ramesh Kumar, Kannada). Read the SMS code from the "Customer's phone" panel. Then check the record, the Review queue and Metrics.
- **Settings:** every option is documented in `.env.example`. Copy it to `.env`; don't rename it.

### Acceptance checklist (a product owner can tick these)
- [ ] `npm run dev` starts and opens the app; login works
- [ ] A Kannada call completes; the record shows **✅ Intact and anchored**
- [ ] Hindi date "बारह जून उन्नीस सौ अठहत्तर" is accepted as 12 June 1978
- [ ] A wrong SMS code twice gives **Needs human**
- [ ] "Stop", "call me later" and "slowly" each work mid-call
- [ ] A Tamil and a Telugu call complete
- [ ] An address correction appears in the **Review queue**; approving it updates the customer
- [ ] An agent account cannot open Admin or approve reviews (roles work)
- [ ] Metrics shows per-language results; Admin shows callbacks, the activity log and language-review status
- [ ] Interrupt Astra mid-sentence with "will you call me tomorrow?" → "okay" → "yes": she resumes at the same sentence
- [ ] The GitHub Actions CI is green (tests + Docker build + API call)

## 3. What was built (Nov 2026)

| # | Requirement | Done | Where |
|---|---|---|---|
| 1 | Real phone calls + missed-call callback | Twilio and Plivo speech calls; Exotel for outbound calls, SMS and missed calls; callbacks between 9 am and 8 pm IST | `server/telephony.py`, `server/jobs.py` |
| 2 | Phone-audio accuracy | Phone-line simulator + WER/CER/intent scoring; 40-clip script per language | `tools/phone_eval.py`, `eval/` |
| 3 | Hindi year bug | Fixed; all Hindi numbers 1–99, plus Kannada/Tamil/Telugu compounds | `server/numbers_indic.py` |
| 4 | Stronger confirmation | SMS code read-back (hashed, 5 min, single use, never stored) + helper question | `server/dialogue.py`, `server/sms.py` |
| 5 | DPDP | Spoken notice, daily retention purge, erasure, Aadhaar/PAN masking | `server/prompts.py`, `server/jobs.py`, `server/nlu.py` |
| 6 | Staff login + encryption | Accounts, 4 roles, lockout, AES-GCM at rest, activity log | `server/security.py`, `server/db.py` |
| 7 | Staff screens | Review, Metrics, Admin, Login; audit status on the record page | `web/*.html` |
| 8 | Audit anchor | Signed anchor log outside the DB + optional witness webhook | `server/anchors.py` |
| 9 | Accessibility | Slower speech, call me later, "you can stop anytime" | `server/dialogue.py` |
| 10 | Business case | Cost formula (live on Metrics), CRM webhook, interview guide | `docs/BUSINESS_CASE.md` |
| 11 | Tamil, Telugu + native check | Both added; sign-off sheet ready | `server/prompts.py`, `docs/LANGUAGE_REVIEW.md` |

**Dec 2026: natural turn-taking.** The customer can talk over Astra; she stops at once, handles side questions ("will you call me tomorrow?", "who are you?", "wait") for as many turns as needed, asks "Shall we continue?" and resumes at the sentence she was cut on. See `docs/TURN_TAKING.md`.

**Bug fixed along the way:** audit verification failed on every call, because the first line was hashed before the call had an ID.

### Form-filling help (Dec 2026)

Every incoming call starts with a greeting and "How can I help you?", then a menu: **option 1** form filling, **option 2** KYC (the normal KYC flow, with its full notice, consent and identity checks). On the call screen, option 2 opens a pop-up and the KYC part starts when **Start KYC call** is pressed; on a real phone call it continues straight away. Going on after "This call is recorded" counts as consent for form help; have this wording checked in the legal review.

Form filling is a second flow on the same engine, next to KYC. An admin uploads a blank PDF with numbered boxes (**Forms** page). The customer holds the paper form, calls, and says a box number, a box name or "next". Astra explains in their language what to write. She never collects the answers: account, Aadhaar, phone or OTP numbers said aloud are refused and not stored.

| Part | Where |
|---|---|
| Read the PDF into numbered boxes and choices | `server/forms.py` |
| Conversation (subclass of `dialogue.Call`) | `server/form_agent.py` |
| What Astra says for each kind of box | `server/form_prompts.py` |
| Screens | `web/forms.html`, `web/call.html?flow=form` |
| Customer dials in (Twilio / Plivo) | `POST /api/telephony/{kind}/inbound?key=WEBHOOK_SECRET` |
| Tests | `tests/test_forms.py` |

- **Languages:** English, Hindi, Kannada, Tamil, Telugu. Marathi, Gujarati and Punjabi callers get Hindi; Bengali, Odia and Malayalam callers get English. **None of the form lines have been checked by a native speaker.**
- **PDF rules:** real text (not a scan), boxes numbered 1, 2, 3 in order, choices marked (a), (b), (c). An unknown label is marked "basic help only" on the Forms page; add its kind to `_KINDS` and an `h_<kind>` line.
- **Not tested:** a live inbound phone call.

## 4. Not done yet: needs people, accounts or decisions

These are the next steps, in priority order.

1. **Native-speaker sign-off** for Hindi, Kannada, Tamil and Telugu (safety and consent lines first): `docs/LANGUAGE_REVIEW.md`. Tamil and Telugu are new and unreviewed. *Blocks any real customer use.*
2. **Record 30–50 phone clips per language** and run `python tools/phone_eval.py`. **No real accuracy numbers exist yet.** The 55/55 benchmark uses sentences written by the developer.
3. **Provider accounts:** Twilio or Plivo (number + `PUBLIC_BASE_URL` over HTTPS), and a DLT-registered SMS sender and template. Then make one live test call.
4. **Production security settings:**
   - `DEMO_MODE=false`
   - `ASTRA_DATA_KEY` from a secrets manager
   - `ANCHOR_LOG_PATH` on write-once storage
   - `ANCHOR_SIGNING_KEY` held by compliance
   - HTTPS in front
   - Real `GRIEVANCE_CONTACT` and `RETENTION_DAYS`
5. **Legal review** of the privacy-notice wording (DPDP).
6. **3–5 real user interviews** for the business case, and real vendor prices for the cost model. Nothing was invented.
7. **Pilot:** 100 customers in one language, then 500+ (plan in `docs/BUSINESS_CASE.md` §4).

## 5. Known limits and open technical work

- **Exotel speech dialogue** needs its Voicebot WebSocket audio bridge. It's not built, so speech calls today run through Twilio or Plivo only.
- **Not verified yet:** the Docker build (wait for CI) and a manual click-through of the new pages in a browser.
- **Twilio/Plivo voices and speech languages** for kn/ta/te are configurable (`TWILIO_VOICE_*`) but untested on live calls.
- **Storage** is SQLite: fine for a pilot. Plan Postgres and key rotation before scale.
- **Possible next features:** CRM pull API, flow builder, more flows (re-KYC, EMI reminders), more languages.

## 6. Notes for a Claude session continuing this work

- **Code map:** app in `astra-voice/` (FastAPI serves the API and the static UI in `web/`). Launcher in `scripts/dev.mjs`. The legacy prototype in `kyc-voice-lab/` is unused; its `npm run dev` forwards to Astra.
- **Pure logic:** dialogue and NLU are pure Python and easy to unit-test. Add a test in `astra-voice/tests/` for every behaviour change; tests use `tests/conftest.py`, which sets up a temporary DB and fast password hashing.
- **Prompts:** agent lines live in `server/prompts.py`. Every key needs all 5 languages with the same `{placeholders}`, and a test enforces it.
- **Staff API conventions:** every staff endpoint needs a login cookie and, for POST/PATCH/DELETE, the header `X-Astra: 1`. Telephony webhooks use per-call tokens instead.
- **Never:** store full Aadhaar or SMS codes, invent user quotes or prices, or commit `.env` or `astra-voice/data/`.
