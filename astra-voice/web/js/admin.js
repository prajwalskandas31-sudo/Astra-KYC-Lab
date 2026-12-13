import { api, esc, fmtTime, foldedNotes, staffNav, LANG_LABEL, loadConfig, param, SSO_LOGOS } from "./common.js";

const $ = (id) => document.getElementById(id);
const msg = (html, kind = "info") => { $("msg").innerHTML = html ? `<div class="banner ${kind}">${html}</div>` : ""; };
const can = (p) => me.permissions.includes(p);
let me, roles = [], orgList = [], featureList = [];

// ------------------------------------------------------------------ my profile + sign-in options
const PF = ["full_name", "email", "phone", "title"];
let pf = null;

function pfShow(d) {
  pf = d;
  PF.forEach((k) => { $(`pf_${k}`).value = d.profile[k] || ""; $(`pf_${k}`).placeholder = "Not added yet"; });
  const row = (k, v) => `<dt>${k}</dt><dd>${v}</dd>`;
  $("pfFrozen").innerHTML = row("Username", `<strong>${esc(d.username)}</strong>`)
    + row("Role", esc(d.role_label))
    + row("Organisation", d.org ? esc(d.org) : d.role === "admin" ? "Platform (all organisations)" : "Platform")
    + row("Sign-in email", d.sign_in_emails.length ? d.sign_in_emails.map(esc).join("<br>") : `<span class="sub">none connected</span>`)
    + row("Member since", esc(fmtTime(d.created_at)))
    + row("Last sign-in", d.last_login ? esc(fmtTime(d.last_login)) : "—");
}

function pfEditing(on) {
  PF.forEach((k) => { $(`pf_${k}`).readOnly = !on; });
  $("pfForm").classList.toggle("editing", on);
  $("pfActs").hidden = !on;
  $("pfEdit").hidden = on;
  $("pfMsg").textContent = "";
  if (on) {
    PF.forEach((k) => { if (!$(`pf_${k}`).value) $(`pf_${k}`).placeholder = { full_name: "e.g. Priya Sharma", email: "you@company.in", phone: "+91 98xxx xxxxx", title: "e.g. KYC operations lead" }[k]; });
    $("pf_full_name").focus();
  } else pfShow(pf);
}

$("pfEdit").addEventListener("click", () => pfEditing(true));
$("pfCancel").addEventListener("click", () => pfEditing(false));
$("pfTour").addEventListener("click", () => window.astraTour?.start());
$("pfSave").addEventListener("click", async () => {
  $("pfSave").disabled = true;
  try {
    const body = Object.fromEntries(PF.map((k) => [k, $(`pf_${k}`).value]));
    pfShow(await api("/me/profile", { method: "PUT", body }));
    pfEditing(false);
    msg("Profile saved.");
    const strong = document.querySelector(".who-am-i strong");
    if (strong && pf.profile.full_name) strong.textContent = pf.profile.full_name;
  } catch (e) {
    $("pfMsg").textContent = e.message;
  } finally { $("pfSave").disabled = false; }
});

// ------------------------------------------------------------------ cards fold away; My profile stays open
function foldCards() {
  document.querySelectorAll("main > section.card").forEach((card) => {
    if (card.id === "profile" || card.hidden || card.dataset.folded) return;
    card.dataset.folded = "1";
    const h2 = card.querySelector("h2");
    const head = h2.closest(".toolbar") || h2;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "fold-btn";
    btn.setAttribute("aria-expanded", "false");
    btn.innerHTML = `<span class="chev" aria-hidden="true">▸</span>`;
    h2.prepend(btn);
    h2.classList.add("fold-head");
    card.classList.add("foldable", "folded");
    const toggle = (on = card.classList.contains("folded")) => {
      card.classList.toggle("folded", !on);
      btn.setAttribute("aria-expanded", String(on));
    };
    card._toggle = toggle;
    h2.addEventListener("click", () => toggle());
    btn.setAttribute("aria-label", `Show or hide ${h2.textContent.trim()}`);
    void head;
  });
}

