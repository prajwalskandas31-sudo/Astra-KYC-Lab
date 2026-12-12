import { api, esc, fmtTime, pill, staffNav } from "./common.js";

const $ = (id) => document.getElementById(id);
let me = null;
let orgId = null;
let data = null;
const STATUS_PILL = { pending: "Pending", assigned: "Completed", rejected: "Refused", cancelled: "No answer" };

function flash(html, kind = "info") {
  $("msg").innerHTML = html ? `<div class="banner ${kind}">${html}</div>` : "";
  if (html && kind === "info") setTimeout(() => { $("msg").innerHTML = ""; }, 7000);
}
const field = (id, label, value, attrs = "") =>
  `<label class="org-field"><span>${label}</span><input id="${id}" value="${esc(value)}" ${attrs}></label>`;
const statusTag = (r) => `<span class="${pill(STATUS_PILL[r.status] || r.status).match(/class="([^"]+)"/)[1]}">${esc(r.status)}</span>`;

function render(d) {
  data = d;
  const p = d.profile;
  const [hs, he] = (d.call_hours || d.platform_hours).split("-");
  const [ps, pe] = d.platform_hours.split("-");
  const pending = d.requests.find((r) => r.status === "pending");
  const numberState = d.own_phone_account
    ? `Your organisation uses its own phone account (Secrets screen), so calls come from <strong>${esc(d.number_in_use || "its own number")}</strong>.`
    : d.calling_number
      ? `<strong>${esc(d.calling_number)}</strong> is yours alone. Every call to your customers comes from this number, and no other organisation can use it. Customers who call it back reach only your organisation.`
      : d.phone_ready
        ? `Calls currently come from the platform's shared number <strong>${esc(d.number_in_use)}</strong>. Ask for a number of your own below.`
        : "Phone calls are not set up yet. Ask for a number below, or add your own Twilio account on the Secrets screen.";
  $("body").innerHTML = `
    <section class="card org-card">
      <div class="toolbar"><h2 style="margin:0">Details</h2><span class="spacer"></span>
        <button class="btn primary small" id="saveProfile" type="button">Save details</button></div>
      <div class="org-grid">
        ${field("o_name", "Organisation name", d.name, 'maxlength="80"')}
        ${field("o_spoken", "Name Astra says on calls", p.spoken_name, `maxlength="60" placeholder="${esc(d.default_spoken_name)}"`)}
        ${field("o_cname", "Contact person", p.contact_name, 'maxlength="80"')}
        ${field("o_cemail", "Contact email", p.contact_email, 'type="email" maxlength="120"')}
        ${field("o_cphone", "Contact phone", p.contact_phone, 'maxlength="40"')}
        ${field("o_web", "Website", p.website, 'maxlength="200" placeholder="https://"')}
        <label class="org-field wide"><span>Address</span><textarea id="o_addr" rows="2" maxlength="300">${esc(p.address)}</textarea></label>
      </div>
      <p class="sub">“Name Astra says on calls” is used in the greeting and the SMS code, e.g. “Hello, this is Astra calling from ${esc(p.spoken_name || d.default_spoken_name)}”.</p>
    </section>

    <section class="card org-card">
      <div class="toolbar"><h2 style="margin:0">Calling hours</h2><span class="spacer"></span>
        <span class="${d.open_now ? "pill Completed" : "pill Pending"}">${d.open_now ? "Open now" : "Closed now"}</span>
        <button class="btn primary small" id="saveHours" type="button">Save hours</button></div>
      <div class="org-hours">
        <label class="org-field"><span>From</span><input type="time" id="h_start" value="${esc(hs)}" min="${esc(ps)}" max="${esc(pe)}" step="900"></label>
        <label class="org-field"><span>Hard stop at</span><input type="time" id="h_end" value="${esc(he)}" min="${esc(ps)}" max="${esc(pe)}" step="900"></label>
        <button class="btn small" id="resetHours" type="button" title="Use the platform's hours">Use ${esc(d.platform_hours.replace("-", "–"))}</button>
      </div>
      <p class="sub">India time (IST). Calls go out only inside these hours, which must stay within the platform's ${esc(d.platform_hours.replace("-", "–"))}.
        At the stop time nothing more is dialled: queued calls move to the next morning, no call starts in the last two minutes, and a call still running is ended by the phone network at the stop.</p>
    </section>

    <section class="card org-card">
      <div class="toolbar"><h2 style="margin:0">Calling number</h2></div>
      <p>${numberState}</p>
      ${d.own_phone_account ? "" : pending
        ? `<div class="banner info">Request sent ${esc(fmtTime(pending.created_at))} for a ${esc(pending.kind_label.toLowerCase())}${pending.area ? ` in ${esc(pending.area)}` : ""}. A platform admin buys the number and assigns it; you will see it here.
            <button class="btn small" data-cancel="${esc(pending.id)}" type="button" style="margin-left:8px">Cancel request</button></div>`
        : `<div class="org-request">
            <label class="org-field"><span>Kind of number</span><select id="n_kind" class="select-sm">${d.number_kinds.map((k) => `<option value="${esc(k.id)}">${esc(k.label)}</option>`).join("")}</select></label>
            <label class="org-field"><span>City or STD code</span><input id="n_area" maxlength="80" placeholder="e.g. Bengaluru (080)"></label>
            <label class="org-field wide"><span>Note for the platform team</span><input id="n_note" maxlength="300" placeholder="Anything they should know"></label>
            <button class="btn primary small" id="askNumber" type="button">${d.calling_number ? "Ask for a different number" : "Request my own number"}</button>
          </div>
          <p class="sub">Numbers in India need the business's KYC documents with the phone provider; the platform team will contact you if they need them.</p>`}
      ${d.requests.length ? `<h3 class="org-h3">Requests</h3><div class="table-wrap"><table><thead><tr><th>Asked</th><th>For</th><th>Status</th><th>Number</th></tr></thead><tbody>
        ${d.requests.map((r) => `<tr><td>${esc(fmtTime(r.created_at))}<div class="sub">${esc(r.requested_by)}</div></td>
          <td>${esc(r.kind_label)}${r.area ? ` · ${esc(r.area)}` : ""}${r.note ? `<div class="sub">${esc(r.note)}</div>` : ""}</td>
          <td>${statusTag(r)}${r.reason ? `<div class="sub">${esc(r.reason)}</div>` : ""}</td><td class="num">${esc(r.number || "—")}</td></tr>`).join("")}
        </tbody></table></div>` : ""}
    </section>`;
}

function renderAllRequests(list) {
  // platform admins: every organisation's number requests, to assign or reject
  const open = list.filter((r) => r.status === "pending");
  $("requestsAll").innerHTML = `<section class="card org-card">
    <div class="toolbar"><h2 style="margin:0">Number requests</h2><span class="spacer"></span><span class="sub">${open.length} waiting</span></div>
    <p class="sub">Buy the number on the platform's Twilio account (Phone Numbers › Buy a number; Indian numbers need the organisation's regulatory bundle), point its voice webhook at <code>/api/telephony/twilio/inbound?key=…</code>, then enter it here.</p>
    ${list.length ? `<div class="table-wrap"><table><thead><tr><th>Organisation</th><th>For</th><th>Status</th><th class="act">Assign</th></tr></thead><tbody>
      ${list.map((r) => `<tr><td><strong>${esc(r.org)}</strong><div class="sub">${esc(r.requested_by)} · ${esc(fmtTime(r.created_at))}</div></td>
        <td>${esc(r.kind_label)}${r.area ? ` · ${esc(r.area)}` : ""}${r.note ? `<div class="sub">${esc(r.note)}</div>` : ""}</td>
        <td>${statusTag(r)}${r.number ? `<div class="num sub">${esc(r.number)}</div>` : ""}${r.reason ? `<div class="sub">${esc(r.reason)}</div>` : ""}</td>
        <td class="act">${r.status === "pending" ? `<div class="act-row"><input class="select-sm" data-num="${esc(r.id)}" placeholder="+91…" size="15">
          <button class="btn small primary" data-assign="${esc(r.id)}" type="button">Assign</button>
          <button class="btn small" data-reject="${esc(r.id)}" type="button">Reject</button></div>` : ""}</td></tr>`).join("")}
      </tbody></table></div>` : `<p class="sub">No requests yet.</p>`}
  </section>`;
}

async function load() {
  if (!me.org_id && !orgId) {
    const all = await api("/org");
    renderAllRequests(all.requests);
    $("scopeWrap").hidden = false;
    $("scope").innerHTML = `<option value="">Choose…</option>` + all.orgs.map((o) => `<option value="${esc(o.id)}">${esc(o.name)}</option>`).join("");
    $("body").innerHTML = all.orgs.length ? `<p class="sub">Choose an organisation to see its details, hours and number.</p>` : `<p class="sub">No organisations yet.</p>`;
    return;
  }
  render(await api(`/org${orgId ? `?org_id=${encodeURIComponent(orgId)}` : ""}`));
}

async function saveProfile(hoursOverride) {
  const v = (id) => $(id).value.trim();
  const p = data.profile;
  const body = {
    org_id: orgId, name: $("o_name") ? v("o_name") : data.name,
    spoken_name: $("o_spoken") ? v("o_spoken") : p.spoken_name, contact_name: $("o_cname") ? v("o_cname") : p.contact_name,
    contact_email: $("o_cemail") ? v("o_cemail") : p.contact_email, contact_phone: $("o_cphone") ? v("o_cphone") : p.contact_phone,
    website: $("o_web") ? v("o_web") : p.website, address: $("o_addr") ? v("o_addr") : p.address,
    call_hours: hoursOverride ?? data.call_hours,
  };
  render(await api("/org", { method: "PUT", body }));
}

$("body").addEventListener("click", async (e) => {
  const t = e.target;
  try {
    if (t.id === "saveProfile") { await saveProfile(); flash("Details saved."); }
    if (t.id === "saveHours") {
      const h = `${$("h_start").value}-${$("h_end").value}`;
      await saveProfile(h === data.platform_hours ? "" : h);
      flash(`Calls now go out between ${esc(data.hours.replace("-", " and "))} IST.`);
    }
    if (t.id === "resetHours") { await saveProfile(""); flash(`Back to the platform's hours (${esc(data.hours)}).`); }
    if (t.id === "askNumber") {
      render(await api("/org/number-requests", { method: "POST", body: { org_id: orgId, kind: $("n_kind").value, area: $("n_area").value, note: $("n_note").value } }));
      flash("Request sent to the platform team.");
    }
    if (t.dataset.cancel) { render(await api(`/org/number-requests/${encodeURIComponent(t.dataset.cancel)}/cancel`, { method: "POST" })); flash("Request cancelled."); }
  } catch (err) { flash(esc(err.message), "bad"); }
});

