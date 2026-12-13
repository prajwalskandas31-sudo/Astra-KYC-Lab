# Branch-issued Astra ID

The bank gives each customer a 4-digit **Astra ID** in person at the branch, on a slip or as a passbook stamp. It is
never sent by SMS or any other message, so it can't be phished or intercepted on the way.

Astra uses it as a second, offline proof that the right person is on the call. It adds to consent, the helper
(coaching) check and the birth date. It is **not an OTP**: Astra still never asks for a bank OTP, PIN or password, and
says so on every call.

## Switching it on

**Secrets → Identity checks → Branch-issued Astra ID** (per organisation):

| Setting | What happens on a KYC call |
|---|---|
| `off` (default) | Never mentioned, never asked. |
| `mismatch` | If the birth date does not match, Astra asks for the Astra ID instead of the PAN digits. |
| `always` | After the birth date (or PAN) matches, Astra also asks for the Astra ID, for extra assurance. |

Customers with no Astra ID on record are never asked. With `always`, their record says "no Astra ID on record".

**Per flow:** workflows have their own **Check Astra ID** block (ports `match` / `mismatch`). Put it in a flow to use
it there and leave it out where it isn't wanted. A customer without an ID on record goes straight down `mismatch`.

## On the call

- The opening says an Astra ID may be asked for, and that it is not a bank OTP. This is said only when the check is on
  and the customer has an ID.
- **Match:** "Thank you, your Astra ID matches.", then the call carries on (SMS call code if it is on, then name and
  address).
- **Wrong:** asked once more. Wrong twice ends the call as *Needs human* ("Failed (Astra ID mismatch)").
- **"I don't have it":** in `mismatch` mode Astra falls back to the PAN digits. In `always` mode the call goes to
  staff.
- The conversation model never runs at this step, so the digits only ever reach the rule engine.

## What is stored

- The ID itself sits in an encrypted column on the customer. The API returns only `astra_id_set: true/false`, never
  the value, not even in demo mode.
- The transcript holds `[Astra ID spoken: 4 digits, not stored]`. The call state, record, exports and CRM webhook
  hold only the result (`matched`, `failed`, `not given`, `not on record`).
- The audit log records "set" or "removed" when staff change it, never the digits.

## Adding it

- **Add / Edit customer:** an optional "Astra ID" field. It is never filled in from the record; leave it blank to keep
  the current one.
- **CSV upload:** an optional `astra_id` column (exactly 4 digits, or empty).

The spoken lines exist in all 11 languages. Lines outside en/hi/kn/ta/te are drafts awaiting native-speaker review.