function openSection() {
  const want = (location.hash || "").slice(1);
  if (!want || want === "profile") {
    if (want === "profile") $("profile").scrollIntoView({ block: "start", behavior: "smooth" });
    return;
  }
  const cards = [...document.querySelectorAll(`main > section.card[data-section="${CSS.escape(want)}"]`)].filter((c) => !c.hidden);
  cards.forEach((c) => c._toggle?.(true));
  cards[0]?.scrollIntoView({ block: "start", behavior: "smooth" });
}
window.addEventListener("hashchange", openSection);

async function profile() {
  pfShow(await api("/me/profile"));
  const r = await api("/auth/identities");
  const linked = new Set(r.linked.map((i) => i.provider));
  $("identities").innerHTML = r.linked.length ? `<ul style="margin:0 0 10px;padding-left:18px">${r.linked.map((i) => `<li>
      <strong>${esc(i.name)}</strong>${i.email ? ` (${esc(i.email)})` : ""} · connected ${esc(fmtTime(i.created_at))}
      ${i.last_used ? ` · last used ${esc(fmtTime(i.last_used))}` : ""}
      <button class="btn small" data-unlink="${esc(i.id)}">Disconnect</button></li>`).join("")}</ul>`
    : `<p class="sub" style="margin:0 0 10px">No sign-in accounts connected yet.</p>`;
  const open = r.providers.filter((p) => !linked.has(p.id));
  $("connect").innerHTML = open.map((p) => `<button class="sso-btn" data-link="${esc(p.id)}">${SSO_LOGOS[p.id] || ""}Connect ${esc(p.name)}</button>`).join("")
    || (r.providers.length ? "" : `<p class="foot" style="margin:0">Google / Microsoft / GitHub sign-in is not set up on this server (see <code>.env.example</code>).</p>`);
}

// ------------------------------------------------------------------ organisations
const featureBoxes = (have, name) => featureList.map((f) => `<label class="feat"><input type="checkbox" name="${name}" value="${esc(f.id)}" ${have.includes(f.id) ? "checked" : ""}>${esc(f.label)}</label>`).join("");

async function orgs() {
  const r = await api("/orgs");
  featureList = r.features;
  orgList = r.orgs;
  $("orgFeatures").innerHTML = featureBoxes(featureList.map((f) => f.id), "nf");
  $("orgs").innerHTML = orgList.length ? orgList.map((o) => `<tr data-org="${esc(o.id)}">
    <td><strong>${esc(o.name)}</strong>${o.active ? "" : ` <span class="tag">switched off</span>`}</td>
    <td>${featureBoxes(o.features, `f-${o.id}`)}</td>
    <td>${o.admins.length ? o.admins.map(esc).join(", ") : `<span class="sub">none yet: invite one</span>`}</td>
    <td class="num">${o.members}</td><td class="num">${o.customers}</td>
    <td style="text-align:right;white-space:nowrap"><button class="btn small" data-org-invite="${esc(o.id)}">Invite admin</button>
      <button class="btn small ${o.active ? "danger" : ""}" data-org-active="${esc(o.id)}" data-on="${o.active}">${o.active ? "Switch off" : "Switch on"}</button></td></tr>`).join("")
    : `<tr><td colspan="6" class="empty">No organisations yet. Everyone is platform staff.</td></tr>`;
  fillOrgSelects();
}

function fillOrgSelects() {
  const platform = !me.org_id;
  for (const id of ["invOrg", "no"]) {
    const sel = $(id);
    sel.hidden = !platform || !orgList.length;
    sel.innerHTML = `<option value="">Platform (no organisation)</option>` + orgList.filter((o) => o.active).map((o) => `<option value="${esc(o.id)}">${esc(o.name)}</option>`).join("");
  }
  syncOrgChoice();
}

