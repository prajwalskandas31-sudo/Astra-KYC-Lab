// Org chart: each organisation with its people grouped by role. Platform admins add, rename, switch off and
// delete organisations, and move people between them; organisation admins manage their own team.
import { api, esc, fmtTime, staffNav } from "./common.js";

const $ = (id) => document.getElementById(id);
let me, data, open = new Set(JSON.parse(sessionStorage.getItem("astra.chart.open") || "[]"));

function flash(html, kind = "info") {
  $("msg").innerHTML = html ? `<div class="banner ${kind}">${html}</div>` : "";
  if (html && kind === "info") setTimeout(() => { $("msg").innerHTML = ""; }, 6000);
}
const save = () => sessionStorage.setItem("astra.chart.open", JSON.stringify([...open]));
const initials = (p) => ((p.name || p.username).split(/\s+/).map((w) => w[0]).join("").slice(0, 2) || "?").toUpperCase();

function personChip(p, orgId) {
  return `<div class="person ${p.active ? "" : "off"} ${p.me ? "me" : ""}" data-person="${esc(p.id)}" data-org="${esc(orgId || "")}">
    <span class="avatar-s">${esc(initials(p))}</span>
    <span class="p-name"><b>${esc(p.name || p.username)}</b><small>${p.name ? `@${esc(p.username)}` : ""}${p.title ? `${p.name ? " · " : ""}${esc(p.title)}` : ""}${p.active ? "" : " · switched off"}${p.me ? " · you" : ""}</small></span>
    ${p.me ? "" : `<button class="btn small icon" data-edit-person="${esc(p.id)}" type="button" aria-label="Change ${esc(p.username)}" title="Change role, move or remove">⋯</button>`}
  </div>`;
}

function roleColumns(unit, orgId) {
  return `<div class="role-cols">${unit.roles.map((r) => `<div class="role-col">
      <div class="role-h">${esc(r.label)} <span class="sub">${r.people.length}</span></div>
      ${r.people.map((p) => personChip(p, orgId)).join("") || `<div class="sub empty-role">No one</div>`}
    </div>`).join("")}</div>`;
}

function count(unit) { return unit.roles.reduce((n, r) => n + r.people.length, 0); }

function matches(unit, q) {
  if (!q) return true;
  return unit.name.toLowerCase().includes(q) || unit.roles.some((r) => r.people.some((p) => `${p.username} ${p.name} ${p.title}`.toLowerCase().includes(q)));
}

function render() {
  const q = $("q").value.trim().toLowerCase();
  const units = [];
  if (data.platform && matches(data.platform, q)) {
    units.push(`<section class="org-node platform ${open.has("platform") || q ? "open" : ""}" data-unit="platform">
      <button class="org-head" type="button" data-toggle="platform" aria-expanded="${open.has("platform") || !!q}">
        <span class="chev" aria-hidden="true">▸</span><span class="org-ic">◆</span>
        <span class="org-title"><b>${esc(data.platform.name)}</b><small>${count(data.platform)} people · runs every organisation</small></span></button>
      <div class="org-body">${roleColumns(data.platform, null)}
        <div class="act-row"><span class="spacer"></span><a class="btn small" href="/admin.html#team">+ Invite platform staff</a></div></div>
    </section>`);
  }
  for (const o of data.orgs.filter((o) => matches({ ...o }, q))) {
    const isOpen = open.has(o.id) || !!q || data.orgs.length === 1;
    units.push(`<section class="org-node ${o.active ? "" : "off"} ${isOpen ? "open" : ""}" data-unit="${esc(o.id)}">
      <button class="org-head" type="button" data-toggle="${esc(o.id)}" aria-expanded="${isOpen}">
        <span class="chev" aria-hidden="true">▸</span><span class="org-ic">${esc(o.name[0] || "?")}</span>
        <span class="org-title"><b>${esc(o.name)}</b><small>${count(o)} people · ${o.customers} customers${o.calling_number ? ` · calls from ${esc(o.calling_number)}` : ""}${o.active ? "" : " · switched off"}</small></span></button>
      <div class="org-body">${roleColumns(o, o.id)}
        <div class="act-row"><span class="spacer"></span>
          <a class="btn small" href="/admin.html#team">+ Invite people</a>
          ${data.can_edit_orgs ? `<button class="btn small" data-rename="${esc(o.id)}" type="button">Rename</button>
          <button class="btn small" data-active="${esc(o.id)}" type="button">${o.active ? "Switch off" : "Switch on"}</button>
          <button class="btn small danger" data-del-org="${esc(o.id)}" type="button">Delete</button>` : ""}</div></div>
    </section>`);
  }
  $("chart").innerHTML = units.join("") || `<p class="empty">${q ? "No match." : "No organisations yet."}</p>`;
}

