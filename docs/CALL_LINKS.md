# Call links: Astra talks with the customer when no phone line can

*Code: `server/main.py` (section "call links"), `web/talk.html`, `web/js/talk.js`. Tests: `astra-voice/tests/test_call_link.py`.*

## Why

Sometimes a phone call can't reach the customer:

* **Twilio trial accounts can't run Astra.** A trial call may only use Twilio's sample scripts, and `<Stream>` (live audio) is a blocked verb ([Twilio: try out Voice](https://www.twilio.com/docs/usage/trials/try-out-voice)). Upgrading the account removes this.
* **International caller IDs.** Indian carriers label, and sometimes block, calls from a foreign number, and customers don't pick up.
* **No Indian number yet.** Exotel needs business KYC before it gives you a number.

A call link reaches the customer anyway. Astra talks with them live in their phone's browser: the same conversation, the same interrupting and the same languages, with no telephone network in between.

## How staff use it

1. On **Customers**, press **🔗 Call link** on the customer's row. To get form help instead of KYC, pick that flow first.
2. The message is copied to your clipboard. Paste it into WhatsApp or an SMS, or use the **Share on WhatsApp** / **Send by SMS** buttons.
3. The customer taps the link, picks their language from 11, taps **Start the call** and allows the microphone.
4. The call appears in the customer's records like any other call, with channel `link`.

## What the customer gets

* The KYC conversation or form help, exactly as on a phone call. Astra uses the Groq model for off-script questions if it's set up.
* Interrupting at any time: Astra stops within about 0.25 s and listens. With a Sarvam key, the words spoken while interrupting are kept (1.5 s pre-roll), so the first words aren't lost.
* The Sarvam voice when `VOICE_PROVIDER=sarvam` and a key are set; otherwise the phone's own voice.
* Typing as a fallback when there's no microphone or speech recognition.

## Safety

* **The link is signed and opaque.** It names one customer and one kind of call, but contains no name, phone number or date of birth anyone could read. It expires after `CALL_LINK_HOURS` (48) and can start at most `CALL_LINK_MAX_CALLS` (5) calls.
* **No staff login on the customer's side.** Every request carries the link's token, and every request about a call also carries that call's own key. One link can never read or drive another call.
* **The token never appears in a URL path or query.** The page keeps it after `#`, which browsers don't send to the server, and the API reads it from the request body. So it never shows up in access logs or the audit trail.
* **Limits.** Only one live call per link: starting again ends the earlier one. There are per-address and per-call limits, and the voice endpoints serve only a live link call.
* **Same rules as a phone call.** The privacy notice and consent, identity checks, the SMS call code (never shown in demo mode to a customer who can't read it), redaction and the hash-chained record all apply.