// org_admin needs an organisation; platform admin must not have one
function syncOrgChoice() {
  const role = document.querySelector('input[name="role"]:checked')?.value;
  const sel = $("invOrg");
  if (sel.hidden) return;
  [...sel.options].forEach((o) => { o.disabled = (role === "org_admin" && !o.value) || (role === "admin" && !!o.value); });
  if (sel.selectedOptions[0]?.disabled) sel.value = [...sel.options].find((o) => !o.disabled)?.value ?? "";
}

// ------------------------------------------------------------------ invites + team
function renderRoles() {
  const start = roles.some((r) => r.id === "agent") ? "agent" : roles[0]?.id;
  $("rolePick").innerHTML = roles.map((r) => `<label><span><input type="radio" name="role" value="${esc(r.id)}" ${r.id === start ? "checked" : ""}><strong>${esc(r.label)}</strong></span><small>${esc(r.about)}</small></label>`).join("");
  $("nr").innerHTML = roles.map((r) => `<option value="${esc(r.id)}" ${r.id === start ? "selected" : ""}>${esc(r.label)}</option>`).join("");
}

async function invites() {
  const list = await api("/invites");
  const label = { pending: "Waiting", used: "Joined", expired: "Expired", revoked: "Withdrawn" };
  $("invites").innerHTML = list.length ? list.map((i) => `<tr>
    <td>${esc(i.note || "—")}</td><td>${esc(i.role_label)}</td><td>${esc(i.org || "Platform")}</td>
    <td>${esc(label[i.state] || i.state)}${i.used_by ? ` as <strong>${esc(i.used_by)}</strong>` : ""}</td>
    <td>${esc(fmtTime(i.expires_at))}</td><td>${esc(i.created_by)}</td>
    <td style="text-align:right">${i.state === "pending" ? `<button class="btn small" data-revoke="${esc(i.id)}">Withdraw</button>` : ""}</td></tr>`).join("")
    : `<tr><td colspan="7" class="empty">No invites yet.</td></tr>`;
}

async function users() {
  const list = await api("/users");
  $("users").innerHTML = list.map((u) => `<tr>
    <td><strong>${esc(u.full_name || u.username)}</strong>${u.full_name ? `<div class="sub">@${esc(u.username)}</div>` : ""}</td>
    <td><select data-role="${esc(u.id)}" aria-label="Role of ${esc(u.username)}">${roles.filter((r) => u.org_id ? !r.platform_only : !r.org_only)
      .map((r) => `<option value="${esc(r.id)}" ${r.id === u.role ? "selected" : ""}>${esc(r.label)}</option>`).join("")}</select></td>
    <td>${esc(u.org || "Platform")}</td>
    <td>${u.active ? "Yes" : "No"}</td><td>${esc(fmtTime(u.last_login))}</td>
    <td style="text-align:right">${u.username === me.username ? "" :
      `<button class="btn small" data-toggle="${esc(u.id)}" data-active="${u.active}">${u.active ? "Deactivate" : "Activate"}</button>`}</td></tr>`).join("");
}

// ------------------------------------------------------------------ the rest of the admin page
async function callbacks() {
  const list = await api("/callbacks");
  const why = { missed_call: "Missed call from customer", customer_request: "Customer asked to call later", no_answer: "No answer", dial_failed: "Dial failed (phone provider down)", staff: "Staff" };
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
  $("anchors").innerHTML = (a.valid ? `<p>✅ ${a.entries} anchored calls; chain and signatures verify.${a.path ? ` Log: <code>${esc(a.path)}</code>` : ""}</p>`
    : `<div class="banner bad">${a.broken_at != null ? `Anchor log broken at entry ${esc(a.broken_at)}: ` : ""}${esc(a.reason)}</div>`)
    + foldedNotes(a.warnings.map((w) => `<li class="warn">${esc(w)}</li>`));
}

async function languages() {
  const r = await api("/language-review");
  $("langStatus").innerHTML = `<ul>${Object.entries(r.status).map(([l, s]) => `<li><strong>${esc(LANG_LABEL[l] || l)}</strong>: ${esc(s)}</li>`).join("")}</ul>`;
  $("lines").innerHTML = r.lines.filter((x) => x.lang !== "en").map((x) => `<tr class="${x.safety ? "safety" : ""}">
    <td>${esc(x.key)}${x.safety ? ` <span class="tag">safety</span>` : ""}</td><td>${esc(x.lang)}</td><td>${esc(x.native)}</td><td class="sub">${esc(x.english)}</td></tr>`).join("");
}

