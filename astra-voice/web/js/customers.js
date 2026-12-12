import { api, esc, pill, loadConfig, providerBanner, LANG_LABEL, staffNav, fmtTime } from "./common.js";
import { openCustomerForm as openForm } from "./customer-form.js";

const STATUSES = ["Pending", "Completed", "Needs human", "No answer", "Callback requested", "Refused"];
let me = { role: "agent", permissions: [] };
const $ = (id) => document.getElementById(id);

function showMsg(html, kind = "info") {
  $("msg").innerHTML = html ? `<div class="banner ${kind}">${html}</div>` : "";
}

function renderStats(customers) {
  const counts = Object.fromEntries(STATUSES.map((s) => [s, 0]));
  customers.forEach((c) => { counts[c.status] = (counts[c.status] || 0) + 1; });
  const corrections = customers.reduce((n, c) => n + (c.last_call?.corrections || 0), 0);
  $("stats").innerHTML = [
    ["Customers", customers.length],
    ...STATUSES.map((s) => [s, counts[s]]),
    ["Corrections flagged", corrections],
  ].map(([l, n]) => `<div class="card stat"><div class="n">${n}</div><div class="l">${esc(l)}</div></div>`).join("");
}

function renderRows(customers) {
  if (!customers.length) {
    $("rows").innerHTML = `<tr><td colspan="9" class="empty">No customers yet.${me.permissions.includes("upload") ? " Click “Add customer” or upload a CSV." : " Ask an admin to upload a customer list."}</td></tr>`;
    return;
  }
  $("rows").innerHTML = customers.map((c) => {
    const rec = c.last_call;
    const corr = (rec && rec.corrections ? `<span class="tag">${rec.corrections} correction${rec.corrections > 1 ? "s" : ""}</span>` : "")
      + (c.callback_due ? `<span class="tag" title="Callback scheduled">📞 ${esc(fmtTime(c.callback_due))}</span>` : "");
    const canCall = me.permissions.includes("calls");
    return `<tr class="${rec ? "clickable" : ""}" data-call="${rec ? esc(rec.id) : ""}">
      <td><strong>${esc(c.name)}</strong></td>
      <td class="num">${esc(c.phone)}</td>
      <td>${langCell(c)}</td>
      <td class="num">${esc(c.date_of_birth)}</td>
      <td class="num">${esc(c.pan_last4)}</td>
      <td class="addr"><div class="clamp" title="${esc(c.address)}">${esc(c.address)}</div></td>
      <td class="purpose"><div class="clamp" title="${esc(c.purpose)}">${esc(c.purpose)}</div></td>
      <td>${pill(c.status)}${corr}${rec?.workflow ? `<div class="sub" style="font-size:12px">via ${esc(rec.workflow)}</div>` : ""}</td>
      <td style="text-align:right">
        ${canCall ? `<a class="btn small primary" href="/call.html?customer=${encodeURIComponent(c.id)}${flowParam()}">${rec ? "Call again" : "Start call"}</a>` : ""}
        ${canCall ? `<a class="btn small" href="/call.html?flow=form&customer=${encodeURIComponent(c.id)}" title="Simulate this customer calling Astra: form help or KYC">Customer calls in</a>` : ""}
        ${rec ? `<a class="btn small" href="/record.html?id=${encodeURIComponent(rec.id)}">Record</a>` : ""}
        ${me.permissions.includes("upload") ? `<button class="btn small" data-edit="${esc(c.id)}" title="Change this customer's details">Edit</button>` : ""}
        ${me.permissions.includes("erase") ? `<button class="btn small danger" data-erase="${esc(c.id)}" data-name="${esc(c.name)}" title="Delete this customer and all their call records (right to erasure)">Erase</button>` : ""}
      </td>
    </tr>`;
  }).join("");
}

// The language Astra calls in. "Auto" picks by the PIN code / city in the address; any fixed language wins over it.
function langCell(c) {
  const a = c.auto_language;
  const why = c.language === "auto"
    ? `→ ${esc(a.name)}, ${esc(a.why)}`
    : (a && a.language !== c.language && !a.why.startsWith("location unknown") ? `Address suggests ${esc(a.name)}; kept ${esc(LANG_LABEL[c.language]?.split(" ").pop() || c.language)}` : "");
  if (!me.permissions.includes("customers")) return `<span class="lang">${esc(LANG_LABEL[c.language] || c.language)}</span>`;
  return `<select class="select-sm" data-lang="${esc(c.id)}" aria-label="Call language for ${esc(c.name)}">
      ${Object.entries(LANG_LABEL).map(([k, v]) => `<option value="${k}" ${k === c.language ? "selected" : ""}>${esc(k === "auto" && a ? `📍 Auto (${a.name})` : v)}</option>`).join("")}
    </select>${why ? `<span class="auto-why">${why}</span>` : ""}`;
}

