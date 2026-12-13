// Shared helpers for all pages.
export const LANG_LABEL = { auto: "📍 Auto (by location)", en: "English", hi: "हिंदी Hindi", kn: "ಕನ್ನಡ Kannada", ta: "தமிழ் Tamil", te: "తెలుగు Telugu",
  mr: "मराठी Marathi", bn: "বাংলা Bengali", gu: "ગુજરાતી Gujarati", ml: "മലയാളം Malayalam", pa: "ਪੰਜਾਬੀ Punjabi", or: "ଓଡ଼ିଆ Odia" };
// Sign-in provider marks (login page and profile).
export const SSO_LOGOS = {
  google: '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="#4285F4" d="M23.5 12.3c0-.8-.1-1.6-.2-2.3H12v4.5h6.5a5.6 5.6 0 0 1-2.4 3.6v3h3.9c2.3-2.1 3.5-5.2 3.5-8.8z"/><path fill="#34A853" d="M12 24c3.2 0 6-1.1 7.9-2.9l-3.9-3c-1.1.7-2.4 1.2-4 1.2-3.1 0-5.7-2.1-6.6-4.9H1.4v3.1A12 12 0 0 0 12 24z"/><path fill="#FBBC05" d="M5.4 14.4a7.2 7.2 0 0 1 0-4.7V6.6h-4a12 12 0 0 0 0 10.8z"/><path fill="#EA4335" d="M12 4.8c1.7 0 3.3.6 4.5 1.8l3.4-3.4A12 12 0 0 0 1.4 6.6l4 3.1C6.3 6.9 8.9 4.8 12 4.8z"/></svg>',
  microsoft: '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="#F25022" d="M1 1h10.5v10.5H1z"/><path fill="#7FBA00" d="M12.5 1H23v10.5H12.5z"/><path fill="#00A4EF" d="M1 12.5h10.5V23H1z"/><path fill="#FFB900" d="M12.5 12.5H23V23H12.5z"/></svg>',
  github: '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 .5a11.5 11.5 0 0 0-3.6 22.4c.6.1.8-.3.8-.6v-2c-3.2.7-3.9-1.5-3.9-1.5-.5-1.3-1.3-1.7-1.3-1.7-1-.7.1-.7.1-.7 1.2.1 1.8 1.2 1.8 1.2 1 1.8 2.7 1.3 3.4 1 .1-.8.4-1.3.7-1.6-2.6-.3-5.3-1.3-5.3-5.7 0-1.3.5-2.3 1.2-3.1-.1-.3-.5-1.5.1-3.1 0 0 1-.3 3.2 1.2a11 11 0 0 1 5.8 0c2.2-1.5 3.2-1.2 3.2-1.2.6 1.6.2 2.8.1 3.1.8.8 1.2 1.9 1.2 3.1 0 4.4-2.7 5.4-5.3 5.7.4.4.8 1.1.8 2.2v3.2c0 .3.2.7.8.6A11.5 11.5 0 0 0 12 .5z"/></svg>',
};
const BACKEND = "http://localhost:3000";

// Pages must be served by the Astra server (it serves the UI and the API on one port).
// Opened from a file or another dev server (e.g. VS Code Live Server)? Jump to the real app.
if (location.protocol === "file:") {
  location.replace(BACKEND + "/");
}

// The page loader (loader.js) waits until no request is in flight.
function busy(d) {
  window.__astraBusy = Math.max(0, (window.__astraBusy || 0) + d);
  if (!window.__astraBusy) window.dispatchEvent(new Event("astra:idle"));
}

export async function api(path, opts = {}) {
  busy(1);
  try { return await request(path, opts); } finally { busy(-1); }
}

