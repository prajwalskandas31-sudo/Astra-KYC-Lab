# Astra Voice: business case

**Who it is for:** small brokers, NBFCs and microfinance institutions (MFIs) that phone customers to confirm KYC details,
take recorded consent and chase corrections.

**The problem:** a staff member spends 5 to 10 minutes per customer on calls that are mostly the same script. Many customers
can't finish app or video KYC: they have keypad phones, no data, or aren't comfortable in English. Calls happen in office
hours, so customers who work miss them.

**What Astra does:** it calls the customer in Kannada, Hindi, Tamil, Telugu or English. It reads the privacy notice and takes
consent, checks identity (date of birth or PAN last 4, plus an SMS code read-back), reads back the KYC details, and captures
corrections for staff to approve. Every call leaves a tamper-evident, anchored record. Customers can give a missed call to be
called back. Staff handle only the exceptions.

> Astra supports verification. It does **not** replace SEBI in-person verification (IPV) or official KYC.

---

## 1. Cost per call

### Formula (what the Metrics page computes from real call durations)

```
cost per Astra call = minutes × (telephony ₹/min + speech-to-text ₹/min + text-to-speech ₹/min)
                    + SMS count × ₹/SMS
saving per call     = cost per human call − cost per Astra call
```

Set the rates in `.env` (`COST_TELEPHONY_PER_MIN`, `COST_STT_PER_MIN`, `COST_TTS_PER_MIN`, `COST_PER_SMS`,
`COST_PER_HUMAN_CALL`). **Metrics** then shows the real average from your own calls.

### Worked example: illustrative inputs only

These are **placeholders to show the arithmetic, not quotes.** Get written quotes from Exotel / Plivo / Twilio, Sarvam (or
another STT/TTS vendor) and a DLT-registered SMS provider, and replace them before using any number below.

| Input | Placeholder value | Where the real number comes from |
|---|---|---|
| Average call length | 3.0 min | Metrics page, after a pilot (the scripted flow is 8 to 12 turns) |
| Telephony (outbound, India mobile) | ₹ X per min | Telephony provider quote |
| Speech-to-text | ₹ Y per min of customer audio | STT vendor quote |
| Text-to-speech | ₹ Z per min of agent audio | TTS vendor quote, or ₹0 for provider `<Say>` voices |
| SMS call code | ₹ S per SMS (1 per verified call) | DLT SMS provider quote |
| Human call (fully loaded) | staff cost per hour ÷ calls per hour, incl. retries and no-answers | Your payroll and call logs |

```
Example: 3.0 min × (X + Y + Z) + 1 × S
         e.g. with X+Y+Z = ₹1.00/min and S = ₹0.20  ->  ₹3.20 per completed call
```

**Human baseline to measure in the pilot:** minutes per completed confirmation, including dialling, no-answers, callbacks
and note-taking. That, not talk time, is what Astra replaces.

### What else changes the economics

* **No-answer and callback rate.** Astra retries automatically inside the calling window and supports missed-call callbacks,
  so customers who work in the day can reach it in the evening.
* **Handoff rate** (Metrics → "Handed to staff"). Every handoff still costs a human call. Target under 20% after tuning.
* **Exceptions review.** Corrections and flagged calls (helper on the line, SMS not delivered) need a reviewer: about a
  minute each.
* **Fixed costs:** hosting (one small VM or container), DLT registration, a phone number, and the setup work below.

---

## 2. CRM integration

| Need | How |
|---|---|
| Push call outcomes into the CRM / LOS | `CRM_WEBHOOK_URL`: when a call ends, Astra POSTs JSON: `event`, `call_id`, `customer_id`, `status`, `ended_reason`, `consent_at`, `verification`, `sms_code`, `assisted`, `corrections[]` (field + review status), `callback_requested`, `language`, `channel`, `record_url`. The transcript is **not** sent (data minimisation); the CRM links to the record. |
| Trust the webhook | `X-Astra-Signature: sha256=<HMAC-SHA256(body, CRM_WEBHOOK_SECRET)>`. Verify it in the CRM before accepting. 3 retries. |
| Load customers to call | CSV upload (Admin), columns `name, phone, language, date_of_birth, pan_last4, address, purpose`. Aadhaar and full-PAN columns are refused. A pull-based API is the next step. |
| Apply corrections | Staff approve in **Review queue**. Approval updates Astra's record and is logged; mirror it to the CRM from the webhook or the record JSON. |
| Audit | Record JSON/TXT download per call, staff activity log, and the external anchor log (`ANCHOR_LOG_PATH` / `ANCHOR_WEBHOOK_URL`). |

Example webhook body:

```json
{"event":"astra.call.ended","call_id":"9f2c1a7b3d10","customer_id":"a81b44e2c9f0","status":"Completed",
 "ended_reason":"All steps completed","consent_at":"2026-11-30T10:02:11+00:00",
 "verification":"Passed (date of birth) + SMS code","sms_code":"matched","assisted":false,
 "corrections":[{"field":"address","status":"Flagged for staff review"}],"callback_requested":false,
 "language":"kn","channel":"twilio","record_url":"https://kyc.example.com/record.html?id=9f2c1a7b3d10"}
```

---

## 3. User research: 3 to 5 real quotes

**Status: none collected yet.** The quotes below must come from real interviews. Do not paraphrase them into something more
positive, and do not fill the table with invented text.

**Who to interview (aim for 5):** 2 operations / KYC staff at a broker or NBFC who make these calls today, 1 compliance
officer, 2 customers from the target group (keypad-phone users, regional-language speakers, ideally one aged 50+).

**Questions for staff**
1. Walk me through the last confirmation call you made. How long did it take, end to end?
2. What share of customers don't pick up the first time? What do you do then?
3. Which languages do you need? What happens when you don't speak the customer's language?
4. What would stop you from trusting an automated call's record?
5. Where should the result land (which CRM, LOS or spreadsheet)?

**Questions for compliance**
1. What must a consent record contain for you to accept it?
2. How long must call recordings be kept, and when must they be deleted?
3. Is an SMS code read-back plus date of birth enough for this purpose? What would you add?

**Questions for customers** (after hearing a demo call in their language)
1. Did you understand everything? Which part was confusing?
2. Would you answer this call? Would you trust it more after the "we never ask for your OTP or PIN" line?
3. Was the speed right? Did you know you could say "stop" or "call me later"?
4. Would you rather give a missed call and be called back?

| # | Who (role, city, language) | Date | Quote (verbatim, translated if needed) | Consent to publish |
|---|---|---|---|---|
| 1 | | | | ☐ |
| 2 | | | | ☐ |
| 3 | | | | ☐ |
| 4 | | | | ☐ |
| 5 | | | | ☐ |

---

## 4. Pilot plan (4 weeks)

1. Week 1: configure the phone provider, DLT SMS template, grievance contact and retention period. Native-speaker sign-off
   for the pilot languages (docs/LANGUAGE_REVIEW.md). Record 40 eval clips per language (astra-voice/eval/README.md).
2. Week 2: 100 customers, one language, staff listening to every call.
3. Weeks 3 and 4: 500+ customers, all pilot languages. Compare cost, completion and handoff rates against the human baseline.
4. Go / no-go on: intent accuracy bar met, handoff < 20%, zero wrong identity matches, compliance sign-off.
