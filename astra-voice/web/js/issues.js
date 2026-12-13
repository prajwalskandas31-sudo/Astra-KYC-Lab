// Issue archive: where calls go wrong, grouped by flow step and language. Read-only.
import { api, esc, fmtTime, LANG_LABEL, staffNav } from "./common.js";

const $ = (id) => document.getElementById(id);
const STEP = { consent: "Consent", helper_check: "Helper check", dob: "Date of birth", pan: "PAN last 4", otp: "SMS code",
  astra_id: "Astra ID", confirm_name: "Confirm name", confirm_address: "Confirm address", capture_name: "Correct name",
  capture_address: "Correct address", confirm_correction: "Confirm correction", lang_pick: "Language choice",
  form_select: "Which form", menu: "Form menu", fill: "Filling a box", ask_field: "Ask a detail" };
const stepName = (s) => STEP[s] || (s || "?").replace(/_/g, " ");
const flowName = (f) => (f === "form" ? "Form help" : f && f.startsWith("flow:") ? "Workflow" : "KYC");

async function load() {
  let d;
  try { d = await api(`/issues?days=${encodeURIComponent($("days").value)}`); } catch (e) {
    $("msg").innerHTML = `<div class="banner bad">${esc(e.message)}</div>`; return;
  }
  const label = (k) => d.kinds[k] || k;
  $("totals").innerHTML = d.total
    ? Object.entries(d.totals).sort((a, b) => b[1] - a[1]).map(([k, n]) => `<span class="tag">${esc(label(k))}: ${n}</span>`).join(" ")
    : "";
  $("groups").innerHTML = d.groups.length ? d.groups.map((g) => `
    <tr><td>${esc(flowName(g.flow))}</td><td><strong>${esc(stepName(g.step))}</strong></td>
      <td>${esc(LANG_LABEL[g.lang] || g.lang)}</td><td class="num">${g.count}</td><td class="num">${g.calls}</td>
      <td>${Object.entries(g.kinds).sort((a, b) => b[1] - a[1]).map(([k, n]) => `<span class="tag">${esc(label(k))} ×${n}</span>`).join(" ")}</td></tr>`).join("")
    : `<tr><td colspan="6">No issues in this period. 🎉</td></tr>`;
  $("recent").innerHTML = d.recent.length ? d.recent.map((r) => `
    <tr><td>${esc(fmtTime(r.at))}</td><td>${esc(stepName(r.step))}</td><td>${esc(LANG_LABEL[r.lang] || r.lang || "")}</td>
      <td>${esc(label(r.kind))}<div class="sub">${esc(r.detail || "")}</div></td>
      <td class="addr">${esc(r.snippet || "")}</td>
      <td><a href="/record.html?id=${encodeURIComponent(r.call_id)}">Record</a></td></tr>`).join("")
    : `<tr><td colspan="6">Nothing yet.</td></tr>`;
}

$("refresh").addEventListener("click", load);
$("days").addEventListener("change", load);
staffNav().then(load);
