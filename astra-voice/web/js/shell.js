// Things every staff page shares, added after the sidebar (common.staffNav):
// the bell with notifications, help notes folded away until opened, the editable note at the foot of the
// page, and the guided tour for people who are new.
import { api, esc, fmtTime } from "./common.js";

let me = null;

export function decorate(who) {
  me = who;
  foldNotes();
  bell();
  siteFooter();
  tour.resume();
  window.astraTour = tour;
}

// ------------------------------------------------------------------ help notes: closed until opened
// Every <p class="foot"> in a page becomes "How this works ▸". Add data-keep to leave one open.
function foldNotes() {
  document.querySelectorAll("main p.foot:not([data-keep])").forEach((p) => {
    if (p.closest("details") || p.closest("#connect")) return;
    const d = document.createElement("details");
    d.className = "hint";
    d.innerHTML = `<summary><span class="hint-i" aria-hidden="true">i</span>How this works</summary>`;
    p.replaceWith(d);
    p.classList.remove("foot");
    p.removeAttribute("style");
    d.appendChild(p);
  });
}

// ------------------------------------------------------------------ bell
const LEVEL_ICON = { info: "ℹ", success: "✓", warning: "!", urgent: "‼" };
let bellData = null;

export function noteCard(n, { preview = false } = {}) {
  return `<article class="note lv-${esc(n.level || "info")} ${n.read === false ? "unread" : ""}" data-note="${esc(n.id || "")}">
    <span class="note-ic" aria-hidden="true">${LEVEL_ICON[n.level] || "ℹ"}</span>
    <div class="note-body"><b>${esc(n.title || (preview ? "Your title" : ""))}</b>
      ${n.body ? `<p>${esc(n.body)}</p>` : preview ? `<p class="sub">Your message</p>` : ""}
      <small>${esc(n.created_by || "")}${n.created_at ? ` · ${esc(fmtTime(n.created_at))}` : preview ? " · just now" : ""}${n.link ? ` · <a href="${esc(n.link)}">Open</a>` : ""}</small></div>
  </article>`;
}

function bell() {
  const top = document.querySelector("header.top");
  if (!top || document.getElementById("bellBtn")) return;
  top.insertAdjacentHTML("beforeend", `<div class="bell-wrap">
    <button class="bell" id="bellBtn" type="button" aria-label="Notifications" aria-haspopup="true" aria-expanded="false">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 2h-15z"/><path d="M10 20.5a2 2 0 0 0 4 0"/></svg>
      <b class="bell-count" id="bellCount" hidden></b></button>
    <div class="bell-panel" id="bellPanel" role="dialog" aria-label="Notifications" hidden>
      <div class="bell-head"><strong>Notifications</strong><span class="spacer"></span>
        <button class="btn small" id="bellAll" type="button">Mark all read</button></div>
      <div class="bell-list" id="bellList"><p class="sub">Loading…</p></div>
      <div class="bell-foot"><a href="/notifications.html">See all${me.permissions.includes("team") ? " · send one" : ""}</a></div>
    </div></div>`);
  const btn = document.getElementById("bellBtn"), panel = document.getElementById("bellPanel");
  const show = (on) => {
    panel.hidden = !on;
    btn.setAttribute("aria-expanded", String(on));
    if (on) renderBell();
  };
  btn.addEventListener("click", (e) => { e.stopPropagation(); show(panel.hidden); });
  document.addEventListener("click", (e) => { if (!e.target.closest(".bell-wrap")) show(false); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !panel.hidden) { show(false); btn.focus(); } });
  document.getElementById("bellAll").addEventListener("click", async () => {
    await api("/notifications/read", { method: "POST", body: { all: true } });
    await refreshBell();
    renderBell();
  });
  document.getElementById("bellList").addEventListener("click", async (e) => {
    const card = e.target.closest("[data-note]");
    if (!card || !card.classList.contains("unread")) return;
    card.classList.remove("unread");
    await api("/notifications/read", { method: "POST", body: { ids: [card.dataset.note] } }).catch(() => {});
    refreshBell();
  });
  refreshBell();
  setInterval(() => { if (!document.hidden) refreshBell(); }, 60000);
}

export async function refreshBell() {
  try {
    bellData = await api("/notifications?limit=8", { noRedirect: true, quiet: true });
  } catch { return; }
  const c = document.getElementById("bellCount");
  if (!c) return;
  c.hidden = !bellData.unread;
  c.textContent = bellData.unread > 99 ? "99+" : bellData.unread;
  document.getElementById("bellBtn").setAttribute("aria-label", `Notifications${bellData.unread ? `, ${bellData.unread} unread` : ""}`);
  const side = document.querySelector('.side-nav [data-badge="bell"], .side-nav [data-badge="home"]');
  document.querySelectorAll('.side-nav [data-badge="bell"]').forEach((b) => { b.hidden = !bellData.unread; b.textContent = bellData.unread; });
  void side;
}

function renderBell() {
  const list = document.getElementById("bellList");
  if (!bellData) return;
  list.innerHTML = bellData.items.length ? bellData.items.map((n) => noteCard(n)).join("")
    : `<p class="sub empty-note">You're all caught up.</p>`;
}

