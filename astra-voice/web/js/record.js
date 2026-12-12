import { api, esc, pill, param, fmtTime, LANG_LABEL, staffNav } from "./common.js";
import { openCustomerForm } from "./customer-form.js";

let canEdit = false;   // staff who may add customers may also edit them

const INTEGRITY = {
  "intact and anchored": ["ok", "✅ Intact and anchored", "Every turn's hash chain verifies, and the final hash matches the signed entry written outside the database when the call ended."],
  "intact, not anchored": ["warn", "⚠ Intact, not anchored", "The hash chain verifies, but no external anchor was found for this call."],
  "head does not match anchor": ["bad", "❌ Changed after the call", "The transcript was rewritten after the call ended: its hash no longer matches the anchored one."],
  "tampered": ["bad", "❌ Tampered", "A stored turn was edited, deleted or re-ordered."],
  "in progress": ["info", "⏳ Call in progress", "The record is anchored when the call ends."],
  "legacy (no hash chain)": ["warn", "Legacy record", "Recorded before the audit chain existed."],
};

function auditCard(a) {
  const [kind, title, text] = INTEGRITY[a.integrity] || ["warn", a.integrity, ""];
  const anchor = a.anchor || {};
  return `<section class="card audit ${kind}" style="margin-bottom:16px">
    <h2>Audit validity</h2>
    <div class="big">${esc(title)}</div>
    <p class="sub">${esc(text)}</p>
    <dl class="kv">
      <dt>Hash chain</dt><dd>${a.valid === true ? `valid · ${a.turns} turns` : a.valid === false ? `broken at turn ${esc(a.broken_at_seq)} (${esc(a.reason)})` : "—"}</dd>
      <dt>Head hash</dt><dd><code class="hash">${esc(a.head || "—")}</code></dd>
      <dt>External anchor</dt><dd>${anchor.anchored ? `entry #${esc(anchor.anchor_seq)} at ${esc(fmtTime(anchor.anchored_at))}${anchor.matches ? " · matches" : " · <strong>does not match</strong>"}` : "not anchored"}</dd>
    </dl></section>`;
}

// Turns that were not part of the KYC script (see dialogue.py, turn-taking).
const KIND_TAG = {
  digression: "side conversation",
  backchannel: "backchannel while Astra spoke",
  noise: "noise interrupted Astra",
};

const FIELD_RESULT = {
  confirmed: "✅ Confirmed by customer",
  corrected: "✏️ Corrected, flagged for staff",
  pending: "⏳ Not finished",
  "not reached": "— Not reached",
};

function fieldRow(label, f) {
  return `<tr><td>${label}</td><td>${esc(f.on_record)}</td><td>${esc(FIELD_RESULT[f.result] || f.result)}</td>
    <td>${f.corrected_to ? `<strong>${esc(f.corrected_to)}</strong>` : "—"}</td></tr>`;
}

// Form-filling help: which boxes Astra explained. No identity check and no answers are collected.
function formCard(f) {
  const rows = (f.fields || []).filter((x) => f.explained.includes(x.n) || f.skipped.includes(x.n));
  return `<section class="card" style="margin-bottom:16px">
    <h2>${f.title ? `Form ${esc(f.code)}: ${esc(f.title)}` : "Form not chosen"}</h2>
    <p class="sub">${f.explained.length} of ${(f.fields || []).length} boxes explained. The customer's answers are on the paper only.</p>
    <div class="table-wrap"><table><thead><tr><th>Box</th><th>Label</th><th>Result</th></tr></thead>
    <tbody>${rows.map((x) => `<tr><td class="num">${x.n}</td><td>${esc(x.label)}</td><td>${f.skipped.includes(x.n) ? "Left blank" : "Explained"}</td></tr>`).join("") || '<tr><td colspan="3">None</td></tr>'}</tbody></table></div>
  </section>`;
}

function render(r) {
  const id = encodeURIComponent(r.call_id);
  return `
    <div class="toolbar">
      <div>
        <h1>${esc(r.customer.name)} ${pill(r.status)}</h1>
        <p class="lede" style="margin:0">${esc(r.customer.phone)} · ${esc(LANG_LABEL[r.customer.language] || r.customer.language)} · ${esc(r.customer.purpose)} · Call ${esc(r.call_id)}</p>
      </div>
      <span class="spacer"></span>
      ${canEdit && r.customer.id !== "guest" ? `<button class="btn" id="editCustomer" type="button" title="Change this customer's details">Edit customer</button>` : ""}
      <a class="btn" href="/api/calls/${id}/download?format=json">Download JSON</a>
      <a class="btn" href="/api/calls/${id}/download?format=txt">Download TXT</a>
      <a class="btn primary" href="/call.html?${r.form ? "flow=form&" : ""}${r.customer.id === "guest" ? "" : `customer=${encodeURIComponent(r.customer.id)}`}">Browser demo again</a>
    </div>

    <div class="rec-grid" style="margin-top:16px">
      <div class="card"><div class="sub">Outcome</div><div class="big">${esc(r.status)}</div><div class="sub">${esc(r.ended_reason || "")}</div></div>
      <div class="card"><div class="sub">Consent</div><div class="big">${r.consent.given ? "Recorded" : "Not given"}</div><div class="sub">${r.consent.given ? esc(fmtTime(r.consent.at)) : ""}</div></div>
      ${r.form ? "" : `<div class="card"><div class="sub">Identity verification</div><div class="big">${esc(r.verification.result)}</div>
        <div class="sub">${r.verification.dob_heard ? `DOB heard: ${esc(r.verification.dob_heard)}` : ""}${r.verification.pan_heard ? ` · PAN heard: ${esc(r.verification.pan_heard)}` : ""} · SMS code: ${esc(r.verification.sms_code)}</div></div>`}
      <div class="card"><div class="sub">Who was on the call</div><div class="big">${r.assisted ? "Customer + helper" : "Customer"}</div>
        <div class="sub">${r.assisted ? `Helper: ${esc(r.assisted.helper)} · answers must come from the customer` : "No helper reported"}${r.accessibility.slow_speech ? " · asked for slower speech" : ""}${r.redactions.length ? ` · ${esc(r.redactions.join(", "))} number masked` : ""}</div></div>
      <div class="card"><div class="sub">Timing</div><div class="big">${r.duration_seconds != null ? `${r.duration_seconds}s` : "—"}</div>
        <div class="sub">${esc(fmtTime(r.started_at))} → ${esc(fmtTime(r.ended_at))} · ${esc(r.channel)} · voice: ${esc(r.voice_provider)} · by ${esc(r.started_by || "—")}</div></div>
    </div>
    ${auditCard(r.audit)}
    ${r.recording ? `<section class="card" style="margin-bottom:16px"><h2>Call recording</h2>
      <audio controls preload="none" src="/api/calls/${id}/recording" style="width:100%"></audio>
      <p class="sub">${r.recording.seconds ? `${r.recording.seconds} seconds · ` : ""}${r.recording.stored ? "Stored encrypted by Astra with this record" : "Being copied from the phone provider"}; deleted with the record. Playing it is logged. Compare it with the transcript and the fields below.</p></section>` : ""}
    ${r.workflow ? `<section class="card" style="margin-bottom:16px"><h2>Workflow: ${esc(r.workflow.name)}</h2>
      <p class="sub" style="margin:0 0 8px">${r.workflow.steps.map(esc).join(" → ") || "—"}</p>
      ${Object.keys(r.workflow.answers || {}).length ? `<dl class="kv">${Object.entries(r.workflow.answers).map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("")}</dl>` : ""}
    </section>` : ""}

    ${r.form ? formCard(r.form) : `<section class="card" style="margin-bottom:16px">
      <h2>KYC fields</h2>
      <div class="table-wrap"><table>
        <thead><tr><th>Field</th><th>On record</th><th>Result</th><th>Customer correction</th></tr></thead>
        <tbody>${fieldRow("Name", r.fields.name)}${fieldRow("Address", r.fields.address)}</tbody>
      </table></div>
    </section>`}

    <section class="card">
      <h2>Transcript</h2>
      <div class="chat" style="max-height:none">
        ${r.transcript.map((t) => `
          <div class="bubble ${t.speaker === "agent" ? "agent" : "customer"}${t.kind && t.kind !== "kyc" ? ` kind-${esc(t.kind)}` : ""}">
            <div class="meta">${t.speaker === "agent" ? "Astra" : "Customer"} · ${esc(t.lang)} · ${esc(fmtTime(t.at))}${t.confidence ? ` · conf ${esc(t.confidence)}` : ""}${KIND_TAG[t.kind] ? ` · <span class="kind-tag">${KIND_TAG[t.kind]}</span>` : ""}</div>
            <div>${esc(t.text)}</div>
            ${t.english && t.english !== t.text ? `<div class="${t.speaker === "agent" ? "en" : "note"}">${t.speaker === "agent" ? "EN: " : "→ "}${esc(t.english)}</div>` : ""}
          </div>`).join("")}
      </div>
    </section>
    <p class="foot">${esc(r.disclaimer)}</p>`;
}

async function load(root, id) {
  const r = await api(`/calls/${encodeURIComponent(id)}`);
  document.title = `Call Record · ${r.customer.name}`;
  root.innerHTML = render(r);
  const btn = document.getElementById("editCustomer");
  if (btn) btn.addEventListener("click", async () => {
    try {
      const c = await api(`/customers/${encodeURIComponent(r.customer.id)}`);
      openCustomerForm(c, async (saved) => {
        await load(root, id);   // the header shows the customer's current details
        const note = saved.warning ? ` Note: ${esc(saved.warning)}.` : "";
        root.insertAdjacentHTML("afterbegin", `<div class="banner ${note ? "warn" : "info"}">Saved changes to ${esc(saved.name)}.${note} This call's transcript is unchanged.</div>`);
      });
    } catch (e) {
      root.insertAdjacentHTML("afterbegin", `<div class="banner bad">Could not open the customer: ${esc(e.message)}</div>`);
    }
  });
}

(async () => {
  const root = document.getElementById("root");
  const id = param("id");
  try {
    const me = await staffNav();
    canEdit = (me?.permissions || []).includes("upload");
    await load(root, id);
  } catch (e) {
    root.innerHTML = `<div class="banner bad">Could not load call record: ${esc(e.message)}</div><a class="btn" href="/">Back to dashboard</a>`;
  }
})();
