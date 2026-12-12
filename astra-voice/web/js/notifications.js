// Notifications: everyone's inbox; admins and organisation admins also send them (with a live preview)
// and see the history of what was sent and how many have read each one.
import { api, esc, fmtTime, staffNav } from "./common.js";
import { noteCard, refreshBell } from "./shell.js";

const $ = (id) => document.getElementById(id);
let me, sent = [], orgs = [], roles = [];
const LEVEL = { info: "Information", success: "Good news", warning: "Heads-up", urgent: "Urgent" };

function flash(html, kind = "info") {
  $("msg").innerHTML = html ? `<div class="banner ${kind}">${html}</div>` : "";
  if (html && kind === "info") setTimeout(() => { $("msg").innerHTML = ""; }, 5000);
}

function tab(name) {
  document.querySelectorAll("#tabs [data-tab]").forEach((b) => {
    const on = b.dataset.tab === name;
    b.classList.toggle("on", on);
    b.setAttribute("aria-selected", String(on));
  });
  document.querySelectorAll("[data-pane]").forEach((p) => { p.hidden = p.dataset.pane !== name; });
  history.replaceState(null, "", name === "inbox" ? location.pathname : `#${name}`);
  if (name === "sent") loadSent();
}

async function loadInbox() {
  const d = await api("/notifications?limit=200");
  $("unread").textContent = d.unread ? `(${d.unread} unread)` : "";
  $("readAll").disabled = !d.unread;
  $("inbox").innerHTML = d.items.length ? d.items.map((n) => noteCard(n)).join("")
    : `<p class="empty">Nothing yet. Notifications from your admins and from Astra will appear here.</p>`;
}

$("inbox").addEventListener("click", async (e) => {
  const card = e.target.closest("[data-note].unread");
  if (!card) return;
  card.classList.remove("unread");
  await api("/notifications/read", { method: "POST", body: { ids: [card.dataset.note] } });
  refreshBell();
  loadInbox();
});
$("readAll").addEventListener("click", async () => {
  await api("/notifications/read", { method: "POST", body: { all: true } });
  refreshBell();
  loadInbox();
});

// ------------------------------------------------------------------ compose + preview
function draft() {
  return {
    title: $("nTitle").value.trim(), body: $("nBody").value.trim(), level: $("nLevel").value,
    link: $("nLink").value.trim() || null,
    roles: [...document.querySelectorAll("#nRoles input:checked")].map((i) => i.value),
    org_id: me.org_id ? null : ($("nOrg").value || null),
    include_platform: $("nPlat").checked,
  };
}

function audience(d) {
  const where = me.org_id ? `everyone in ${me.org}` : d.org_id ? (orgs.find((o) => o.id === d.org_id)?.name || "that organisation")
    : `every organisation${d.include_platform ? " and platform staff" : ""}`;
  const who = d.roles.length ? d.roles.map((r) => roles.find((x) => x.id === r)?.label || r).join(", ") : "all roles";
  return `Goes to <strong>${esc(where)}</strong> · ${esc(who)} · shown as <strong>${esc(LEVEL[d.level])}</strong>.`;
}

function preview() {
  const d = draft();
  const n = { ...d, created_by: me.full_name || me.username, read: false };
  $("pv").innerHTML = noteCard(n, { preview: true });
  $("pvToast").innerHTML = `<div class="toast lv-${esc(d.level)}"><b>${esc(d.title || "Your title")}</b><span>${esc((d.body || "Your message").slice(0, 120))}${d.body.length > 120 ? "…" : ""}</span></div>`;
  $("pvWho").innerHTML = audience(d);
  $("nCount").textContent = `${$("nBody").value.length} / 2000`;
}

["input", "change"].forEach((ev) => $("compose").addEventListener(ev, preview));
$("compose").addEventListener("reset", () => setTimeout(preview));
$("compose").addEventListener("submit", async (e) => {
  e.preventDefault();
  const d = draft();
  $("nSend").disabled = true;
  try {
    await api("/notifications", { method: "POST", body: d });
    flash(`Sent: <strong>${esc(d.title)}</strong>. It is in Sent history.`);
    $("compose").reset();
    refreshBell();
    loadInbox();
  } catch (err) {
    flash(esc(err.message), "bad");
  } finally { $("nSend").disabled = false; }
});

async function loadSent() {
  sent = await api("/notifications/sent");
  renderSent();
}

function renderSent() {
  const q = $("sQ").value.trim().toLowerCase();
  const rows = sent.filter((n) => !q || `${n.title} ${n.body} ${n.created_by} ${n.org}`.toLowerCase().includes(q));
  $("sent").innerHTML = rows.length ? rows.map((n) => `<tr>
      <td class="num">${esc(fmtTime(n.created_at))}</td>
      <td><span class="lv-dot lv-${esc(n.level)}" title="${esc(LEVEL[n.level] || n.level)}"></span><strong>${esc(n.title)}</strong>
        ${n.kind === "auto" ? `<span class="tag">automatic</span>` : ""}${n.body ? `<div class="sub clamp">${esc(n.body)}</div>` : ""}</td>
      <td>${esc(n.org || "Everyone")}${n.roles.length ? `<div class="sub">${esc(n.roles.map((r) => roles.find((x) => x.id === r)?.label || r).join(", "))}</div>` : ""}</td>
      <td>${esc(n.created_by)}</td><td class="num">${n.read_by}</td></tr>`).join("")
    : `<tr><td colspan="5" class="empty">${q ? "No match." : "Nothing sent yet."}</td></tr>`;
}
$("sQ").addEventListener("input", renderSent);

(async () => {
  me = await staffNav();
  const canSend = me.permissions.includes("team");
  await loadInbox();
  if (!canSend) return;
  $("tabs").hidden = false;
  document.querySelectorAll("#tabs [data-tab]").forEach((b) => b.addEventListener("click", () => tab(b.dataset.tab)));
  roles = await api("/roles");
  $("nRoles").innerHTML = roles.map((r) => `<label class="chk"><input type="checkbox" value="${esc(r.id)}"> ${esc(r.label)}</label>`).join("");
  if (!me.org_id && me.permissions.includes("orgs")) {
    orgs = (await api("/orgs")).orgs;
    $("orgPick").hidden = false;
    $("platPick").hidden = false;
    $("nOrg").innerHTML = `<option value="">Everyone (all organisations)</option>` + orgs.map((o) => `<option value="${esc(o.id)}">${esc(o.name)}</option>`).join("");
    $("nOrg").addEventListener("change", () => { $("platPick").hidden = !!$("nOrg").value; });
  }
  preview();
  const want = location.hash.slice(1);
  if (want === "compose" || want === "sent") tab(want);
})();
