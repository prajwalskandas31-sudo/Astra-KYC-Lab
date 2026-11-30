import { api, esc, pill, param, loadConfig, providerBanner, staffNav, fmtTime } from "./common.js";
import { Voice, canRecognise } from "./voice.js";

const $ = (id) => document.getElementById(id);
const STEP_GROUP = {
  consent: "consent", helper_check: "consent", dob: "identity", pan: "identity", otp: "identity",
  confirm_name: "name", capture_name: "name", confirm_address: "address", capture_address: "address",
  ended: "done",
};
const ORDER = ["consent", "identity", "name", "address", "done"];
const LANG_NAME = { kn: "Kannada", hi: "Hindi", en: "English", ta: "Tamil", te: "Telugu" };
const TRY = {
  kn: ["ಹೌದು", "ಇಲ್ಲ, 21 MG Road, Hubli", "ಮನುಷ್ಯರ ಜೊತೆ ಮಾತಾಡಬೇಕು", "Hindi mein baat karo"],
  hi: ["हाँ जी", "नहीं, मेरा पता 21 MG Road है", "किसी इंसान से बात कराइए", "ಕನ್ನಡದಲ್ಲಿ ಮಾತಾಡಿ"],
  en: ["Yes", "No, it's 21 MG Road, Hubli", "Talk to a person", "Speak in Kannada"],
  ta: ["ஆமாம்", "இல்லை, 21 MG Road, Chennai", "ஒரு மனிதரிடம் பேச வேண்டும்", "English please"],
  te: ["అవును", "కాదు, 21 MG Road, Hyderabad", "మనిషితో మాట్లాడాలి", "English please"],
};
const MORE = {
  kn: ["ನಿಲ್ಲಿಸಿ", "ಆಮೇಲೆ ಕರೆ ಮಾಡಿ", "ನಿಧಾನವಾಗಿ ಹೇಳಿ", "ಹೌದು, ನನ್ನ ಮಗ"],
  hi: ["बंद करो", "बाद में कॉल करो", "धीरे बोलिए", "हाँ, मेरा बेटा"],
  en: ["Stop", "Call me later", "Please speak slowly", "Yes, my son is helping"],
  ta: ["நிறுத்துங்கள்", "பிறகு அழையுங்கள்", "மெதுவாக பேசுங்கள்", "ஆமாம், என் மகன்"],
  te: ["ఆపండి", "తర్వాత కాల్ చేయండి", "నెమ్మదిగా మాట్లాడండి", "అవును, నా కొడుకు"],
};

let customer = null, cfg = null, voice = null, callId = null;
let active = false, ended = false, typedOnly = false, typedResolve = null;
let startedAt = 0, tick = 0;
const notified = new Set();

function setOrb(mode, label) {
  $("orb").className = `orb ${mode || ""}`;
  $("state").textContent = label;
}

function banner(html, kind = "warn", key = html) {
  if (notified.has(key)) return;
  notified.add(key);
  $("banners").insertAdjacentHTML("beforeend", `<div class="banner ${kind}">${html}</div>`);
}

function setStep(step, previous) {
  const group = STEP_GROUP[step] || previous;
  const idx = ORDER.indexOf(group);
  document.querySelectorAll("#steps span").forEach((el) => {
    const i = ORDER.indexOf(el.dataset.s);
    el.className = i < idx || (group === "done" && i === idx) ? "done" : i === idx ? "now" : "";
  });
  return group;
}

function addBubble(who, html) {
  const div = document.createElement("div");
  div.className = `bubble ${who}`;
  div.innerHTML = html;
  $("chat").appendChild(div);
  $("chat").scrollTop = $("chat").scrollHeight;
  return div;
}

function agentBubble({ say, lang }) {
  const showEn = lang !== "en" && say.en && say.en !== say.text;
  addBubble("agent", `<div class="meta">Astra · ${esc(LANG_NAME[lang] || lang)}</div><div>${esc(say.text)}</div>${showEn ? `<div class="en">EN: ${esc(say.en)}</div>` : ""}`);
}

function warnIfNoNativeVoice(lang) {
  if (voice.captionsOnly) {
    banner("No text-to-speech voices are available in this browser, so Astra's lines are shown as captions. Microsoft Edge or Chrome on Windows/macOS have built-in voices.", "warn", "captions");
    return;
  }
  if (lang === "en" || cfg.provider.active === "sarvam" || voice.hasNativeVoice(lang)) return;
  banner(`This browser has no ${LANG_NAME[lang]} voice, so Astra speaks romanised ${LANG_NAME[lang]} with an Indian-English voice and shows native-script captions. Microsoft Edge includes natural Kannada and Hindi voices, or set <code>SARVAM_API_KEY</code>.`, "info", `voice-${lang}`);
}

