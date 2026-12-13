// Astra's immersive layer: 3D backdrop + glass UI micro-interactions.
// Loaded by every page. The 3D backdrop is always on (there is no switch); it still respects the
// system "reduce motion" setting, which keeps the scene still.
import "./loader.js";   // the 3D page loader, first, so it covers the page while data loads
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
const root = document.documentElement;
root.classList.add("immersive");
if (reduced) root.classList.add("fx-still");
try { localStorage.removeItem("astra.fx"); } catch { /* storage blocked: nothing to forget */ }   // old "3D off" choice

const PAGE = location.pathname.replace(/^\/|\.html$/g, "") || "index";

// ---------------------------------------------------------------- clean page changes
// Close pop-ups, the bell panel and Dock stacks before the page is put away, so neither the page-change
// animation nor the browser's Back/Forward cache ever shows them half-drawn over another page.
function tidyAway() {
  document.querySelectorAll("dialog[open]").forEach((d) => d.close());
  document.querySelectorAll(".bell-panel:not([hidden]), .dock-stack:not([hidden])").forEach((el) => { el.hidden = true; });
  document.querySelectorAll(".side-group.open").forEach((g) => g.classList.remove("open"));
  document.querySelectorAll("[aria-expanded='true']").forEach((b) => b.setAttribute("aria-expanded", "false"));
}
const traversing = (nav) => ["traverse", "reload"].includes(nav?.navigationType);
// leaving: tidy first (the outgoing snapshot is taken after this); Back/Forward/Reload swap instantly
window.addEventListener("pageswap", (e) => {
  tidyAway();
  if (e.viewTransition && traversing(e.activation)) e.viewTransition.skipTransition();
});
window.addEventListener("pagehide", tidyAway);
// arriving by Back/Forward/Reload: no cross-fade, so two pages never show at once
window.addEventListener("pagereveal", (e) => {
  if (e.viewTransition && traversing(window.navigation?.activation)) e.viewTransition.skipTransition();
});
window.addEventListener("pageshow", (e) => { if (e.persisted) tidyAway(); });

function ready(fn) {
  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", fn) : fn();
}

// ---------------------------------------------------------------- where the 3D core sits
function coreSlot() {
  if (PAGE === "call") return;                         // the call screen pins it behind the mic
  const hero = document.querySelector(".login-hero");
  if (hero) {                                          // login: a showcase space above the title
    const slot = document.createElement("div");
    slot.className = "core-slot login-core";
    slot.setAttribute("aria-hidden", "true");
    slot.dataset.coreAnchor = "";
    slot.dataset.coreFit = "0.4";
    hero.prepend(slot);
    return;
  }
  const h1 = document.querySelector("main > h1");
  if (!h1) return;
  const slot = document.createElement("div");
  slot.className = "core-slot";
  slot.setAttribute("aria-hidden", "true");
  slot.dataset.coreAnchor = "";
  slot.dataset.coreFit = "0.46";
  h1.before(slot);
  const main = document.querySelector("main");
  main.classList.add("has-core");
  // follow the title down when banners appear above it
  const align = () => slot.style.setProperty("--core-top", `${Math.max(0, h1.offsetTop - 14)}px`);
  align();
  new ResizeObserver(align).observe(main);
}

// ---------------------------------------------------------------- per-element effects
const TILT = ".stat, .phone, .login-card, .rec-grid > .card, .hero-chip";
const LIGHT = ".card, .stat, .phone";
const REVEAL = "main h1, main .lede, .card, .stat, .phone, .hero-chip";

const io = "IntersectionObserver" in window ? new IntersectionObserver((entries) => {
  for (const e of entries) if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
}, { threshold: 0.08 }) : null;

let staggerAt = 0, staggerN = 0;
function enhance(rootEl) {
  const pick = (sel) => [...(rootEl.matches?.(sel) ? [rootEl] : []), ...rootEl.querySelectorAll(sel)];

  const now = performance.now();
  if (now - staggerAt > 400) staggerN = 0;
  staggerAt = now;
  for (const el of pick(REVEAL)) {
    if (el.dataset.fxReveal) continue;
    el.dataset.fxReveal = "1";
    el.classList.add("reveal");
    el.style.setProperty("--d", `${Math.min(staggerN++, 10) * 55}ms`);
    io ? io.observe(el) : el.classList.add("in");
  }
  for (const el of pick(LIGHT)) bindLight(el);
  for (const el of pick(TILT)) bindTilt(el);
  for (const el of pick(".stat .n")) countUp(el);
}

function bindLight(el) {
  if (el.dataset.fxLight) return;
  el.dataset.fxLight = "1";
  el.addEventListener("pointermove", (e) => {
    const r = el.getBoundingClientRect();
    el.style.setProperty("--mx", `${e.clientX - r.left}px`);
    el.style.setProperty("--my", `${e.clientY - r.top}px`);
  }, { passive: true });
}

function bindTilt(el) {
  if (el.dataset.fxTilt || matchMedia("(pointer: coarse)").matches) return;
  el.dataset.fxTilt = "1";
  el.classList.add("tilt");
  const max = el.classList.contains("phone") ? 4 : 9;
  el.addEventListener("pointermove", (e) => {
    const r = el.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5;
    el.style.setProperty("--ry", `${(x * max).toFixed(2)}deg`);
    el.style.setProperty("--rx", `${(-y * max).toFixed(2)}deg`);
    el.classList.add("tilting");
  }, { passive: true });
  el.addEventListener("pointerleave", () => {
    el.style.setProperty("--rx", "0deg");
    el.style.setProperty("--ry", "0deg");
    el.classList.remove("tilting");
  });
}

// Stat numbers count up the first time they appear.
function countUp(el) {
  if (el.dataset.fxCount) return;
  el.dataset.fxCount = "1";
  const m = /^(\D*)(\d+)(.*)$/.exec(el.textContent.trim());
  if (!m) return;
  const [, pre, num, post] = m, end = Number(num);
  if (!end) return;
  const t0 = performance.now(), dur = 900;
  const step = (t) => {
    const p = Math.min((t - t0) / dur, 1), e = 1 - Math.pow(1 - p, 3);
    if (!el.isConnected) return;
    el.textContent = `${pre}${Math.round(end * e)}${post}`;
    if (p < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

// Start last, so every helper above is defined.
ready(() => {
  document.body.dataset.page = PAGE;
  coreSlot();
  import("/js/scene3d.js")
    .then((m) => m.startScene({ reducedMotion: reduced }))
    .catch((e) => console.warn("3D scene unavailable:", e));
  if (reduced) return;
  enhance(document.body);
  // pages render their content after loading data: enhance new cards as they appear
  new MutationObserver((muts) => {
    for (const m of muts) for (const n of m.addedNodes) if (n.nodeType === 1) enhance(n);
  }).observe(document.querySelector("main") || document.body, { childList: true, subtree: true });
});
