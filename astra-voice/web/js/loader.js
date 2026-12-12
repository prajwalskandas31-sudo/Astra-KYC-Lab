// The page loader: a 3D core (the same violet sphere and three tilted orbits as the backdrop, built from CSS 3D
// transforms so it appears at once, before any library loads) over a blurred page, with a rotating status word.
// It stays until the page's first data has arrived (common.js counts API requests), then fades out.
// Fast pages never see it: it only fades in if loading takes longer than a moment.
const WORDS = ["Warming up Astra", "Tuning the voice", "Gathering customers", "Checking the audit trail", "Untangling languages",
  "Lining up calls", "Polishing records", "Counting callbacks", "Verifying the hash chain", "Waking the phone lines",
  "Brewing insights", "Syncing with the team", "Sorting the queue", "Reading the fine print", "Almost there"];

const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
let shown = null;

export function showLoader() {
  if (shown || document.getElementById("astraLoader")) return;
  const el = document.createElement("div");
  el.id = "astraLoader";
  el.className = "astra-loader";
  el.setAttribute("role", "status");
  el.setAttribute("aria-live", "polite");
  el.innerHTML = `
    <div class="al-stage" aria-hidden="true">
      <div class="al-scene">
        <div class="al-core"></div>
        <div class="al-ring r1"><i></i></div>
        <div class="al-ring r2"><i></i></div>
        <div class="al-ring r3"><i></i></div>
      </div>
      <div class="al-glow"></div>
    </div>
    <p class="al-word"><span id="alWord">${WORDS[0]}</span><b class="al-dots" aria-hidden="true"><i>.</i><i>.</i><i>.</i></b></p>`;
  (document.body || document.documentElement).appendChild(el);
  let last = 0;
  const tick = () => {
    let n;
    do { n = Math.floor(Math.random() * WORDS.length); } while (n === last && WORDS.length > 1);
    last = n;
    const w = document.getElementById("alWord");
    if (!w) return;
    w.classList.remove("in");
    void w.offsetWidth;
    w.textContent = WORDS[n];
    w.classList.add("in");
  };
  shown = { el, timer: still ? null : setInterval(tick, 1300) };
}

export function hideLoader() {
  if (!shown || shown.done) return;
  const { el, timer } = shown;
  clearInterval(timer);
  el.classList.add("out");
  setTimeout(() => el.remove(), 380);
  shown = { el: null, timer: null, done: true };
}

// Hide when the page has loaded and no API request has been in flight for a short moment.
let quietTimer = null;
function maybeDone() {
  clearTimeout(quietTimer);
  if (shown?.done) return;
  quietTimer = setTimeout(() => {
    if ((window.__astraBusy || 0) === 0 && document.readyState === "complete") hideLoader();
  }, 220);
}
showLoader();
window.addEventListener("astra:idle", maybeDone);
window.addEventListener("load", maybeDone);
setTimeout(hideLoader, 12000);   // never trap someone behind the loader if a request hangs
