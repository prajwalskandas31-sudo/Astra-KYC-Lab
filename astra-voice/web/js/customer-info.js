// "Customer info": one panel per customer with two tabs.
//   Customer records: every call with them (open the record, play the recording there).
//   Customer profile: their details, read-only until Edit; then Save or Cancel.
// Less-used actions (practise in browser, inbound demo, erase) live here, so the table rows stay uncluttered.
import { api, esc, fmtTime, pill, LANG_LABEL } from "./common.js";

const FIELDS = [
  ["name", "Full name", "text", 120],
  ["phone", "Mobile number", "tel", 20],
  ["language", "Call language", "select"],
  ["date_of_birth", "Date of birth", "date"],
  ["pan_last4", "PAN (last 4 digits)", "text", 4],
  ["astra_id", "Astra ID (branch slip)", "text", 4],
  ["address", "Address", "textarea", 500],
  ["purpose", "Purpose", "text", 200],
];
const HIDDEN = ["phone", "date_of_birth", "pan_last4"];   // shown as "hidden" outside demo mode

const HTML = `
  <dialog id="infoDlg" class="dlg info-dlg" aria-labelledby="infoTitle">
    <div class="info-head">
      <div><h2 id="infoTitle" style="margin:0"></h2><div class="sub" id="infoSub"></div></div>
      <span class="spacer"></span>
      <button class="btn small" type="button" id="infoClose" aria-label="Close">✕</button>
    </div>
    <div class="info-tabs" role="tablist">
      <button type="button" role="tab" id="tabRecords" aria-controls="paneRecords">Customer records</button>
      <button type="button" role="tab" id="tabProfile" aria-controls="paneProfile">Customer profile</button>
    </div>
    <div id="infoMsg" role="status"></div>
    <section id="paneRecords" role="tabpanel" aria-labelledby="tabRecords"></section>
    <section id="paneProfile" role="tabpanel" aria-labelledby="tabProfile" hidden></section>
    <div class="info-foot" id="infoFoot"></div>
  </dialog>`;

let cust = null;
let me = null;
let editing = false;
let onChange = () => {};
const $ = (id) => document.getElementById(id);

function setup() {
  if ($("infoDlg")) return;
  document.body.insertAdjacentHTML("beforeend", HTML);
  $("infoClose").addEventListener("click", () => close());
  $("infoDlg").addEventListener("cancel", (e) => { if (editing) { e.preventDefault(); cancelEdit(); } });
  $("tabRecords").addEventListener("click", () => tab("records"));
  $("tabProfile").addEventListener("click", () => tab("profile"));
  $("paneProfile").addEventListener("click", profileClick);
  $("infoFoot").addEventListener("click", footClick);
}

function close() {
  editing = false;
  $("infoDlg").close();
}

function msg(html, kind = "info") {
  $("infoMsg").innerHTML = html ? `<div class="banner ${kind}">${html}</div>` : "";
}

/** Open Customer info. `customer` as GET /api/customers returns it; `staff` from staffNav();
 *  `changed()` runs after an edit or erase so the page can refresh. */
export function openCustomerInfo(customer, staff, flowParam = "", changed = () => {}, start = "records") {
  setup();
  cust = customer;
  me = staff;
  onChange = changed;
  editing = false;
  msg("");
  $("infoTitle").textContent = cust.name;
  $("infoSub").innerHTML = `${esc(cust.phone)} · ${pill(cust.status)}`;
  const can = (p) => me.permissions.includes(p);
  $("infoFoot").innerHTML = [
    can("calls") ? `<a class="btn small" href="/call.html?customer=${encodeURIComponent(cust.id)}${flowParam}" title="Free. Astra talks through this computer and you answer as the customer. No phone rings.">🖥 Practise in browser</a>` : "",
    can("calls") ? `<a class="btn small" href="/call.html?flow=form&customer=${encodeURIComponent(cust.id)}" title="Browser demo of this customer calling Astra">📥 Inbound demo</a>` : "",
    `<span class="spacer"></span>`,
    can("erase") ? `<button class="btn small danger" type="button" data-erase title="Delete this customer and all their call records (right to erasure)">🗑 Erase customer</button>` : "",
  ].join("");
  $("tabProfile").hidden = false;
  tab(start);
  $("infoDlg").showModal();
}

function tab(which) {
  if (editing && which !== "profile") return msg("Save or cancel your changes first.", "warn");
  const rec = which === "records";
  $("tabRecords").setAttribute("aria-selected", rec);
  $("tabProfile").setAttribute("aria-selected", !rec);
  $("paneRecords").hidden = !rec;
  $("paneProfile").hidden = rec;
  rec ? loadRecords() : renderProfile();
}

async function loadRecords() {
  if (!me.permissions.includes("records")) {
    $("paneRecords").innerHTML = `<p class="sub">Your role cannot open call records.</p>`;
    return;
  }
  $("paneRecords").innerHTML = `<p class="sub">Loading calls…</p>`;
  try {
    const calls = await api(`/customers/${encodeURIComponent(cust.id)}/calls`);
    $("paneRecords").innerHTML = calls.length ? `<ul class="info-calls">${calls.map((c) => `
      <li><a href="/record.html?id=${encodeURIComponent(c.id)}">
        <span class="info-when">${esc(fmtTime(c.started_at))}</span>
        <span class="info-what">${c.channel === "browser" ? "🖥 Browser demo" : c.channel === "link" ? "🔗 Call link (customer's browser)" : "📞 Phone call"}${c.workflow ? ` · ${esc(c.workflow)}` : c.flow === "form" ? " · Form help" : ""}
          ${c.recording ? `<span class="tag" title="Audio recording kept">🎧 Audio</span>` : ""}${c.corrections ? `<span class="tag">${c.corrections} correction${c.corrections > 1 ? "s" : ""}</span>` : ""}</span>
        ${pill(c.status)}<span class="info-go" aria-hidden="true">›</span></a></li>`).join("")}</ul>`
      : `<p class="sub">No calls with ${esc(cust.name)} yet.</p>`;
  } catch (e) {
    $("paneRecords").innerHTML = `<div class="banner bad">Could not load the calls: ${esc(e.message)}</div>`;
  }
}

