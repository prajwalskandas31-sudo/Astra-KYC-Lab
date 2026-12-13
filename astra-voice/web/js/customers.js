import { api, esc, pill, loadConfig, providerBanner, LANG_LABEL, staffNav, fmtTime, fmtWhen } from "./common.js";
import { openCustomerForm as openForm } from "./customer-form.js";
import { openCustomerInfo } from "./customer-info.js";

const STATUSES = ["Pending", "Completed", "Needs human", "No answer", "Callback requested", "Refused", "Dial failed"];
let me = { role: "agent", permissions: [] };
let tel = {};                 // phone calling for this organisation: ready, number, hours, open_now
const picked = new Set();     // customers ticked for calling together
// ?status=Needs%20human shows only that status (the dashboard's "Needs you" links here).
const ONLY = STATUSES.find((s) => s === new URLSearchParams(location.search).get("status")) || null;
let shownIds = [];            // customers in the table right now; "select all" ticks only these
const STAGE = { queued: "Queued to dial", in_progress: "On a call now", callback_booked: "Callback booked", handed_off: "Handed off to staff", stopped: "Stopped" };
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
    $("rows").innerHTML = `<tr><td colspan="6" class="empty">No customers yet.${me.permissions.includes("upload") ? " Click “Add customer” or upload a CSV." : " Ask an admin to upload a customer list."}</td></tr>`;
    return;
  }
  $("rows").innerHTML = customers.map((c) => {
    const rec = c.last_call;
    const corr = (rec && rec.corrections ? `<span class="tag">${rec.corrections} correction${rec.corrections > 1 ? "s" : ""}</span>` : "")
      + (c.callback_due ? `<span class="tag" title="Astra will call again at this time (India time). It is kept inside calling hours, so a call that ends after closing is retried at the next opening.">🔁 Retry ${esc(fmtWhen(c.callback_due))}</span>` : "");
    const canCall = me.permissions.includes("calls");
    const phoneTip = tel.ready ? `Ring ${esc(c.name)}'s real phone now from ${esc(tel.number || "the calling number")}. This is a paid call.` : "Phone calls are not set up yet: an admin adds Twilio on the Secrets screen";
    return `<tr>
      ${canCall ? `<td class="pick"><input type="checkbox" data-pick="${esc(c.id)}" ${picked.has(c.id) ? "checked" : ""} aria-label="Select ${esc(c.name)}"></td>` : ""}
      <td class="who"><strong>${esc(c.name)}</strong><div class="num sub">${esc(c.phone)}</div></td>
      <td>${langCell(c)}</td>
      <td>${pill(c.status)}${corr}${["queued", "in_progress", "callback_booked"].includes(c.stage) ? `<div class="sub" style="font-size:12px">${esc(STAGE[c.stage] || c.stage)}</div>` : ""}${rec?.workflow ? `<div class="sub" style="font-size:12px">via ${esc(rec.workflow)}</div>` : ""}</td>
      <td class="sub last-call">${rec ? esc(fmtTime(rec.started_at)) : "—"}</td>
      <td class="act"><div class="act-row">
        ${canCall ? `<button class="btn small primary" data-phone="${esc(c.id)}" data-name="${esc(c.name)}" title="${phoneTip}" ${tel.ready ? "" : "disabled"}>📞 Ring phone</button>` : ""}
        ${canCall ? `<button class="btn small" data-link="${esc(c.id)}" data-name="${esc(c.name)}" title="A private link for ${esc(c.name)}: they tap it on their phone and Astra talks with them live in their language. No phone line needed (works while Twilio is a trial account or the number is international).">🔗 Call link</button>` : ""}
        <button class="btn small" data-info="${esc(c.id)}" title="Call records and profile">Customer info</button>
      </div></td>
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
    if (!me.permissions.includes("workflows")) throw new Error("no workflows");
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
    [...picked].forEach((id) => { if (!customersById[id]) picked.delete(id); });
    renderStats(customers);
    const shown = ONLY ? customers.filter((c) => c.status === ONLY) : customers;
    shownIds = shown.map((c) => c.id);
    $("filterNote").innerHTML = ONLY
      ? `<div class="banner info">Showing ${shown.length} customer${shown.length === 1 ? "" : "s"} with status “${esc(ONLY)}”. <a href="/customers.html">Show all customers</a></div>`
      : "";
    if (ONLY && !shown.length && customers.length) {
      $("rows").innerHTML = `<tr><td colspan="6" class="empty">No customers with status “${esc(ONLY)}” right now.</td></tr>`;
    } else {
      renderRows(shown);
    }
    renderSelection();
  } catch (e) {
    $("rows").innerHTML = `<tr><td colspan="6">Could not load customers: ${esc(e.message)}</td></tr>`;
  }
}

$("rows").addEventListener("click", async (e) => {
  const pk = e.target.closest("input[data-pick]");
  if (pk) { pk.checked ? picked.add(pk.dataset.pick) : picked.delete(pk.dataset.pick); return renderSelection(); }
  const ph = e.target.closest("button[data-phone]");
  if (ph) return phoneCall(ph);
  const lk = e.target.closest("button[data-link]");
  if (lk) return callLink(lk);
  const inf = e.target.closest("button[data-info]");
  if (inf && customersById[inf.dataset.info]) {
    openCustomerInfo(customersById[inf.dataset.info], me, flowParam(), (note) => { if (note) showMsg(note); refresh(); });
  }
});

// "Upload CSV" opens a dialog with the column list; choosing a file there uploads it.
$("csvBtn").addEventListener("click", () => $("csvDlg").showModal());
$("csv").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  $("csvDlg").close();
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

// ------------------------------------------------------------------ real phone calls (Twilio)
function flowValue() { return $("wf").hidden ? "kyc" : ($("wf").value || "kyc"); }

async function phoneCall(btn) {
  btn.disabled = true;
  try {
    const r = await api("/calls", { method: "POST", body: { customer_id: btn.dataset.phone, channel: "phone", flow: flowValue() } });
    const what = flowValue() === "form" ? " Astra will help them fill in their form, box by box, in their language." : "";
    showMsg(`Calling ${esc(btn.dataset.name)} from ${esc(tel.number || "your calling number")}.${what} The conversation runs on their phone; <a href="/record.html?id=${encodeURIComponent(r.call_id)}">open the live record</a>.`);
  } catch (err) {
    // A phone line that can't reach them (Twilio trial, international number): the call link still can.
    const why = /trial|geo|permission|international|not.*verified|unverified/i.test(err.message)
      ? ` You can still reach them now: use <strong>🔗 Call link</strong> and send it to them.` : "";
    showMsg(`Could not call ${esc(btn.dataset.name)}: ${esc(err.message)}${why}`, "bad");
  }
  btn.disabled = !tel.ready;
  refresh();
}

// ------------------------------------------------------------------ call links: Astra talks with the customer in their phone's browser
async function callLink(btn) {
  btn.disabled = true;
  try {
    const r = await api(`/customers/${encodeURIComponent(btn.dataset.link)}/call-link`, { method: "POST", body: { flow: flowValue() } });
    let copied = false;
    try { await navigator.clipboard.writeText(r.message); copied = true; } catch {}
    const wa = `https://wa.me/?text=${encodeURIComponent(r.message)}`;
    const smsHref = `sms:?&body=${encodeURIComponent(r.message)}`;
    showMsg(`Call link for ${esc(btn.dataset.name)}${copied ? " (message copied)" : ""}. Send it to them: when they tap it, Astra talks with them live in their language. `
      + `Valid until ${esc(fmtTime(r.expires_at))}, up to ${r.max_calls} calls.<br><code style="word-break:break-all">${esc(r.url)}</code><br>`
      + `<a class="btn small" href="${esc(wa)}" target="_blank" rel="noopener noreferrer">Share on WhatsApp</a> `
      + `<a class="btn small" href="${esc(smsHref)}">Send by SMS</a>`);
  } catch (err) {
    showMsg(`Could not make a call link for ${esc(btn.dataset.name)}: ${esc(err.message)}`, "bad");
  }
  btn.disabled = false;
}