function startTimer() {
  startedAt = Date.now();
  tick = setInterval(() => {
    const s = Math.floor((Date.now() - startedAt) / 1000);
    $("timer").textContent = `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
  }, 500);
}

function typedAnswer() {
  return new Promise((resolve) => { typedResolve = resolve; });
}

const MIC_HELP = {
  "not-allowed": "Microphone access is blocked. Click the lock icon in the address bar, allow the microphone and reload. Until then, type the customer's answers below.",
  "audio-capture": "No microphone was found. Connect one and reload, or type the customer's answers below.",
  "network": "The browser's speech service could not be reached (Chrome needs internet for speech recognition). Type the customer's answers below.",
  "unsupported": "This browser has no speech recognition. Use Chrome or Edge for voice, or type the answers below.",
  "service-not-allowed": "The browser blocked its speech service. Use Chrome or Edge on http://localhost:3000, or type answers below.",
};

async function getAnswer(reply) {
  $("interim").textContent = "";
  const typed = typedAnswer();
  if (typedOnly) {
    setOrb("listening", "Waiting for the typed answer…");
    return typed;
  }
  setOrb("listening", "Listening… speak now");
  const typedWins = typed.then((r) => { voice.cancelListening(); return r; });
  const spoken = voice.listen(reply.lang, reply.locale, (t) => { $("interim").textContent = t; })
    .catch((err) => {
      banner(MIC_HELP[err.message] || `Speech recognition error (${esc(err.message)}). Type the customer's answers below.`, "bad", "mic");
      typedOnly = true;
      setOrb("listening", "Waiting for the typed answer…");
      return typedWins;
    });
  const result = await Promise.race([spoken, typedWins]);
  if (result.cancelled) return typedWins; // listening stopped because the user typed (or hung up)
  return result;
}

async function runCall(reply) {
  let group = "consent";
  while (!ended) {
    agentBubble(reply);
    voice.slow = Boolean(reply.slow);
    group = setStep(reply.step, group);
    if (reply.step === "otp") showSms();
    warnIfNoNativeVoice(reply.lang);
    setOrb("speaking", "Astra is speaking…");
    await voice.speak(reply.say, reply.lang);
    if (ended) return;
    if (reply.ended) return finishCall(reply.status);

    const ans = await getAnswer(reply);
    if (ended) return;
    const text = (ans.text || "").trim();
    const bubble = addBubble("customer", `<div class="meta">Customer</div><div>${text ? esc(text) : "<em>(silence)</em>"}</div>`);
    setOrb("thinking", "Understanding…");
    $("interim").textContent = "";
    try {
      reply = await api(`/calls/${callId}/turn`, {
        method: "POST",
        body: { text, confidence: ans.confidence ?? null, silence: !text },
      });
    } catch (e) {
      banner(`The server could not process that answer (${esc(e.message)}). The call record so far is saved.`, "bad", "server");
      return finishCall();
    }
    if (ended) return;
    if (reply.note) bubble.insertAdjacentHTML("beforeend", `<div class="note">→ ${esc(reply.note)}</div>`);
  }
}

function finishCall(status) {
  ended = true;
  active = false;
  clearInterval(tick);
  voice.stopSpeaking();
  voice.cancelListening();
  typedResolve?.({ cancelled: true });
  $("during").hidden = true;
  $("after").hidden = false;
  $("typed").disabled = $("send").disabled = true;
  $("recordLink").href = `/record.html?id=${encodeURIComponent(callId)}`;
  setOrb("", "Call ended");
  $("interim").innerHTML = status ? `Final status: ${pill(status)}` : "";
  setStep("ended");
}

async function start() {
  $("start").disabled = true;
  $("lang").disabled = true;
  // Ask for the mic up front so permission problems show before the call starts.
  if (!typedOnly && navigator.mediaDevices?.getUserMedia) {
    try {
      const s = await navigator.mediaDevices.getUserMedia({ audio: true });
      s.getTracks().forEach((t) => t.stop());
    } catch (e) {
      banner(MIC_HELP[e && e.name === "NotFoundError" ? "audio-capture" : "not-allowed"], "bad", "mic");
      typedOnly = true;
    }
  }
  await voice.voicesReady();
  let reply;
  try {
    reply = await api("/calls", { method: "POST", body: { customer_id: customer.id, language: $("lang").value } });
  } catch (e) {
    banner(`Could not start the call: ${esc(e.message)}`, "bad", "start");
    $("start").disabled = $("lang").disabled = false;
    return;
  }
  callId = reply.call_id;
  voice.callId = callId;
  active = true;
  $("pre").hidden = true;
  $("during").hidden = false;
  $("typed").disabled = $("send").disabled = false;
  startTimer();
  runCall(reply);
}

async function hangUp() {
  if (!active) return;
  active = false;
  ended = true; // stops runCall at its next checkpoint
  voice.stopSpeaking();
  voice.cancelListening();
  typedResolve?.({ cancelled: true });
  let status;
  try { status = (await api(`/calls/${callId}/hangup`, { method: "POST" })).status; } catch {}
  finishCall(status);
}