function value(k) {
  if (k === "language") return LANG_LABEL[cust.language] || cust.language;
  if (k === "date_of_birth" && cust[k] && cust[k] !== "hidden") return new Date(cust[k] + "T00:00").toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
  if (k === "pan_last4" && cust[k] && cust[k] !== "hidden") return `•••• ${cust[k]}`;
  if (k === "astra_id") return cust.astra_id_set ? "On record (never shown)" : "Not set";
  return cust[k];
}

function renderProfile() {
  const canEdit = me.permissions.includes("upload");
  const hidden = cust.date_of_birth === "hidden";
  if (!editing) {
    $("paneProfile").innerHTML = `
      <dl class="info-dl">${FIELDS.map(([k, label]) => `<div><dt>${esc(label)}</dt><dd>${esc(value(k) || "—")}</dd></div>`).join("")}</dl>
      <div class="toolbar info-actions"><span class="spacer"></span>
        ${canEdit ? `<button class="btn primary small" type="button" data-edit>✏️ Edit</button>` : `<span class="sub">Ask an admin to change these details.</span>`}</div>`;
    return;
  }
  $("paneProfile").innerHTML = `<form class="stack" id="infoForm" novalidate>
      ${FIELDS.map(([k, label, type, max]) => {
        const v = HIDDEN.includes(k) && hidden ? "" : (cust[k] ?? "");
        const ph = k === "astra_id" ? (cust.astra_id_set ? "On record: leave blank to keep" : "4 digits from the branch slip")
          : HIDDEN.includes(k) && hidden ? "Hidden: leave blank to keep" : "";
        if (type === "select") return `<label>${esc(label)} <select class="input" name="${k}">${Object.entries(LANG_LABEL).map(([c, l]) => `<option value="${c}" ${c === cust.language ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></label>`;
        if (type === "textarea") return `<label>${esc(label)} <textarea class="input" name="${k}" rows="2" maxlength="${max}">${esc(v)}</textarea></label>`;
        return `<label>${esc(label)} <input class="input" name="${k}" type="${type}" value="${esc(v)}" ${max ? `maxlength="${max}"` : ""} placeholder="${esc(ph)}" autocomplete="off"></label>`;
      }).join("")}
      <p class="sub" style="margin:0">Never enter Aadhaar or the full PAN. Every change is written to the audit log.</p>
      <div class="toolbar info-actions"><span class="spacer"></span>
        <button class="btn small" type="button" data-cancel>Cancel</button>
        <button class="btn primary small" type="submit">Save</button></div>
    </form>`;
  $("infoForm").addEventListener("submit", save);
  $("infoForm").querySelector("input").focus();
}

function profileClick(e) {
  if (e.target.closest("[data-edit]")) { editing = true; msg(""); renderProfile(); }
  if (e.target.closest("[data-cancel]")) cancelEdit();
}

function cancelEdit() {
  editing = false;
  msg("");
  renderProfile();
}

async function save(e) {
  e.preventDefault();
  const form = Object.fromEntries(new FormData(e.target).entries());
  const hidden = cust.date_of_birth === "hidden";
  const body = {};
  for (const [k] of FIELDS) {
    const v = String(form[k] ?? "").trim();
    if (HIDDEN.includes(k) && hidden && !v) continue;          // hidden and left blank: keep
    if (v !== String(cust[k] ?? "")) body[k] = v;
  }
  if (!Object.keys(body).length) { cancelEdit(); return msg("Nothing changed."); }
  const btn = e.target.querySelector('[type="submit"]');
  btn.disabled = true;
  try {
    const out = await api(`/customers/${encodeURIComponent(cust.id)}`, { method: "PATCH", body });
    cust = { ...cust, ...out };
    editing = false;
    $("infoTitle").textContent = cust.name;
    $("infoSub").innerHTML = `${esc(cust.phone)} · ${pill(cust.status)}`;
    renderProfile();
    msg(`Saved.${out.warning ? ` Note: ${esc(out.warning)}.` : ""}`, out.warning ? "warn" : "info");
    onChange();
  } catch (err) {
    btn.disabled = false;
    msg(`Could not save: ${esc(err.message)}`, "bad");
  }
}

let eraseArmed = null;
async function footClick(e) {
  const b = e.target.closest("[data-erase]");
  if (!b) return;
  if (!eraseArmed) {   // two clicks, so a record is never erased by accident
    b.textContent = "Click again to erase everything";
    eraseArmed = setTimeout(() => { eraseArmed = null; b.textContent = "🗑 Erase customer"; }, 4000);
    return;
  }
  clearTimeout(eraseArmed);
  eraseArmed = null;
  try {
    const r = await api(`/customers/${encodeURIComponent(cust.id)}`, { method: "DELETE" });
    close();
    onChange(`Erased ${esc(cust.name)}. ${r.calls_deleted} call record(s) and their audio deleted.`);
  } catch (err) { msg(`Erase failed: ${esc(err.message)}`, "bad"); }
}