async function request(path, opts) {
  const isForm = opts.body instanceof FormData;
  let res;
  try {
    res = await fetch(`/api${path}`, {
      credentials: "same-origin",
      ...opts,
      headers: { "X-Astra": "1", ...(opts.body && !isForm ? { "Content-Type": "application/json" } : {}), ...(opts.headers || {}) },
      body: opts.body && !isForm ? JSON.stringify(opts.body) : opts.body,
    });
  } catch (e) {
    throw new Error("Cannot reach the Astra server. Start it with `npm run dev` in the project folder.");
  }
  if (res.status === 404 && path === "/health") throw new Error("not-astra");
  if (res.status === 401 && !opts.noRedirect && !location.pathname.endsWith("/login.html")) {
    location.href = `/login.html?next=${encodeURIComponent(location.pathname + location.search)}`;
    throw new Error("Please log in");
  }
  if (!res.ok) {
    let msg = `${res.status} ${res.statusText}`;
    try { const j = await res.json(); if (j.detail) msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail); } catch {}
    throw new Error(msg);
  }
  const ct = res.headers.get("content-type") || "";
  return ct.includes("json") ? res.json() : res.text();
}

// Served by some other static server (Live Server on :5500 etc.)? The API is not here: go to the backend.
(async () => {
  if (location.port === "3000" || location.protocol === "file:") return;
  try {
    const r = await fetch("/api/health");
    const j = r.ok ? await r.json() : null;
    if (!j || !j.ok) throw new Error();
  } catch {
    location.replace(BACKEND + location.pathname.replace(/^.*\/web/, "") + location.search);
  }
})();

export function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

export function pill(status) {
  return `<span class="pill ${esc(String(status).replace(/\s+/g, "-"))}">${esc(status)}</span>`;
}

// Times are shown in India time (IST), the time calls are made in, whatever the browser's own time zone.
export const TZ = "Asia/Kolkata";
export function fmtTime(iso, { seconds = false } = {}) {
  if (!iso) return "—";
  const d = new Date(iso);
  return d.toLocaleString("en-IN", { timeZone: TZ, day: "2-digit", month: "short", hour: "numeric", minute: "2-digit",
    ...(seconds ? { second: "2-digit" } : {}), hour12: true });
}

// "9:00 AM today", "9:00 AM tomorrow", or "15 Dec, 9:00 AM" (IST), for times that are coming up.
export function fmtWhen(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  const day = (x) => x.toLocaleDateString("en-CA", { timeZone: TZ });
  const time = d.toLocaleTimeString("en-IN", { timeZone: TZ, hour: "numeric", minute: "2-digit", hour12: true });
  const now = new Date();
  if (day(d) === day(now)) return `${time} today`;
  if (day(d) === day(new Date(now.getTime() + 864e5))) return `${time} tomorrow`;
  return `${d.toLocaleDateString("en-IN", { timeZone: TZ, day: "numeric", month: "short" })}, ${time}`;
}

export async function loadConfig() {
  try {
    return await api("/config");
  } catch {
    return { business_name: "Astra Voice", header_name: "Astra Voice", provider: { active: "demo", warnings: [] }, sms: {}, telephony: {}, languages: [] };
  }
}

export function providerBanner(cfg, el) {
  const p = cfg.provider || {};
  const warns = (p.warnings || []).map((w) => `<li class="warn">${esc(w)}</li>`);
  const infos = [];
  if (p.active === "demo" && !warns.length) {
    const tel = cfg.telephony || {};
    infos.push(`Browser demos use your browser's voice: Chrome or Edge, with the microphone allowed.${tel.ready ? ` Real phone calls are on (${esc(tel.provider)}).` : ""}`);
  } else if (p.active === "sarvam") {
    infos.push("Voice provider: Sarvam AI (Indic speech-to-text and text-to-speech).");
  }
  el.innerHTML = foldedNotes(warns, infos.map((t) => `<li>${t}</li>`));
}

// Notes and warnings, closed until opened: one quiet line instead of a stack of coloured boxes.
// `warns` / `infos` are lists of <li> HTML (escaped by the caller).
export function foldedNotes(warns, infos = []) {
  const n = warns.length + infos.length;
  if (!n) return "";
  const label = warns.length ? `${warns.length} ${warns.length === 1 ? "thing" : "things"} to check` : `${n} ${n === 1 ? "note" : "notes"}`;
  return `<details class="hint notes ${warns.length ? "has-warn" : ""}"><summary><span class="hint-i" aria-hidden="true">${warns.length ? "!" : "i"}</span>${label}</summary>
    <ul class="note-list">${warns.join("")}${infos.join("")}</ul></details>`;
}

export function param(name) {
  return new URLSearchParams(location.search).get(name);
}