function eventQuery() {
  const p = new URLSearchParams();
  if ($("evQ").value.trim()) p.set("q", $("evQ").value.trim());
  if ($("evUser").value.trim()) p.set("user", $("evUser").value.trim());
  if ($("evKind").value) p.set("action", $("evKind").value);
  p.set("days", $("evDays").value);
  return p.toString();
}

function changesCell(ch) {
  if (!ch) return "";
  return `<ul class="ev-changes">${Object.entries(ch).map(([k, [a, b]]) =>
    `<li><b>${esc(k.replace(/_/g, " "))}</b>: <s>${esc(a === "" || a == null ? "empty" : a)}</s> → ${esc(b === "" || b == null ? "empty" : b)}</li>`).join("")}</ul>`;
}

async function events() {
  const q = eventQuery();
  $("evCsv").href = `/api/admin/events.csv?${q}`;
  const list = await api(`/admin/events?${q}&limit=500`);
  $("events").innerHTML = list.length ? list.map((e) => `<tr><td class="num" style="white-space:nowrap">${esc(fmtTime(e.at, { seconds: true }))}</td><td>${esc(e.user)}</td>
    <td><code>${esc(e.action)}</code></td><td class="sub" style="overflow-wrap:anywhere">${esc(e.target || "")}</td>
    <td class="sub">${esc(e.detail || "")}${changesCell(e.changes)}</td></tr>`).join("")
    : `<tr><td colspan="5" class="empty">Nothing matches.</td></tr>`;
}
let evTimer = null;
for (const id of ["evQ", "evUser"]) document.getElementById(id)?.addEventListener("input", () => { clearTimeout(evTimer); evTimer = setTimeout(events, 300); });
for (const id of ["evKind", "evDays"]) document.getElementById(id)?.addEventListener("change", events);

// ------------------------------------------------------------------ actions
document.body.addEventListener("click", async (e) => {
  const t = e.target.closest("button");
  if (!t) return;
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
    } else if (t.dataset.link) {
      const r = await api(`/auth/sso/${encodeURIComponent(t.dataset.link)}/link`, { method: "POST" });
      location.href = r.url;
    } else if (t.dataset.unlink) {
      await api(`/auth/identities/${t.dataset.unlink}`, { method: "DELETE" });
      msg("Disconnected.");
      profile();
    } else if (t.dataset.revoke) {
      await api(`/invites/${t.dataset.revoke}`, { method: "DELETE" });
      invites();
    } else if (t.dataset.orgActive) {
      await api(`/orgs/${t.dataset.orgActive}`, { method: "PATCH", body: { active: t.dataset.on !== "true" } });
      msg(t.dataset.on === "true" ? "Organisation switched off: its people can no longer sign in." : "Organisation switched on.");
      orgs();
    } else if (t.dataset.orgInvite) {
      const radio = document.querySelector('input[name="role"][value="org_admin"]');
      if (radio) radio.checked = true;
      $("invOrg").value = t.dataset.orgInvite;
      syncOrgChoice();
      $("invNote").focus();
      $("invite").scrollIntoView({ behavior: "smooth", block: "center" });
    } else if (t.id === "copyLink") {
      await navigator.clipboard.writeText($("linkText").value);
      t.textContent = "Copied";
    }
  } catch (err) { msg(esc(err.message), "bad"); }
});