async function load() {
  data = await api("/org-chart");
  $("addOrg").hidden = !data.can_edit_orgs;
  render();
}

function person(id) {
  for (const unit of [data.platform, ...data.orgs].filter(Boolean)) {
    for (const r of unit.roles) {
      const p = r.people.find((x) => x.id === id);
      if (p) return { p, unit };
    }
  }
  return {};
}

// ------------------------------------------------------------------ dialogs (Save / Cancel)
function dialog(html, onSave) {
  const dlg = $("dlg"), form = $("dlgForm");
  form.innerHTML = `${html}<div class="act-row" style="margin-top:14px"><span class="sub" id="dlgMsg"></span><span class="spacer"></span>
    <button class="btn small" value="cancel" type="button" id="dlgCancel">Cancel</button>
    <button class="btn small primary" value="save" type="submit" id="dlgSave">Save</button></div>`;
  $("dlgCancel").onclick = () => dlg.close();
  form.onsubmit = async (e) => {
    e.preventDefault();
    $("dlgSave").disabled = true;
    try {
      const done = await onSave(new FormData(form));
      dlg.close();
      if (done) flash(done);
      await load();
    } catch (err) {
      $("dlgMsg").textContent = err.message;
    } finally { $("dlgSave").disabled = false; }
  };
  dlg.showModal();
  form.querySelector("input, select")?.focus();
}

function roleOptions(current, orgId) {
  const allowed = orgId ? ["org_admin", "reviewer", "agent", "auditor"] : ["admin", "reviewer", "agent", "auditor"];
  return data.roles.filter((r) => allowed.includes(r.id) && (me.org_id ? r.id !== "admin" : true))
    .map((r) => `<option value="${esc(r.id)}" ${r.id === current ? "selected" : ""}>${esc(r.label)}</option>`).join("");
}

function editPerson(id) {
  const { p, unit } = person(id);
  if (!p) return;
  const orgId = unit === data.platform ? "" : unit.id;
  const canMove = !me.org_id && data.can_edit_orgs;
  const orgSel = canMove ? `<label>Organisation<select name="org" id="pOrg" class="select-sm">
      <option value="" ${orgId ? "" : "selected"}>Platform (no organisation)</option>
      ${data.orgs.map((o) => `<option value="${esc(o.id)}" ${o.id === orgId ? "selected" : ""}>${esc(o.name)}</option>`).join("")}</select></label>` : "";
  dialog(`<h3 style="margin:0 0 4px">${esc(p.name || p.username)}</h3>
    <p class="sub" style="margin:0 0 12px">@${esc(p.username)}${p.last_login ? ` · last signed in ${esc(fmtTime(p.last_login))}` : " · never signed in"}</p>
    <div class="stack">${orgSel}
      <label>Role<select name="role" id="pRole" class="select-sm">${roleOptions(p.role, orgId)}</select></label>
      <label class="chk"><input type="checkbox" name="active" ${p.active ? "checked" : ""}> Account switched on (can sign in)</label>
      <details class="danger-zone"><summary>Remove this account</summary>
        <p class="sub">Their past actions stay in the audit log under @${esc(p.username)}.</p>
        <button class="btn small danger" type="button" id="pDel">Delete @${esc(p.username)}</button></details></div>`,
  async (f) => {
    const body = { role: f.get("role"), active: f.get("active") === "on" };
    if (canMove && f.get("org") !== orgId) body.org_id = f.get("org");
    await api(`/users/${encodeURIComponent(p.id)}`, { method: "PATCH", body });
    return `Saved changes to <strong>@${esc(p.username)}</strong>. They will sign in again.`;
  });
  const sync = () => {
    const o = $("pOrg")?.value ?? orgId;
    $("pRole").innerHTML = roleOptions($("pRole").value === "admin" && o ? "org_admin" : $("pRole").value === "org_admin" && !o ? "agent" : $("pRole").value, o);
  };
  $("pOrg")?.addEventListener("change", sync);
  let armed = false;
  $("pDel").addEventListener("click", async () => {
    if (!armed) { armed = true; $("pDel").textContent = "Click again to delete"; return; }
    try {
      await api(`/users/${encodeURIComponent(p.id)}`, { method: "DELETE" });
      $("dlg").close();
      flash(`Deleted <strong>@${esc(p.username)}</strong>.`);
      load();
    } catch (err) { $("dlgMsg").textContent = err.message; }
  });
}

