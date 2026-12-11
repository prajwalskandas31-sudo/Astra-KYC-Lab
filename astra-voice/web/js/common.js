// Shared helpers for all pages.
export const LANG_LABEL = { auto: "📍 Auto (by location)", en: "English", hi: "हिंदी Hindi", kn: "ಕನ್ನಡ Kannada", ta: "தமிழ் Tamil", te: "తెలుగు Telugu",
  mr: "मराठी Marathi", bn: "বাংলা Bengali", gu: "ગુજરાતી Gujarati", ml: "മലയാളം Malayalam", pa: "ਪੰਜਾਬੀ Punjabi", or: "ଓଡ଼ିଆ Odia" };
const BACKEND = "http://localhost:3000";

// Pages must be served by the Astra server (it serves the UI and the API on one port).
// Opened from a file or another dev server (e.g. VS Code Live Server)? Jump to the real app.
if (location.protocol === "file:") {
  location.replace(BACKEND + "/");
}

export async function api(path, opts = {}) {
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

export function fmtTime(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  return d.toLocaleString(undefined, { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export async function loadConfig() {
  try {
    return await api("/config");
  } catch {
    return { business_name: "Astra Finance", provider: { active: "demo", warnings: [] }, sms: {}, telephony: {}, languages: [] };
  }
}

export function providerBanner(cfg, el) {
  const p = cfg.provider || {};
  const parts = (p.warnings || []).map((w) => `<div class="banner warn">⚠ ${esc(w)}</div>`);
  if (p.active === "demo" && !(p.warnings || []).length) {
    const tel = cfg.telephony || {};
    const phone = tel.ready ? ` Real phone calls are on (${esc(tel.provider)}).` : "";
    parts.push(`<div class="banner info">Browser test calls use your browser's voice: Chrome or Edge, with the microphone allowed.${phone}</div>`);
  } else if (p.active === "sarvam") {
    parts.push(`<div class="banner info">Voice provider: Sarvam AI (Indic speech-to-text and text-to-speech).</div>`);
  }
  el.innerHTML = parts.join("");
}

export function param(name) {
  return new URLSearchParams(location.search).get(name);
}

const ICON = {
  dashboard: '<path d="M4 13h6V4H4zM14 20h6v-9h-6zM4 20h6v-4H4zM14 4v4h6V4z"/>',
  customers: '<circle cx="9" cy="8" r="3.2"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6"/><path d="M16 4.5a3 3 0 0 1 0 6M18 14c2 .8 3 2.8 3 6"/>',
  workflows: '<rect x="3" y="3" width="6" height="6" rx="1.5"/><rect x="15" y="15" width="6" height="6" rx="1.5"/><rect x="15" y="3" width="6" height="6" rx="1.5"/><path d="M9 6h6M18 9v6M9 6c3 0 3 12 6 12"/>',
  forms: '<path d="M7 3h7l4 4v14H7z"/><path d="M14 3v4h4M10 12h5M10 16h5"/>',
  review: '<path d="M4 5h16v11H8l-4 4z"/><path d="M8 10l2.5 2.5L16 8"/>',
  metrics: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
  admin: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1"/>',
};
const NAV = [
  ["/", "Dashboard", "records", "dashboard"],
  ["/customers.html", "Customers", "customers", "customers"],
  ["/workflows.html", "Workflows", "customers", "workflows"],
  ["/forms.html", "Forms", "customers", "forms"],
  ["/review.html", "Review queue", "review", "review"],
  ["/metrics.html", "Metrics", "metrics", "metrics"],
  ["/admin.html", "Admin", "audit", "admin"],
];
const LOGO = `<span class="logo-mark" aria-hidden="true"><svg width="18" height="18" viewBox="0 0 32 32"><path d="M8 22V12m8 13V7m8 15V12" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" fill="none"/></svg></span>`;

function isHere(href) {
  const p = location.pathname;
  if (href === "/") return p === "/" || p === "/index.html";
  if (href === "/customers.html") return p === href || p === "/call.html" || p === "/record.html";
  return p === href;
}

// Logged-in staff member + the sidebar. Redirects to login if needed.
export async function staffNav() {
  const me = await api("/auth/me");
  if (!document.querySelector("aside.side")) {
    const links = NAV.filter(([, , perm]) => me.permissions.includes(perm))
      .map(([href, label, , icon]) => `<a href="${href}" class="${isHere(href) ? "active" : ""}" ${isHere(href) ? 'aria-current="page"' : ""}>
        <svg viewBox="0 0 24 24" aria-hidden="true">${ICON[icon]}</svg><span>${label}</span></a>`).join("");
    document.body.insertAdjacentHTML("afterbegin", `<aside class="side" id="side" aria-label="Staff pages">
        <a class="logo" href="/">${LOGO}Astra Voice</a>
        <nav class="side-nav">${links}</nav>
        <div class="side-foot">
          <div class="who-am-i"><span class="avatar-s">${esc((me.username[0] || "?").toUpperCase())}</span>
            <span><strong>${esc(me.username)}</strong><small>${esc(me.role)}</small></span></div>
          <button class="btn small" id="logout">Log out</button>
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
    buildDock(me);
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
const APP_COLOR = {
  dashboard: ["#5eead4", "#0e7490"], customers: ["#38bdf8", "#2563eb"], workflows: ["#e879f9", "#7c3aed"],
  forms: ["#fcd34d", "#f97316"], review: ["#6ee7b7", "#059669"], metrics: ["#a5b4fc", "#4338ca"], admin: ["#cbd5e1", "#475569"],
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

function buildDock(me) {
  const p = location.pathname;
  if (p === "/" || p === "/index.html" || p === "/call.html" || (p === "/workflows.html" && param("id"))) return;
  const items = [["/", "Dashboard", null, "dashboard"], ...NAV.slice(1)]
    .filter(([, , perm]) => !perm || me.permissions.includes(perm));
  const dock = document.createElement("nav");
  dock.className = "dock";
  dock.setAttribute("aria-label", "Dock");
  dock.innerHTML = items.map(([href, label, , icon]) => {
    const [a, b] = APP_COLOR[icon];
    return `<a href="${href}" class="dock-item ${isHere(href) ? "running" : ""}" style="--a:${a};--b:${b}" aria-label="${label}">
      <span class="dock-tip">${label}</span><span class="app-icon"><svg viewBox="0 0 24 24" aria-hidden="true">${ICON[icon]}</svg></span></a>`;
  }).join("");
  document.body.appendChild(dock);
  document.body.classList.add("has-dock");
  const els = [...dock.querySelectorAll(".dock-item")];
  if (!STILL) {
    dock.addEventListener("pointermove", (e) => {
      for (const el of els) {
        const r = el.getBoundingClientRect();
        const d = Math.abs(e.clientX - (r.left + r.width / 2));
        el.style.setProperty("--s", (1 + 0.55 * Math.max(0, 1 - d / 140)).toFixed(3));
      }
    });
    dock.addEventListener("pointerleave", () => els.forEach((el) => el.style.setProperty("--s", "1")));
  }
  dock.addEventListener("click", (e) => {
    const a = e.target.closest("a.dock-item");
    if (!a || a.classList.contains("running") || e.metaKey || e.ctrlKey || e.shiftKey) return;
    e.preventDefault();
    a.classList.add("bounce");
    openApp(a.querySelector(".app-icon"), a.getAttribute("href"));
  });
}