$("requestsAll").addEventListener("click", async (e) => {
  const t = e.target;
  try {
    if (t.dataset.assign) {
      const num = document.querySelector(`input[data-num="${CSS.escape(t.dataset.assign)}"]`).value;
      const r = await api(`/number-requests/${encodeURIComponent(t.dataset.assign)}/assign`, { method: "POST", body: { number: num } });
      flash(`${esc(r.number)} is now ${esc(r.org)}'s calling number.`);
    }
    if (t.dataset.reject) {
      const reason = prompt("Reason (shown to the organisation):") ?? null;
      if (reason === null) return;
      await api(`/number-requests/${encodeURIComponent(t.dataset.reject)}/reject`, { method: "POST", body: { reason } });
      flash("Request rejected.");
    }
    const all = await api("/org");
    renderAllRequests(all.requests);
    if (orgId) render(await api(`/org?org_id=${encodeURIComponent(orgId)}`));
  } catch (err) { flash(esc(err.message), "bad"); }
});

$("scope").addEventListener("change", async () => {
  orgId = $("scope").value || null;
  if (!orgId) return load();
  render(await api(`/org?org_id=${encodeURIComponent(orgId)}`));
});

(async () => {
  me = await staffNav();
  try { await load(); } catch (err) { flash(esc(err.message), "bad"); }
})();