// ------------------------------------------------------------------ the note at the foot of every page
async function siteFooter() {
  const main = document.querySelector("main");
  if (!main || document.getElementById("siteFoot")) return;
  const f = await api("/site/footer", { noRedirect: true, quiet: true }).catch(() => null);
  if (!f) return;
  const canEdit = me.permissions.includes("admin");
  main.insertAdjacentHTML("beforeend", `<footer class="site-foot" id="siteFoot"><details>
    <summary><span class="hint-i" aria-hidden="true">i</span>About Astra Voice</summary>
    <div class="foot-view"><p id="footText"></p>${canEdit ? `<button class="btn small" id="footEdit" type="button">Edit</button>` : ""}</div>
    ${canEdit ? `<div class="foot-edit" hidden>
      <textarea id="footInput" rows="3" maxlength="600" aria-label="Footer note"></textarea>
      <div class="act-row"><span class="sub" id="footMeta"></span><span class="spacer"></span>
        <button class="btn small" id="footReset" type="button">Use default</button>
        <button class="btn small" id="footCancel" type="button">Cancel</button>
        <button class="btn small primary" id="footSave" type="button">Save</button></div></div>` : ""}
  </details></footer>`);
  const $ = (id) => document.getElementById(id);
  const show = (d) => {
    $("footText").textContent = d.text;
    if ($("footMeta")) $("footMeta").textContent = d.updated_by ? `Last changed by ${d.updated_by}, ${fmtTime(d.updated_at)}` : "Default text";
  };
  show(f);
  if (!canEdit) return;
  const editing = (on) => {
    document.querySelector(".foot-view").hidden = on;
    document.querySelector(".foot-edit").hidden = !on;
    if (on) { $("footInput").value = $("footText").textContent; $("footInput").focus(); }
  };
  $("footEdit").addEventListener("click", () => editing(true));
  $("footCancel").addEventListener("click", () => editing(false));
  $("footReset").addEventListener("click", () => { $("footInput").value = f.default; });
  $("footSave").addEventListener("click", async () => {
    $("footSave").disabled = true;
    try {
      const d = await api("/site/footer", { method: "PUT", body: { text: $("footInput").value } });
      show(d);
      editing(false);
    } catch (e) {
      $("footMeta").textContent = e.message;
    } finally { $("footSave").disabled = false; }
  });
}

// ------------------------------------------------------------------ guided tour
// Shown once to everyone new; Next / Previous / Skip; each step opens its page. Restart from My profile.
const STEPS = [
  { title: "Welcome to Astra Voice", text: "Astra calls your customers to confirm their KYC details, in their language, and keeps a recorded, auditable trail. This short tour shows you around. You can skip it and restart it any time from My profile." },
  { page: "/", target: "#side .side-nav", title: "The Dock", text: "Everything lives in five groups: Home, Calling, Build, Insights and Settings. Click a group to see its pages." },
  { page: "/", target: "#bellBtn", title: "Notifications", text: "Messages from your admins and updates from Astra (a calling number assigned, for example) arrive under the bell." },
  { page: "/", target: "main .card, main section", perm: "records", title: "Dashboard", text: "Your day at a glance: calls in progress, what needs you, and how calls are going." },
  { page: "/customers.html", target: "#rows", perm: "customers", title: "Customers", text: "Your customer list. Choose a call language per customer, open Customer info for their records and profile, or press Call to ring them." },
  { page: "/customers.html", target: "#selbar, #pickHead", perm: "calls", title: "Call many at once", text: "Tick several customers to call them now or schedule the calls. Calls only go out between 9 am and 6 pm IST, with a hard stop at 6." },
  { page: "/queue.html", target: "#waiting", perm: "customers", title: "Call queue", text: "Calls waiting to be dialled, in order. Drag to reorder, edit a time, call one next, or delete it." },
  { page: "/workflows.html", target: "main h1", perm: "workflows", title: "Workflows", text: "Decide what Astra says and asks on a call, card by card. Test a workflow in your browser before it goes live." },
  { page: "/review.html", target: "main h1", perm: "review", title: "Review queue", text: "When a customer corrects a detail on a call, the change waits here for a reviewer to approve." },
  { page: "/metrics.html", target: "main h1", perm: "metrics", title: "Metrics", text: "How many calls complete, how long they take, and where customers drop off." },
  { page: "/org.html", target: "main h1", perm: "org_profile", title: "Organisation", text: "Your organisation's details, calling hours and its dedicated calling number." },
  { page: "/secrets.html", target: "main h1", perm: "secrets", title: "Secrets", text: "Phone (Twilio), voice and conversation-model keys. They are encrypted and never shown again in full." },
  { page: "/admin.html#profile", target: "#profile", title: "My profile", text: "Add your name, phone and job title here. Your username, role and organisation are set by your admin." },
  { title: "You're all set", text: "That's the tour. Restart it any time from My profile. Every action you take is kept in the audit log, so changes can always be traced." },
];
const KEY = "astra.tour";