function renderCheat() {
  const t = TRY[$("lang").value];
  const m = MORE[$("lang").value];
  $("cheatBody").innerHTML = `
    <dl class="kv">
      <dt>Date of birth</dt><dd>${esc(customer.date_of_birth)}</dd>
      <dt>PAN last 4</dt><dd>${esc(customer.pan_last4)}</dd>
      <dt>Name</dt><dd>${esc(customer.name)}</dd>
      <dt>Address</dt><dd>${esc(customer.address)}</dd>
    </dl>
    <p style="margin:10px 0 4px"><strong>Try saying:</strong></p>
    <ul style="margin:0;padding-left:18px">
      <li>Consent: “${esc(t[0])}”</li>
      <li>A wrong date of birth, to get the PAN fallback</li>
      <li>A correction at the address step: “${esc(t[1])}”</li>
      <li>Handoff at any time: “${esc(t[2])}”</li>
      <li>Switch language: “${esc(t[3])}”</li>
      <li>“Can you repeat that?” repeats the question; gibberish gets a simpler question, then yes/no options</li>
      <li>Stay silent for 6 s twice in a row: the call ends as No answer</li>
      <li>Any time: “${esc(m[0])}” (stop) · “${esc(m[1])}” (callback) · “${esc(m[2])}” (slower)</li>
      <li>Helper question: “${esc(m[3])}” records an assisted call</li>
      <li>After the date of birth, read the 4-digit code from the <strong>Customer's phone</strong> panel</li>
    </ul>`;
}

$("start").addEventListener("click", start);
$("phone").addEventListener("click", phoneCall);
$("lang").addEventListener("change", renderCheat);
$("hangup").addEventListener("click", hangUp);
$("skip").addEventListener("click", () => voice.stopSpeaking());
$("typebox").addEventListener("submit", (e) => {
  e.preventDefault();
  const v = $("typed").value.trim();
  if (!v || !typedResolve) return;
  $("typed").value = "";
  const r = typedResolve;
  typedResolve = null;
  r({ text: v, confidence: null });
});
// Closing the tab mid-call still saves the call (as No answer, for retry).
window.addEventListener("pagehide", () => {
  if (active && callId) {
    fetch(`/api/calls/${encodeURIComponent(callId)}/hangup`, { method: "POST", keepalive: true, headers: { "X-Astra": "1" } }).catch(() => {});
  }
});

async function showSms() {
  $("smsCard").hidden = false;
  setTimeout(() => $("smsCard").scrollIntoView({ block: "nearest", behavior: "smooth" }), 400);
  try {
    const msgs = await api(`/calls/${encodeURIComponent(callId)}/sms`);
    $("smsBody").innerHTML = msgs.length ? msgs.map((m) => `<div class="sms"><div class="meta">${esc(m.to)} · ${esc(fmtTime(m.at))}</div>${esc(m.body)}</div>`).join("")
      : `<p class="sub">This deployment sends real SMS (${esc(cfg.sms.provider)}). The code went to the customer's phone.</p>`;
  } catch (e) { $("smsBody").textContent = e.message; }
}

async function phoneCall() {
  $("phone").disabled = true;
  try {
    const r = await api("/calls", { method: "POST", body: { customer_id: customer.id, language: $("lang").value, channel: "phone" } });
    banner(`Dialling ${esc(customer.phone)} via ${esc(r.channel)}. The conversation runs on the phone; <a href="/record.html?id=${encodeURIComponent(r.call_id)}">open the live record</a>.`, "info", "phone");
  } catch (e) {
    banner(`Phone call failed: ${esc(e.message)}`, "bad", "phonefail");
    $("phone").disabled = false;
  }
}

(async function init() {
  await staffNav();
  cfg = await loadConfig();
  $("phone").hidden = !cfg.telephony?.ready;
  providerBanner(cfg, $("banners"));
  voice = new Voice(cfg.provider.active);
  voice.onNotice = (msg) => banner(esc(msg), "info", msg);
  if (!window.isSecureContext) {
    banner(`The microphone only works on <strong>http://localhost:3000</strong> or HTTPS. This page is open on <code>${esc(location.origin)}</code>, so answers must be typed. Open it on localhost for voice.`, "bad", "insecure");
    typedOnly = true;
  } else if (!canRecognise && cfg.provider.active !== "sarvam") {
    banner(MIC_HELP.unsupported, "warn", "unsupported");
    typedOnly = true;
  }
  const id = param("customer");
  try {
    customer = await api(`/customers/${encodeURIComponent(id || "-")}`);
  } catch {
    $("who").textContent = "Customer not found";
    $("start").disabled = true;
    banner(`Customer not found. <a href="/">Back to the dashboard</a>.`, "bad", "nf");
    return;
  }
  $("who").textContent = customer.name;
  $("num").textContent = customer.phone;
  $("avatar").textContent = customer.name.split(/\s+/).map((w) => w[0]).join("").slice(0, 2).toUpperCase();
  $("lang").value = customer.language;
  renderCheat();
})();
