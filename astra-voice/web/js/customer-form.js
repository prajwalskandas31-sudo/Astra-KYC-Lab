// "Add customer" / "Edit customer": one form, used on the Customers page and on a call record.
// The server checks it exactly like a CSV row (Indian mobile, no repeats, PAN last 4 only, Aadhaar masked).
import { api, esc, LANG_LABEL } from "./common.js";

const SECRET_FIELDS = ["phone", "date_of_birth", "pan_last4"];   // the screen gets "hidden" outside demo mode
const PLACEHOLDER = { phone: "98450 11223", pan_last4: "4821", date_of_birth: "" };

const HTML = `
  <dialog id="custDlg" class="dlg" aria-labelledby="custTitle">
    <form class="stack" id="custForm" novalidate>
      <h2 style="margin:0" id="custTitle">Add customer</h2>
      <label>Full name <input class="input" name="name" required maxlength="120" autocomplete="off" placeholder="e.g. Ramesh Kumar"></label>
      <label>Mobile number <input class="input" name="phone" required inputmode="tel" maxlength="20" autocomplete="off"></label>
      <label>Call language <select class="input" name="language"></select></label>
      <div class="add-row">
        <label>Date of birth <input class="input" name="date_of_birth" type="date" required></label>
        <label>PAN (last 4 digits) <input class="input" name="pan_last4" required inputmode="numeric" maxlength="4" autocomplete="off"></label>
      </div>
      <label>Astra ID <span class="sub">(optional: the 4 digits on the branch slip or passbook stamp)</span>
        <input class="input" name="astra_id" inputmode="numeric" maxlength="4" pattern="[0-9]{4}" autocomplete="off"></label>
      <label>Address <textarea class="input" name="address" required maxlength="500" rows="2" placeholder="House, street, city, PIN code"></textarea></label>
      <label>Purpose <span class="sub">(optional)</span> <input class="input" name="purpose" maxlength="200" placeholder="KYC confirmation"></label>
      <p class="sub" style="margin:0">Never enter Aadhaar or the full PAN: only the last 4 digits of PAN are kept.</p>
      <div id="custErr" role="alert"></div>
      <div class="toolbar" style="margin:0"><span class="spacer"></span>
        <button class="btn" type="button" id="custCancel">Cancel</button>
        <button class="btn primary" type="submit" id="custSave">Add customer</button></div>
    </form>
  </dialog>`;

let editing = null;   // { id, before, hidden } while editing; null while adding
let onSaved = () => {};

function setup() {
  if (document.getElementById("custDlg")) return;
  document.body.insertAdjacentHTML("beforeend", HTML);
  const $ = (id) => document.getElementById(id);
  $("custCancel").addEventListener("click", () => $("custDlg").close());
  $("custForm").addEventListener("submit", submit);
}

/** Open the form. `customer` (as GET /api/customers/{id} returns it) edits; none adds.
 *  `saved(customer)` runs after a successful save. */
export function openCustomerForm(customer = null, saved = () => {}) {
  setup();
  onSaved = saved;
  const $ = (id) => document.getElementById(id);
  const f = $("custForm");
  f.reset();
  f.language.innerHTML = Object.entries(LANG_LABEL).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("");
  f.date_of_birth.max = new Date().toISOString().slice(0, 10);
  $("custErr").innerHTML = "";
  const hidden = !!customer && customer.date_of_birth === "hidden";
  for (const k of SECRET_FIELDS) f[k].placeholder = hidden ? "Hidden: leave blank to keep" : PLACEHOLDER[k];
  // The Astra ID is never sent back to the screen: only whether one is on record.
  f.astra_id.placeholder = customer?.astra_id_set ? "On record: leave blank to keep" : "Not set";
  if (customer) {
    const before = { name: customer.name, language: customer.language, address: customer.address, purpose: customer.purpose,
      ...(hidden ? {} : { phone: customer.phone, date_of_birth: customer.date_of_birth, pan_last4: customer.pan_last4 }) };
    for (const [k, v] of Object.entries(before)) f[k].value = v ?? "";
    editing = { id: customer.id, before, hidden };
  } else {
    f.language.value = "auto";
    editing = null;
  }
  $("custTitle").textContent = customer ? `Edit ${customer.name}` : "Add customer";
  $("custSave").textContent = customer ? "Save changes" : "Add customer";
  $("custDlg").showModal();
  f.name.focus();
}

async function submit(e) {
  e.preventDefault();
  const $ = (id) => document.getElementById(id);
  const f = e.target;
  const body = Object.fromEntries(new FormData(f).entries());
  const required = ["name", "phone", "date_of_birth", "pan_last4", "address"]
    .filter((k) => !(editing && editing.hidden && SECRET_FIELDS.includes(k)));
  const missing = required.filter((k) => !String(body[k] || "").trim());
  body.astra_id = String(body.astra_id || "").replace(/[\s-]/g, "");
  if (body.astra_id && !/^\d{4}$/.test(body.astra_id)) {
    $("custErr").innerHTML = `<div class="banner bad">The Astra ID is exactly 4 digits, as on the branch slip.</div>`;
    return f.astra_id.focus();
  }
  if (missing.length) {
    $("custErr").innerHTML = `<div class="banner bad">Please fill in: ${missing.map((k) => esc(f[k].closest("label").firstChild.textContent.trim())).join(", ")}.</div>`;
    return f[missing[0]].focus();
  }
  // Editing sends only what changed; a hidden field left blank keeps its value.
  const changes = editing
    ? Object.fromEntries(Object.entries(body).filter(([k, v]) => String(v).trim() !== String(editing.before[k] ?? "").trim()
        && !(editing.hidden && SECRET_FIELDS.includes(k) && !String(v).trim())))
    : body;
  if (editing && !Object.keys(changes).length) { $("custDlg").close(); return; }
  $("custSave").disabled = true;
  try {
    const c = editing
      ? await api(`/customers/${encodeURIComponent(editing.id)}`, { method: "PATCH", body: changes })
      : await api("/customers", { method: "POST", body });
    $("custDlg").close();
    onSaved(c, !!editing);
  } catch (err) {
    $("custErr").innerHTML = `<div class="banner bad">${esc(err.message)}</div>`;
  } finally {
    $("custSave").disabled = false;
  }
}