const ICON = {
  dashboard: '<rect x="3.5" y="3.5" width="7" height="9" rx="1.8"/><rect x="13.5" y="3.5" width="7" height="5" rx="1.8"/><rect x="13.5" y="11.5" width="7" height="9" rx="1.8"/><rect x="3.5" y="15.5" width="7" height="5" rx="1.8"/>',
  customers: '<circle cx="9" cy="8.5" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0"/><path d="M16 5.2a3.5 3.5 0 0 1 0 6.6M21.5 20a6.5 6.5 0 0 0-3.8-5.9"/>',
  workflows: '<circle cx="5.5" cy="6" r="2.5"/><circle cx="18.5" cy="6" r="2.5"/><circle cx="12" cy="18.5" r="2.5"/><path d="M8 6h8M6.8 8.3l4 7.9M17.2 8.3l-4 7.9"/>',
  forms: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>',
  review: '<path d="M20.5 12a8.5 8.5 0 0 1-12.4 7.6L3.5 20.5l1-4.4A8.5 8.5 0 1 1 20.5 12z"/><path d="M8.5 12.2l2.4 2.4 4.6-4.8"/>',
  metrics: '<path d="M3.5 20.5h17M6.5 16.5v-4M10.5 16.5V7.5M14.5 16.5v-6M18.5 16.5V4.5"/>',
  testcall: '<path d="M5 4h3.5l1.8 4.4-2.3 1.4a11 11 0 0 0 5.2 5.2l1.4-2.3L19 14.5V18a2 2 0 0 1-2 2A15 15 0 0 1 3 6a2 2 0 0 1 2-2z"/><path d="M15 3.5a5.5 5.5 0 0 1 5.5 5.5"/>',
  secrets: '<rect x="4.5" y="10.5" width="15" height="10" rx="2.2"/><path d="M8 10.5V7.5a4 4 0 0 1 8 0v3"/><circle cx="12" cy="15.5" r="1.4"/>',
  queue: '<path d="M4 6.5h11M4 12h11M4 17.5h7"/><path d="M18 14.5v6M15.5 18l2.5 2.5 2.5-2.5"/>',
  org: '<path d="M4 20.5h16M6 20.5V8l6-4.5L18 8v12.5"/><path d="M10 20.5v-5h4v5M9.5 10.5h.01M14.5 10.5h.01"/>',
  admin: '<path d="M4 6.5h9M17 6.5h3M4 12h3M11 12h9M4 17.5h11M19 17.5h1"/><circle cx="15" cy="6.5" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="17" cy="17.5" r="2"/>',
};
// The sidebar holds five groups; each opens like a Dock stack, listing its pages (and the sections of a page,
// such as Admin's team or audit log). [href, label, permission ("" = everyone), icon, short description]
const GROUPS = [
  { id: "home", label: "Home", icon: "dashboard", items: [
    ["/", "Dashboard", "records", "dashboard", "Today at a glance"],
    ["/notifications.html", "Notifications", "", "bell", "Messages and updates"]] },
  { id: "calling", label: "Calling", icon: "testcall", items: [
    ["/customers.html", "Customers", "customers", "customers", "Call, schedule, customer info"],
    ["/queue.html", "Call queue", "customers", "queue", "Order, edit, delete queued calls"],
    ["/test-call.html", "Test call", "test_call", "testcall", "Ring your own phone"]] },
  { id: "build", label: "Build", icon: "workflows", items: [
    ["/workflows.html", "Workflows", "workflows", "workflows", "What Astra says and asks"],
    ["/forms.html", "Forms", "forms", "forms", "Forms Astra helps fill"]] },
  { id: "insights", label: "Insights", icon: "metrics", items: [
    ["/review.html", "Review queue", "review", "review", "Corrections to approve"],
    ["/issues.html", "Issue archive", "review", "metrics", "Where calls go wrong, by step"],
    ["/metrics.html", "Metrics", "metrics", "metrics", "Completion, time, outcomes"],
    ["/admin.html#audit", "Audit log", "audit", "audit", "Every action, for RCA"]] },
  { id: "settings", label: "Settings", icon: "admin", items: [
    ["/admin.html#profile", "My profile", "", "profile", "Your name and sign-in"],
    ["/org.html", "Organisation", "org_profile", "org", "Details, hours, calling number"],
    ["/orgchart.html", "Org chart", "team", "orgchart", "Who is where, in which role"],
    ["/admin.html#team", "Team & invites", "team", "team", "Add people, change roles"],
    ["/secrets.html", "Secrets", "secrets", "secrets", "Phone, voice and model keys"],
    ["/admin.html#system", "System", "admin", "admin", "Checks, retention, languages"]] },
];
Object.assign(ICON, {
  bell: '<path d="M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 2h-15z"/><path d="M10 20.5a2 2 0 0 0 4 0"/>',
  audit: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><circle cx="11.5" cy="14" r="2.6"/><path d="M13.4 15.9l2.3 2.3"/>',
  profile: '<circle cx="12" cy="8.5" r="3.8"/><path d="M4.5 20.5a7.5 7.5 0 0 1 15 0"/>',
  orgchart: '<rect x="9" y="3" width="6" height="5" rx="1.3"/><rect x="3" y="16" width="6" height="5" rx="1.3"/><rect x="15" y="16" width="6" height="5" rx="1.3"/><path d="M12 8v4M6 16v-4h12v4"/>',
  team: '<circle cx="8" cy="9" r="3"/><circle cx="16.5" cy="9.5" r="2.5"/><path d="M2.5 19.5a5.5 5.5 0 0 1 11 0M14 14.5a4.5 4.5 0 0 1 7.5 3.5"/>',
});