$("chart").addEventListener("click", async (e) => {
  const t = e.target.closest("button");
  if (!t) return;
  if (t.dataset.toggle) {
    const id = t.dataset.toggle;
    open.has(id) ? open.delete(id) : open.add(id);
    save();
    const node = t.closest(".org-node");
    node.classList.toggle("open");
    t.setAttribute("aria-expanded", String(node.classList.contains("open")));
    return;
  }
  if (t.dataset.editPerson) { editPerson(t.dataset.editPerson); return; }
  const org = data.orgs.find((o) => o.id === (t.dataset.rename || t.dataset.active || t.dataset.delOrg));
  if (!org) return;
  if (t.dataset.rename) {
    dialog(`<h3 style="margin:0 0 12px">Rename organisation</h3>
      <label>Name<input name="name" required minlength="2" maxlength="80" value="${esc(org.name)}"></label>`,
    async (f) => {
      await api(`/orgs/${encodeURIComponent(org.id)}`, { method: "PATCH", body: { name: f.get("name") } });
      return `Renamed to <strong>${esc(f.get("name"))}</strong>.`;
    });
  } else if (t.dataset.active) {
    try {
      await api(`/orgs/${encodeURIComponent(org.id)}`, { method: "PATCH", body: { active: !org.active } });
      flash(`${esc(org.name)} switched ${org.active ? "off" : "on"}.`);
      load();
    } catch (err) { flash(esc(err.message), "bad"); }
  } else if (t.dataset.delOrg) {
    if (t.dataset.armed !== "1") {
      t.dataset.armed = "1";
      t.textContent = "Click again to delete";
      setTimeout(() => { if (t.isConnected) { t.dataset.armed = ""; t.textContent = "Delete"; } }, 5000);
      return;
    }
    try {
      await api(`/orgs/${encodeURIComponent(org.id)}`, { method: "DELETE" });
      flash(`Deleted <strong>${esc(org.name)}</strong> and its accounts.`);
      load();
    } catch (err) { flash(esc(err.message), "bad"); }
  }
});

$("addOrg").addEventListener("click", () => dialog(`<h3 style="margin:0 0 12px">Add organisation</h3>
  <label>Name<input name="name" required minlength="2" maxlength="80" placeholder="e.g. Sahyadri Finance"></label>
  <p class="sub">All features start switched on; change them on the Admin page. Then invite its admin.</p>`,
async (f) => {
  const o = await api("/orgs", { method: "POST", body: { name: f.get("name") } });
  open.add(o.id);
  save();
  return `Added <strong>${esc(o.name)}</strong>. <a href="/admin.html#team">Invite its admin</a>.`;
}));

$("q").addEventListener("input", render);
$("expandAll").addEventListener("click", () => {
  const all = ["platform", ...data.orgs.map((o) => o.id)];
  const allOpen = all.every((id) => open.has(id));
  open = new Set(allOpen ? [] : all);
  save();
  $("expandAll").textContent = allOpen ? "Expand all" : "Collapse all";
  render();
});

(async () => {
  me = await staffNav();
  await load();
})();