function renderSelection() {
  const n = picked.size;
  $("selbar").hidden = !n;
  $("selCount").textContent = `${n} selected`;
  const all = shownIds;
  $("pickAll").checked = n > 0 && all.every((id) => picked.has(id));
  $("pickAll").indeterminate = n > 0 && !$("pickAll").checked;
  $("callNow").disabled = $("callLater").disabled = !tel.ready;
  $("hoursNote").innerHTML = tel.ready
    ? `Calls go out from <strong>${esc(tel.number)}</strong>${tel.dedicated ? " (your organisation's own number)" : ""}, only between <strong>${esc((tel.hours || "").replace("-", "–"))}</strong> IST, a few at a time. Hard stop at the end: calls still waiting move to the next morning, and a live call is cut at closing time.${tel.open_now ? "" : " <strong>Calls are closed right now</strong>, so “Call now” queues them for the next opening."}`
    : "Phone calls are not set up for your organisation yet. An admin adds Twilio on the Secrets screen.";
}

$("pickAll").addEventListener("change", (e) => {
  shownIds.forEach((id) => (e.target.checked ? picked.add(id) : picked.delete(id)));
  document.querySelectorAll("input[data-pick]").forEach((b) => { b.checked = e.target.checked; });
  renderSelection();
});
$("selClear").addEventListener("click", () => { picked.clear(); renderRows(Object.values(customersById)); renderSelection(); });

