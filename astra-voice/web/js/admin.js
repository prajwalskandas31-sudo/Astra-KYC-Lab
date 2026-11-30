import { api, esc, fmtTime, staffNav, LANG_LABEL, loadConfig } from "./common.js";

const $ = (id) => document.getElementById(id);
const msg = (html, kind = "info") => { $("msg").innerHTML = html ? `<div class="banner ${kind}">${html}</div>` : ""; };
let me;

async function users() {
  const list = await api("/users");
  $("users").innerHTML = list.map((u) => `<tr>
    <td><strong>${esc(u.username)}</strong></td>
    <td><select data-role="${esc(u.id)}">${["agent", "reviewer", "auditor", "admin"].map((r) => `<option ${r === u.role ? "selected" : ""}>${r}</option>`).join("")}</select></td>
    <td>${u.active ? "Yes" : "No"}</td><td>${esc(fmtTime(u.last_login))}</td>
    <td style="text-align:right">${u.username === me.username ? "" :
      `<button class="btn small" data-toggle="${esc(u.id)}" data-active="${u.active}">${u.active ? "Deactivate" : "Activate"}</button>`}</td></tr>`).join("");
}

async function callbacks() {
  const list = await api("/callbacks");
  const why = { missed_call: "Missed call from customer", customer_request: "Customer asked to call later", no_answer: "No answer", staff: "Staff" };
  $("callbacks").innerHTML = list.length ? list.map((c) => `<tr>
    <td><strong>${esc(c.customer)}</strong> <span class="lang">${esc(LANG_LABEL[c.language] || c.language)}</span></td>
    <td>${esc(why[c.source] || c.source)}</td><td>${esc(fmtTime(c.due_at))}</td><td>${esc(c.status)}${c.last_error ? ` <span class="tag">${esc(c.last_error)}</span>` : ""}</td>
    <td class="num">${c.attempts}</td>
    <td style="text-align:right;white-space:nowrap">${c.status === "scheduled" ? `
      <a class="btn small primary" href="/call.html?customer=${encodeURIComponent(c.customer_id)}">Call now</a>
      <button class="btn small" data-cancel="${esc(c.id)}">Cancel</button>` : c.call_id ? `<a href="/record.html?id=${encodeURIComponent(c.call_id)}">Record</a>` : ""}</td></tr>`).join("")
    : `<tr><td colspan="6">No callbacks.</td></tr>`;
}

async function anchorsBox() {
  const a = await api("/admin/anchors");
  $("anchors").innerHTML = (a.valid ? `<p>✅ ${a.entries} anchored calls; chain and signatures verify. Log: <code>${esc(a.path || "")}</code></p>`
    : `<div class="banner bad">Anchor log broken at entry ${esc(a.broken_at)}: ${esc(a.reason)}</div>`)
    + a.warnings.map((w) => `<div class="banner warn">⚠ ${esc(w)}</div>`).join("");
}

async function languages() {
  const r = await api("/language-review");
  $("langStatus").innerHTML = `<ul>${Object.entries(r.status).map(([l, s]) => `<li><strong>${esc(LANG_LABEL[l] || l)}</strong>: ${esc(s)}</li>`).join("")}</ul>`;
  $("lines").innerHTML = r.lines.filter((x) => x.lang !== "en").map((x) => `<tr class="${x.safety ? "safety" : ""}">
    <td>${esc(x.key)}${x.safety ? ` <span class="tag">safety</span>` : ""}</td><td>${esc(x.lang)}</td><td>${esc(x.native)}</td><td class="sub">${esc(x.english)}</td></tr>`).join("");
}

async function events() {
  const list = await api("/admin/events");
  $("events").innerHTML = list.map((e) => `<tr><td>${esc(fmtTime(e.at))}</td><td>${esc(e.user)}</td><td>${esc(e.action)}</td><td>${esc(e.target || "")}</td><td class="sub">${esc(e.detail || "")}</td></tr>`).join("");
}

document.body.addEventListener("click", async (e) => {
  const t = e.target;
  try {
    if (t.dataset.toggle) {
      await api(`/users/${t.dataset.toggle}`, { method: "PATCH", body: { active: t.dataset.active !== "true" } });
      users();
    } else if (t.dataset.cancel) {
      await api(`/callbacks/${t.dataset.cancel}/cancel`, { method: "POST" });
      callbacks();
    } else if (t.id === "purge") {
      const r = await api("/admin/retention/run", { method: "POST" });
      msg(`Retention purge done: ${r.calls_deleted} call(s), ${r.turns_deleted} transcript line(s), ${r.sms_deleted} SMS deleted (older than ${esc(r.cutoff)}).`);
      events();
    }
  } catch (err) { msg(esc(err.message), "bad"); }
});
document.body.addEventListener("change", async (e) => {
  if (!e.target.dataset.role) return;
  try { await api(`/users/${e.target.dataset.role}`, { method: "PATCH", body: { role: e.target.value } }); msg("Role updated. That user must log in again."); }
  catch (err) { msg(esc(err.message), "bad"); users(); }
});
$("newUser").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    await api("/users", { method: "POST", body: { username: $("nu").value, password: $("np").value, role: $("nr").value } });
    e.target.reset();
    msg("User added.");
    users();
  } catch (err) { msg(esc(err.message), "bad"); }
});

(async () => {
  me = await staffNav();
  const isAdmin = me.role === "admin";
  document.querySelectorAll(".admin-only").forEach((el) => { el.hidden = !isAdmin; });
  const cfg = await loadConfig();
  $("retention").textContent = `Call records are kept for ${cfg.retention_days} days, then deleted.`;
  const w = await api("/system/warnings");
  $("warnings").innerHTML = w.warnings.length ? w.warnings.map((x) => `<div class="banner warn">⚠ ${esc(x)}</div>`).join("")
    : `<p>✅ No configuration warnings.</p>`;
  const jobs = [callbacks(), anchorsBox(), languages(), events()];
  if (isAdmin) jobs.push(users());
  await Promise.allSettled(jobs);
})();
