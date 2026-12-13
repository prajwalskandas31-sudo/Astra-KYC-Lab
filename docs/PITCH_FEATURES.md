# Finale pitch: where each feature lives

Use this to find each feature in the app and the code during the demo.

## 1. Self-learning issue archive (new)

- **Admin app:** Insights → **Issue archive** (`/issues.html`). It is grouped by flow step and language, most issues
  first, with the latest entries below.
- **What is logged** (`server/issues.py`, table `call_issues`, kept apart from call records and the audit log):
  - **Low confidence:** the phone recogniser's confidence score was low.
  - **Nothing understood:** the caller spoke but speech-to-text returned no words.
  - **Question asked again:** an answer was unclear twice or more at the same step.
  - **Customer said they don't understand.**
  - **Handed to a person.**
  - **Call cut mid-flow.**
  - **Model fallback:** the conversation model failed or was blocked, so an offline answer was used.
- **Each entry holds:** call, organisation, flow, language, step, what went wrong, and a short masked snippet of what
  the customer said. Aadhaar, PAN and card numbers, account numbers, OTPs and PINs are hidden; any run of 4+ digits
  keeps only its last 2. The snippet is encrypted at rest.
- **Housekeeping:** erasing a customer deletes their entries, and retention purges old entries along with old calls.
- **No automatic changes:** flows are never changed by the archive. People read it and edit the wording in
  Workflows or Forms.

## 2. Many applications, set up once (already there, plus a stage view)

- **Upload the list once:** Customers → Upload CSV. A switched-on workflow with the "CSV upload" trigger queues a
  call for every row.
- **Astra dials by itself** inside calling hours (Organisation → hours). Calls are spread over time
  (`jobs.MAX_DIALS_PER_ROUND`). "No answer" and "call me later" book a callback automatically (`jobs.py`).
- **Call queue** (`/queue.html`): order, edit, retry.
- **New: where each application stands.** The Dashboard has an **Applications** row (Queued · In progress · Callback
  booked · Completed · Handed off · Stopped). The Customers table shows the live stage under each status, and
  `GET /api/customers` returns `stage` for each row.
- **Staff only handle exceptions:** hand-offs go to *Needs you* on the Dashboard, and corrections go to the Review
  queue.

## 3. Custom workflows and forms per bank (already there, plus a validated detail step)

- **Workflows** (`/workflows.html`): a drag-and-drop builder, no code. Blocks can be added, removed, linked and
  reordered. Question wording can be set per language (language tabs on every message). Read-back exists for name
  and address ("Confirm a detail").
- **New block "Ask and check a detail"**:
  - **Check:** digits (optional exact length), *last 4 of Aadhaar only* (a full number is refused and never kept),
    a format pattern (`A` = letter, `9` = digit, `*` = either, e.g. `AAAA0999999` for IFSC), or free text.
  - **Read it back to confirm:** yes or no. The customer can say "no, it is …" and the corrected value is read back
    again.
  - **What is stored:** the transcript and the saved answer keep only the last 4 characters. A value still waiting
    for read-back is dropped if the call ends.
- **Forms** (`/forms.html`):
  - Upload a PDF, scan or photo, or type the boxes.
  - Add, remove and reorder boxes; set choices and spoken help per language.
  - Astra explains each box while the customer writes on paper; it never asks for the values.
- **Scripted steps run without the model:** Sarvam speech plus rules (`dialogue.py`, `workflows.py`). The model
  (Groq) is only used for off-script talk and open questions, and never at the date-of-birth, PAN, SMS-code or
  Astra-ID steps.

## 4. Demo script (Kannada)

1. **Workflows → Templates → "Loan application check":** use it, switch it on. Steps: greeting → consent → date of
   birth → account number (read back) → Aadhaar last 4 → loan purpose.
2. **Customers → Ramesh Kumar (Kannada) → Ring phone or Call link,** with that workflow.
3. **On the call:**
   - Say a wrong digit in the account number, then "ಇಲ್ಲ, …" with the right one. Astra reads it back again.
   - Say the full Aadhaar number. Astra refuses it and asks for only the last 4.
4. **One model-explained question:** on a standard KYC or form-help call, ask "ಈ ಕರೆ ಯಾಕೆ?" (why this call?) or
   "what is a nominee?". The model answers, then Astra goes back to the question. This needs a Groq key on Secrets
   and `ASTRA_LLM` set to `groq` or `auto`.
5. **Record** (`/record.html`): consent time, verification, the masked account number (last 4 only), the Aadhaar
   last 4, and the transcript.
6. **Dashboard:** the application moves to *Completed*. **Issue archive:** shows any re-asks from the call.

## Phone speech (Twilio)

- **Better hearing:** the voice detector adapts at the same speed for Twilio's 20 ms audio frames as for Exotel's
  100 ms ones, so soft-spoken callers are no longer cut off. The detection floor for Twilio is lower
  (`TWILIO_MIN_LEVEL`, default 300).
- **Cleaner audio for Sarvam:** speech is raised to a clear level (gain capped at 8×) and sent at 16 kHz.
- **Retries:** a passing Sarvam error is retried once. If nothing is heard in the call's language, Astra tries once
  more with language detection.
- **Fallback to Twilio's own recogniser:** if Sarvam keeps failing (speech-to-text twice in a row, or text-to-speech
  once), the call carries on with Twilio's own voice and recogniser through the `<Redirect>` after the stream. The
  line is not dropped.
- **Low confidence:** Twilio's recogniser often scores short Indian-language answers low even when it heard them
  right. An answer that checks out is now used. Consent still needs a confident "yes".
- **No Sarvam at all:** set `TWILIO_LIVE_AUDIO=off` and every call uses Twilio's own voice and recogniser.
- **Gemini as backup ears:** Secrets → Voice → *Backup speech recognition* (`STT_BACKUP=auto`, the default when a
  Gemini key is saved). When Sarvam returns no words for real speech, Gemini listens to the same audio. This works on
  phone calls, call links and browser calls. It never runs at the PAN, SMS-code, Astra-ID or account-number steps,
  and uses the same rate budget as the conversation model.
- **No form uploaded:** "Option 1 / ಆಯ್ಕೆ ೧" no longer repeats the same menu, which sounded as if Astra had not
  heard. Astra says once that no form is ready and goes straight on to the KYC call. A caller who isn't a known
  customer gets a staff callback instead. "ಮೊದಲನೆಯದು / ಎರಡನೆಯದು" (first / second) also pick an option.

## Gemini without rate-limit (429) errors

- **One budget per API key,** shared by every organisation and call. Before, each organisation had its own counter,
  so together they went over Google's per-minute limit. Raise `ASTRA_GEMINI_RPM` / `ASTRA_GEMINI_RPD` on a paid key.
- **Broken model name:** an unknown or retired model (404) rests for an hour and the next model answers in the same
  turn. A model that refuses the thinking setting (400) is asked again without it.

## Conversation model (Groq)

- `ASTRA_LLM` now defaults to `auto`, which uses the first saved key: Groq, then Gemini, OpenAI, Claude.
- Leaving `ASTRA_LLM=off` from the old `.env.example` while a Groq key is saved now shows a warning on Secrets
  explaining why the model is never called.
- **Checking it works:** Secrets → **Test the model**.