const tour = {
  steps() { return STEPS.filter((s) => !s.perm || me.permissions.includes(s.perm)); },
  start() {
    sessionStorage.setItem(KEY, "0");
    api("/me/tour", { method: "POST", body: { done: false } }).catch(() => {});
    this.show(0);
  },
  resume() {
    const at = sessionStorage.getItem(KEY);
    if (at !== null) { this.show(Number(at) || 0); return; }
    if (!me.tour_done && !sessionStorage.getItem(`${KEY}.skip`)) { sessionStorage.setItem(KEY, "0"); this.show(0); }
  },
  end() {
    sessionStorage.removeItem(KEY);
    sessionStorage.setItem(`${KEY}.skip`, "1");
    me.tour_done = true;
    document.querySelector(".tour-layer")?.remove();
    api("/me/tour", { method: "POST", body: { done: true } }).catch(() => {});
  },
  go(i) {
    const steps = this.steps();
    if (i < 0) return;
    if (i >= steps.length) { this.end(); return; }
    sessionStorage.setItem(KEY, String(i));
    const s = steps[i];
    if (s.page && !samePage(s.page)) { location.href = s.page; return; }
    this.show(i);
  },
  show(i) {
    const steps = this.steps();
    const s = steps[Math.min(i, steps.length - 1)];
    if (s.page && !samePage(s.page)) { location.href = s.page; return; }
    const draw = () => render(s, Math.min(i, steps.length - 1), steps.length);
    // wait for the page loader to finish so the spotlight lands on real content
    if (window.__astraBusy) window.addEventListener("astra:idle", () => setTimeout(draw, 250), { once: true });
    else setTimeout(draw, 250);
  },
};

function samePage(page) {
  const [path, hash] = page.split("#");
  const p = location.pathname === "/index.html" ? "/" : location.pathname;
  if (p !== path) return false;
  if (hash && location.hash !== `#${hash}`) { location.hash = hash; }
  return true;
}

function render(s, i, n) {
  document.querySelector(".tour-layer")?.remove();
  const el = s.target ? [...document.querySelectorAll(s.target)].find((x) => x.offsetParent !== null) : null;
  const layer = document.createElement("div");
  layer.className = "tour-layer";
  layer.innerHTML = `<div class="tour-spot ${el ? "" : "none"}"></div>
    <div class="tour-card" role="dialog" aria-modal="true" aria-labelledby="tourTitle">
      <div class="tour-step">Step ${i + 1} of ${n}</div>
      <h3 id="tourTitle">${esc(s.title)}</h3><p>${esc(s.text)}</p>
      <div class="tour-dots" aria-hidden="true">${Array.from({ length: n }, (_, k) => `<i class="${k === i ? "on" : ""}"></i>`).join("")}</div>
      <div class="act-row"><button class="btn small" data-t="skip" type="button">${i === n - 1 ? "Close" : "Skip tour"}</button><span class="spacer"></span>
        <button class="btn small" data-t="prev" type="button" ${i === 0 ? "disabled" : ""}>Previous</button>
        <button class="btn small primary" data-t="next" type="button">${i === n - 1 ? "Finish" : "Next"}</button></div>
    </div>`;
  document.body.appendChild(layer);
  const spot = layer.querySelector(".tour-spot"), card = layer.querySelector(".tour-card");
  const place = () => {
    if (!el) { card.classList.add("center"); return; }
    const r = el.getBoundingClientRect();
    const pad = 8;
    const h = Math.min(r.height, innerHeight * 0.6);
    Object.assign(spot.style, { left: `${r.left - pad}px`, top: `${r.top - pad}px`, width: `${r.width + pad * 2}px`, height: `${h + pad * 2}px` });
    const cw = card.offsetWidth, ch = card.offsetHeight;
    let left = r.right + 18, top = r.top;
    if (left + cw > innerWidth - 12) { left = Math.max(12, Math.min(r.left, innerWidth - cw - 12)); top = r.top + h + 18; }
    if (top + ch > innerHeight - 12) top = Math.max(12, r.top - ch - 18);
    Object.assign(card.style, { left: `${left}px`, top: `${Math.max(12, top)}px` });
  };
  if (el) {
    const r = el.getBoundingClientRect();
    if (r.top < 0 || r.bottom > innerHeight) el.scrollIntoView({ block: "center" });
  }
  requestAnimationFrame(place);
  const onResize = () => place();
  addEventListener("resize", onResize);
  addEventListener("scroll", onResize, true);
  const cleanup = () => { removeEventListener("resize", onResize); removeEventListener("scroll", onResize, true); };
  layer.addEventListener("click", (e) => {
    const t = e.target.closest("[data-t]")?.dataset.t;
    if (!t) return;
    cleanup();
    if (t === "skip") tour.end();
    else if (t === "next") tour.go(i + 1);
    else tour.go(i - 1);
  });
  layer.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { cleanup(); tour.end(); }
    if (e.key === "ArrowRight") { cleanup(); tour.go(i + 1); }
    if (e.key === "ArrowLeft" && i > 0) { cleanup(); tour.go(i - 1); }
  });
  layer.querySelector('[data-t="next"]').focus();
}
