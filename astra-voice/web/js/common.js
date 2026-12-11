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
    parts.push(`<div class="banner info">Demo mode: browser speech recognition and voice, no API keys needed. Use Chrome or Edge (Edge has natural Kannada, Hindi, Tamil and Telugu voices) and allow the microphone when asked.</div>`);
  } else if (p.active === "sarvam") {
    parts.push(`<div class="banner info">Voice provider: Sarvam AI (Indic speech-to-text and text-to-speech).</div>`);
  }
  el.innerHTML = parts.join("");
}

export function param(name) {
  return new URLSearchParams(location.search).get(name);
}

const NAV = [
  ["/", "Customers", "customers"],
  ["/forms.html", "Forms", "customers"],
  ["/review.html", "Review queue", "review"],
  ["/metrics.html", "Metrics", "metrics"],
  ["/admin.html", "Admin", "audit"],
];

// Logged-in staff member + top navigation. Redirects to login if needed.
export async function staffNav() {
  const me = await api("/auth/me");
  const top = document.querySelector("header.top");
  if (top && !top.querySelector(".nav")) {
    const links = NAV.filter(([, , perm]) => me.permissions.includes(perm))
      .map(([href, label]) => `<a href="${href}" class="${location.pathname === href || (href === "/" && location.pathname === "/index.html") ? "active" : ""}">${label}</a>`).join("");
    top.querySelector(".spacer")?.insertAdjacentHTML("beforebegin", `<nav class="nav" aria-label="Staff pages">${links}</nav>`);
    top.insertAdjacentHTML("beforeend",
      `<span class="who-am-i sub">${esc(me.username)} · ${esc(me.role)}</span><button class="btn small" id="logout">Log out</button>`);
    if (me.demo_mode) {
      top.insertAdjacentHTML("afterend", `<div class="demo-strip">Demo mode: sample data, not for production. No API keys needed; real phone calls and SMS are off until provider keys are set.</div>`);
    }
    document.getElementById("logout").addEventListener("click", async () => {
      await api("/auth/logout", { method: "POST", noRedirect: true }).catch(() => {});
      location.href = "/login.html";
    });
  }
  return me;
}