function isHere(href) {
  const [path, hash] = href.split("#");
  const p = location.pathname;
  if (path === "/") return p === "/" || p === "/index.html";
  if (path === "/customers.html") return p === path || p === "/call.html" || p === "/record.html";
  if (path === "/admin.html") return p === path && (location.hash || "#profile") === `#${hash}`;
  return p === path;
}

const LOGO = `<span class="logo-mark" aria-hidden="true"><svg width="18" height="18" viewBox="0 0 32 32"><defs><linearGradient id="lmG" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e9e6ff"/><stop offset="1" stop-color="#9d95ff"/></linearGradient></defs><path d="M7 19v-6M12.5 24V8M18 21V11M23.5 17.5v-3" stroke="url(#lmG)" stroke-width="2.6" stroke-linecap="round" fill="none"/></svg></span>`;

// Logged-in staff member + the sidebar. Redirects to login if needed.
export async function staffNav() {
  const me = await api("/auth/me");
  if (!document.querySelector("aside.side")) {
    const groups = GROUPS.map((g) => ({ ...g, items: g.items.filter(([, , perm]) => !perm || me.permissions.includes(perm)) }))
      .filter((g) => g.items.length);
    const here = groups.find((g) => g.items.some(([href]) => isHere(href)));
    const links = groups.map((g) => `<div class="side-group" data-group="${g.id}">
        <a href="${g.items[0][0]}" class="app-link ${g === here ? "active" : ""}" ${g === here ? 'aria-current="true"' : ""}
          aria-haspopup="true" aria-expanded="false" data-stack="${g.id}" style="--accent:${APP_COLOR[g.icon][0]}">
          <span class="app-icon"><svg viewBox="0 0 24 24" aria-hidden="true">${ICON[g.icon]}</svg><b class="badge" data-badge="${g.id}" hidden></b></span>
          <span class="app-label">${g.label}</span></a>
        <div class="dock-stack" role="menu" aria-label="${g.label}" hidden>
          <div class="stack-title">${g.label}</div>
          ${g.items.map(([href, label, , icon, about]) => `<a role="menuitem" href="${href}" class="stack-item ${isHere(href) ? "here" : ""}" style="--accent:${(APP_COLOR[icon] || APP_COLOR[g.icon])[0]}">
            <span class="stack-icon"><svg viewBox="0 0 24 24" aria-hidden="true">${ICON[icon]}</svg></span>
            <span><b>${label}</b><small>${about}</small></span><b class="badge" data-badge="${icon}" hidden></b></a>`).join("")}
        </div></div>`).join("");
    document.body.insertAdjacentHTML("afterbegin", `<aside class="side" id="side" aria-label="Staff pages">
        <a class="logo" href="/" aria-label="Astra Voice home">${LOGO}<span class="app-label">Astra Voice</span></a>
        <nav class="side-nav">${links}</nav>
        <div class="side-foot">
          <a class="who-am-i" href="/admin.html#profile" aria-label="My profile"><span class="avatar-s">${esc(((me.full_name || me.username)[0] || "?").toUpperCase())}</span>
            <span class="app-label"><strong>${esc(me.full_name || me.username)}</strong><small>${esc(me.role_label || me.role)}${me.org ? ` · ${esc(me.org)}` : ""}</small></span></a>
          <button class="side-out" id="logout" aria-label="Log out"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 16l-4-4 4-4M6 12h10"/></svg><span class="app-label">Log out</span></button>
        </div>
      </aside><div class="side-scrim" id="sideScrim" hidden></div>`);
    document.body.classList.add("has-side");
    const top = document.querySelector("header.top");
    if (top) {
      top.insertAdjacentHTML("afterbegin", `<button class="btn small side-toggle" id="sideToggle" aria-label="Menu" aria-controls="side" aria-expanded="false">☰</button>`);
      const open = (on) => {
        document.body.classList.toggle("side-open", on);
        $side("sideScrim").hidden = !on;
        $side("sideToggle").setAttribute("aria-expanded", String(on));
      };
      $side("sideToggle").addEventListener("click", () => open(!document.body.classList.contains("side-open")));
      $side("sideScrim").addEventListener("click", () => open(false));
    }
    if (me.demo_mode) {
      (top || document.querySelector("main"))?.insertAdjacentHTML("afterend", `<div class="demo-strip">Demo mode: sample data, not for production. Real phone calls and SMS are off until provider keys are set.</div>`);
    }
    dockSide(document.querySelector(".side-nav"));
    sideBadges(me);
    import("./shell.js").then((m) => m.decorate(me)).catch((e) => console.warn("shell", e));
    $side("logout").addEventListener("click", async () => {
      await api("/auth/logout", { method: "POST", noRedirect: true }).catch(() => {});
      location.href = "/login.html";
    });
  }
  return me;
}