async function queue(at) {
  const body = { customer_ids: [...picked], flow: flowValue() };
  if (at) body.at = `${at}:00+05:30`;   // the picker is in India time, like the calling hours
  try {
    const r = await api("/calls/queue", { method: "POST", body });
    const first = r.calls.map((c) => c.due_at).sort()[0];
    const moved = r.calls.some((c) => c.moved_to_hours);
    const skipped = r.skipped.length ? `<br>Not queued: ${r.skipped.map((x) => `${esc(x.name || "unknown")} (${esc(x.reason.replace(/\(.*\)/, "").trim())})`).join(", ")}.` : "";
    showMsg(`Queued ${r.queued} call${r.queued === 1 ? "" : "s"}${first ? `, starting ${esc(fmtTime(first))}` : ""}. Astra dials up to ${r.per_round} every 30 seconds.${moved ? ` Some times were outside calling hours (${esc(r.hours)} IST) and moved to the next opening.` : ""}${skipped}`, r.skipped.length ? "warn" : "info");
    picked.clear();
  } catch (err) {
    showMsg(`Could not queue the calls: ${esc(err.message)}`, "bad");
  }
  refresh();
}
$("callNow").addEventListener("click", () => queue(null));
$("callLater").addEventListener("click", () => {
  const v = $("callAt").value;
  if (!v) { showMsg("Pick a date and time first.", "warn"); $("callAt").focus(); return; }
  queue(v);
});
$("unqueue").addEventListener("click", async () => {
  try {
    const r = await api("/calls/queue/cancel", { method: "POST", body: { customer_ids: [...picked] } });
    showMsg(`Cancelled ${r.cancelled} queued call${r.cancelled === 1 ? "" : "s"}.`);
  } catch (err) { showMsg(`Could not cancel: ${esc(err.message)}`, "bad"); }
  refresh();
});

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
  tel = cfg.telephony || {};
  $("pickHead").hidden = !me.permissions.includes("calls");
  $("biz").textContent = `${cfg.header_name || "Astra Voice"} · Customers`;
  await loadWorkflows();
  const isAdmin = me.role === "admin";
  $("reset").hidden = !isAdmin || !cfg.demo_mode;
  $("csvBtn").hidden = !me.permissions.includes("upload");
  $("addBtn").hidden = !me.permissions.includes("customer_add");
  // anyone who places calls chooses what they are for (KYC or form help); workflows are listed for those who build them
  $("wf").hidden = document.querySelector('label[for="wf"]').hidden = !(me.permissions.includes("calls") || me.permissions.includes("workflows"));
  if (me.org) $("listTitle").textContent = `${me.org} customers`;
  refresh();
})();
