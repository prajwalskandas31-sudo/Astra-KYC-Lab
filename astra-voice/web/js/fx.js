// Astra's immersive layer: 3D backdrop + glass UI micro-interactions.
// Loaded by every page. Off switch: the "3D" button in the header (remembered),
// and it respects the system "reduce motion" setting.
const KEY = "astra.fx";
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
const on = localStorage.getItem(KEY) !== "off";
const root = document.documentElement;
root.classList.add("immersive");
if (!on) root.classList.add("fx-off");
if (reduced) root.classList.add("fx-still");

const PAGE = location.pathname.replace(/^\/|\.html$/g, "") || "index";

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

// ---------------------------------------------------------------- header switch
function toggleButton() {
  const top = document.querySelector("header.top");
  if (!top || top.querySelector(".fx-toggle")) return;
  const b = document.createElement("button");
  b.className = "btn small fx-toggle";
  b.type = "button";
  b.title = on ? "Turn the 3D background off (for slower computers)" : "Turn the 3D background on";
  b.setAttribute("aria-pressed", String(on));
  b.textContent = on ? "3D on" : "3D off";
  b.addEventListener("click", () => {
    localStorage.setItem(KEY, on ? "off" : "on");
    location.reload();
  });
  top.appendChild(b);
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
  toggleButton();
  if (on) coreSlot();
  if (on) {
    import("/js/scene3d.js")
      .then((m) => m.startScene({ reducedMotion: reduced }))
      .catch((e) => console.warn("3D scene unavailable:", e));
  }
  if (reduced) return;
  enhance(document.body);
  // pages render their content after loading data: enhance new cards as they appear
  new MutationObserver((muts) => {
    for (const m of muts) for (const n of m.addedNodes) if (n.nodeType === 1) enhance(n);
  }).observe(document.querySelector("main") || document.body, { childList: true, subtree: true });
});