function $side(id) { return document.getElementById(id); }

// ------------------------------------------------------------------ mac-style app opening + Dock
const STILL = matchMedia("(prefers-reduced-motion: reduce)").matches;
// one quiet accent per app: tints its glyph, and the glow when it is the open app
const APP_COLOR = {
  dashboard: ["#2dd4bf"], customers: ["#38bdf8"], workflows: ["#a78bfa"], bell: ["#fbbf24"], audit: ["#94a3b8"],
  profile: ["#c4b5fd"], orgchart: ["#60a5fa"], team: ["#5eead4"],
  forms: ["#fbbf24"], review: ["#34d399"], metrics: ["#818cf8"], admin: ["#94a3b8"],
  testcall: ["#f472b6"], secrets: ["#f59e0b"], org: ["#60a5fa"], queue: ["#22d3ee"],
};

// Open a page the way macOS opens an app: the icon grows into the window.
// Chrome/Edge morph it across the page load (View Transitions, see vt.js); other browsers get a zoom first.
export function openApp(iconEl, href) {
  if (STILL || !iconEl) { location.href = href; return; }
  if ("onpageswap" in window) {
    iconEl.style.viewTransitionName = "app-window";
    document.documentElement.dataset.vt = "open";
    location.href = href;
    return;
  }
  const r = iconEl.getBoundingClientRect();
  const ghost = document.createElement("div");
  ghost.className = "app-ghost";
  ghost.style.cssText = `left:${r.left}px;top:${r.top}px;width:${r.width}px;height:${r.height}px;background:${getComputedStyle(iconEl).backgroundImage}`;
  document.body.appendChild(ghost);
  requestAnimationFrame(() => requestAnimationFrame(() => ghost.classList.add("grow")));
  setTimeout(() => { location.href = href; }, 300);
}
// Coming back with the browser's Back button: don't keep a half-grown icon around.
window.addEventListener("pageshow", () => {
  document.querySelectorAll(".app-ghost").forEach((g) => g.remove());
  document.querySelectorAll("[style*='view-transition-name']").forEach((el) => { el.style.viewTransitionName = ""; });
});