$("rows").addEventListener("change", async (e) => {
  const sel = e.target.closest("select[data-lang]");
  if (!sel) return;
  try {
    const c = await api(`/customers/${encodeURIComponent(sel.dataset.lang)}`, { method: "PATCH", body: { language: sel.value } });
    showMsg(`${esc(c.name)} will be called in ${c.language === "auto" ? `their area's language (now ${esc(c.auto_language.name)})` : esc(LANG_LABEL[c.language])}.`);
  } catch (err) { showMsg(`Could not change the language: ${esc(err.message)}`, "bad"); }
  refresh();
});

function flowParam() {
  const v = $("wf").value;
  return v && v !== "kyc" ? `&flow=${encodeURIComponent(v)}` : "";
}

async function loadWorkflows() {
  try {
    const list = (await api("/workflows")).filter((w) => !w.problems.length);
    $("wf").insertAdjacentHTML("beforeend", list.map((w) => `<option value="flow:${esc(w.id)}">${esc(w.name)}${w.active ? " (on)" : ""}</option>`).join(""));
    const saved = localStorage.getItem("astra.wf");
    if (saved && [...$("wf").options].some((o) => o.value === saved)) $("wf").value = saved;
  } catch { /* workflows are optional */ }
  $("wf").addEventListener("change", () => { localStorage.setItem("astra.wf", $("wf").value); refresh(); });
}

async function refresh() {
  try {
    const customers = await api("/customers");
    customersById = Object.fromEntries(customers.map((c) => [c.id, c]));
    renderStats(customers);
    renderRows(customers);
  } catch (e) {
    $("rows").innerHTML = `<tr><td colspan="9">Could not load customers: ${esc(e.message)}</td></tr>`;
  }
}

$("rows").addEventListener("click", async (e) => {
  const ed = e.target.closest("button[data-edit]");
  if (ed) return customersById[ed.dataset.edit] && openCustomerForm(customersById[ed.dataset.edit]);
  const er = e.target.closest("button[data-erase]");
  if (er) {
    if (!confirm(`Erase ${er.dataset.name} and all their call records? This cannot be undone.`)) return;
    try { const r = await api(`/customers/${encodeURIComponent(er.dataset.erase)}`, { method: "DELETE" }); showMsg(`Erased. ${r.calls_deleted} call record(s) deleted.`); }
    catch (err) { showMsg(`Erase failed: ${esc(err.message)}`, "bad"); }
    return refresh();
  }
  if (e.target.closest("a, button")) return;
  const tr = e.target.closest("tr[data-call]");
  if (tr && tr.dataset.call) location.href = `/record.html?id=${encodeURIComponent(tr.dataset.call)}`;
});

$("csv").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const fd = new FormData();
  fd.append("file", file);
  try {
    const r = await api("/customers/upload", { method: "POST", body: fd });
    showMsg(`Added ${r.added} customer(s).${r.workflow ? ` ${r.queued} queued for calls by “${esc(r.workflow)}”.` : ""}${r.errors.length ? "<br>" + r.errors.map(esc).join("<br>") : ""}`, r.errors.length ? "warn" : "info");
    refresh();
  } catch (err) {
    showMsg(`Upload failed: ${esc(err.message)}`, "bad");
  }
  e.target.value = "";
});

// "Add customer" and "Edit": the shared form (customer-form.js).
let customersById = {};
function savedMsg(c, edited) {
  showMsg(`${edited ? "Saved changes to" : "Added"} ${esc(c.name)}.${c.warning ? ` Note: ${esc(c.warning)}.` : ""}`, c.warning ? "warn" : "info");
  refresh();
}
function openCustomerForm(c = null) { openForm(c, savedMsg); }
$("addBtn").addEventListener("click", () => openCustomerForm());

// Two clicks to reset, so call records aren't wiped by accident.
let resetArmed = null;
$("reset").addEventListener("click", async () => {
  const btn = $("reset");
  if (!resetArmed) {
    btn.textContent = "Click again to delete all calls";
    resetArmed = setTimeout(() => { resetArmed = null; btn.textContent = "Reset demo data"; }, 4000);
    return;
  }
  clearTimeout(resetArmed);
  resetArmed = null;
  btn.textContent = "Reset demo data";
  try {
    await api("/demo/reset", { method: "POST" });
    showMsg("Demo data reset.");
  } catch (e) {
    showMsg(`Reset failed: ${esc(e.message)}`, "bad");
  }
  refresh();
});

// Coming back from a call with the Back button restores a cached page; reload the data.
window.addEventListener("pageshow", (e) => { if (e.persisted) refresh(); });

(async () => {
  me = await staffNav();
  const cfg = await loadConfig();
  providerBanner(cfg, $("banners"));
  $("biz").textContent = `${cfg.business_name} · Customers`;
  await loadWorkflows();
  const isAdmin = me.role === "admin";
  $("reset").hidden = !isAdmin || !cfg.demo_mode;
  document.querySelector('label[for="csv"]').hidden = !me.permissions.includes("upload");
  $("addBtn").hidden = !me.permissions.includes("customer_add");
  $("wf").hidden = document.querySelector('label[for="wf"]').hidden = !me.permissions.includes("workflows");
  if (me.org) $("listTitle").textContent = `${me.org} customers`;
  refresh();
})();