document.body.addEventListener("change", async (e) => {
  const el = e.target;
  if (el.name === "role") return syncOrgChoice();
  if (el.dataset.role) {
    try { await api(`/users/${el.dataset.role}`, { method: "PATCH", body: { role: el.value } }); msg("Role updated. That user must log in again."); }
    catch (err) { msg(esc(err.message), "bad"); users(); }
    return;
  }
  const row = el.closest("tr[data-org]");
  if (row && el.type === "checkbox") {
    const features = [...row.querySelectorAll('input[type="checkbox"]:checked')].map((x) => x.value);
    try { await api(`/orgs/${row.dataset.org}`, { method: "PATCH", body: { features } }); msg("Features updated. They apply to that organisation straight away."); }
    catch (err) { msg(esc(err.message), "bad"); orgs(); }
  }
});

$("invite").addEventListener("submit", async (e) => {
  e.preventDefault();
  const role = document.querySelector('input[name="role"]:checked')?.value;
  try {
    const r = await api("/invites", { method: "POST", body: {
      role, org_id: $("invOrg").hidden ? null : ($("invOrg").value || null),
      note: $("invNote").value, days: Number($("invDays").value) } });
    const url = `${location.origin}${r.path}`;
    $("inviteLink").innerHTML = `<div class="banner info">Invite for <strong>${esc(r.role_label)}</strong>${r.org ? ` in <strong>${esc(r.org)}</strong>` : ""}, valid until ${esc(fmtTime(r.expires_at))}. Send this link; it works once and is shown only now.
      <div class="link-box"><input id="linkText" readonly value="${esc(url)}" aria-label="Invite link"><button type="button" class="btn small primary" id="copyLink">Copy</button></div></div>`;
    $("invNote").value = "";
    invites();
  } catch (err) { msg(esc(err.message), "bad"); }
});

$("newOrg").addEventListener("submit", async (e) => {
  e.preventDefault();
  const features = [...document.querySelectorAll('input[name="nf"]:checked')].map((x) => x.value);
  try {
    await api("/orgs", { method: "POST", body: { name: $("orgName").value, features } });
    $("orgName").value = "";
    msg("Organisation added. Now invite its admin.");
    orgs();
  } catch (err) { msg(esc(err.message), "bad"); }
});

$("newUser").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    await api("/users", { method: "POST", body: { username: $("nu").value, password: $("np").value, role: $("nr").value,
      org_id: $("no").hidden ? null : ($("no").value || null) } });
    e.target.reset();
    msg("User added.");
    users();
  } catch (err) { msg(esc(err.message), "bad"); }
});

(async () => {
  me = await staffNav();
  document.querySelectorAll("[data-perm]").forEach((el) => { el.hidden = !can(el.dataset.perm); });
  const adminish = can("audit") || can("team");
  $("title").textContent = adminish ? (me.org ? `${me.org} · Admin` : "Admin") : "My profile";
  if (param("sso_error")) msg(esc(param("sso_error")), "bad");
  else if (param("linked")) msg("Connected. You can now sign in with it.");
  foldCards();
  openSection();
  const jobs = [profile(), languages()];
  if (can("admin")) {
    const cfg = await loadConfig();
    $("retention").textContent = `Call records are kept for ${cfg.retention_days} days, then deleted.`;
    jobs.push(api("/system/warnings").then((w) => {
      $("warnings").innerHTML = w.warnings.length
        ? `<p class="sub" style="margin:0 0 8px">Astra works with these; fixing them makes it stronger. Most are set on the <a href="/secrets.html">Secrets</a> screen or in the server's settings.</p>`
          + foldedNotes(w.warnings.map((x) => `<li class="warn">${esc(x)}</li>`))
        : `<p>✅ No configuration warnings.</p>`;
      const h = document.querySelector("#warnCard h2");
      if (w.warnings.length && h && !h.querySelector(".tag")) h.insertAdjacentHTML("beforeend", ` <span class="tag warn-tag">${w.warnings.length}</span>`);
    }));
  }
  if (can("customers")) jobs.push(callbacks());
  if (can("audit")) jobs.push(anchorsBox(), events());
  if (can("team")) {
    roles = await api("/roles");
    renderRoles();
    jobs.push(users(), invites());
    if (can("orgs")) jobs.push(orgs()); else fillOrgSelects();
  }
  await Promise.allSettled(jobs);
  openSection();
})();