// The sidebar is a Dock stood on its side: icons swell as the pointer nears (neighbours a little),
// lift away from the edge, bounce when clicked, and the app grows out of its icon.
function dockSide(nav) {
  const els = [...nav.querySelectorAll("a.app-link")];
  if (!STILL) {
    nav.addEventListener("pointermove", (e) => {
      if (nav.querySelector(".side-group.open")) return;           // a stack is open: keep the Dock still
      for (const el of els) {
        const r = el.querySelector(".app-icon").getBoundingClientRect();
        const d = Math.abs(e.clientY - (r.top + r.height / 2));
        el.style.setProperty("--s", (1 + 0.42 * Math.max(0, 1 - d / 96)).toFixed(3));
      }
    });
    nav.addEventListener("pointerleave", () => els.forEach((el) => el.style.setProperty("--s", "1")));
  }
  const close = () => nav.querySelectorAll(".side-group.open").forEach((g) => {
    g.classList.remove("open");
    g.querySelector(".dock-stack").hidden = true;
    g.querySelector("a.app-link").setAttribute("aria-expanded", "false");
  });
  const open = (g) => {
    close();
    els.forEach((el) => el.style.setProperty("--s", "1"));
    g.classList.add("open");
    const st = g.querySelector(".dock-stack");
    st.hidden = false;
    g.querySelector("a.app-link").setAttribute("aria-expanded", "true");
    // keep the stack on screen
    const r = st.getBoundingClientRect();
    st.style.setProperty("--shift", `${Math.min(0, innerHeight - 12 - r.bottom)}px`);
    st.querySelector(".stack-item.here, .stack-item")?.focus({ preventScroll: true });
  };
  nav.addEventListener("click", (e) => {
    const head = e.target.closest("a.app-link");
    if (head) {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.button) return;
      e.preventDefault();
      const g = head.closest(".side-group");
      if (g.classList.contains("open")) { close(); return; }
      if (g.querySelectorAll(".stack-item").length === 1) {   // one page: open it straight away
        const only = g.querySelector(".stack-item").getAttribute("href");
        head.classList.add("bounce");
        setTimeout(() => go(head, only), STILL ? 0 : 260);
        return;
      }
      open(g);
      return;
    }
    const item = e.target.closest("a.stack-item");
    if (!item || e.metaKey || e.ctrlKey || e.shiftKey || e.button) return;
    const href = item.getAttribute("href");
    const [path, hash] = href.split("#");
    if (path === location.pathname && hash) {               // a section of this page: open it here
      e.preventDefault();
      close();
      history.replaceState(null, "", `#${hash}`);
      window.dispatchEvent(new HashChangeEvent("hashchange"));
      markHere();
      return;
    }
    e.preventDefault();
    close();
    const icon = item.closest(".side-group").querySelector("a.app-link");
    icon.classList.add("bounce");
    setTimeout(() => go(icon, href), STILL ? 0 : 200);
  });
  const go = (icon, href) => openApp(icon.querySelector(".app-icon"), href);
  document.addEventListener("click", (e) => { if (!e.target.closest(".side-group")) close(); });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && nav.querySelector(".side-group.open")) {
      const head = nav.querySelector(".side-group.open a.app-link");
      close();
      head?.focus();
    }
    if (!nav.querySelector(".side-group.open") || !["ArrowDown", "ArrowUp"].includes(e.key)) return;
    const items = [...nav.querySelectorAll(".side-group.open .stack-item")];
    const i = items.indexOf(document.activeElement);
    e.preventDefault();
    items[(i + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length]?.focus();
  });
  window.addEventListener("hashchange", markHere);
}

function markHere() {
  document.querySelectorAll(".stack-item").forEach((a) => a.classList.toggle("here", isHere(a.getAttribute("href"))));
}

// Badges on the icons, like Mail's unread count: corrections waiting for review, calls in progress.
async function sideBadges(me) {
  if (!me.permissions.includes("records")) return;
  try {
    const d = await api("/dashboard", { noRedirect: true });
    const set = (k, n) => {
      const b = document.querySelector(`.side-nav [data-badge="${k}"]`);
      if (b && n) { b.hidden = false; b.textContent = n > 99 ? "99+" : n; }
    };
    set("review", d.pending_reviews);
    set("insights", d.pending_reviews);
    set("customers", d.in_progress);
    set("calling", d.in_progress);
  } catch { /* badges are a nicety */ }
}
