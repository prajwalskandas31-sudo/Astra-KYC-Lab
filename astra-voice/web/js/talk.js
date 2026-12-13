// A customer's call link (talk.html#<token>): Astra talks with the customer live in their phone's browser.
// Same conversation engine as a phone call (consent, identity, form help, side questions), same turn-taking as
// the staff call page: the customer can talk over Astra at any time and she stops at once and listens.
// No staff login: every request carries the link's signed token, and every request about the call its own key.
import { api, esc, LANG_LABEL } from "./common.js";
import { Voice, canRecognise } from "./voice.js";
import { BargeInDetector } from "./bargein.js";

const $ = (id) => document.getElementById(id);
const TOKEN = decodeURIComponent(location.hash.slice(1));
const LANGS = ["kn", "hi", "en", "ta", "te", "mr", "bn", "gu", "ml", "pa", "or"];
// Yes/no questions: a short pause means the customer has finished.
const QUICK_STEPS = new Set(["form_select", "consent", "helper_check", "confirm_name", "confirm_address", "confirm_correction"]);
const START = {
  en: "📞 Start the call", hi: "📞 कॉल शुरू करें", kn: "📞 ಕರೆ ಪ್ರಾರಂಭಿಸಿ", ta: "📞 அழைப்பைத் தொடங்குங்கள்",
  te: "📞 కాల్ ప్రారంభించండి", mr: "📞 कॉल सुरू करा", bn: "📞 কল শুরু করুন", gu: "📞 કૉલ શરૂ કરો",
  ml: "📞 കോൾ ആരംഭിക്കുക", pa: "📞 ਕਾਲ ਸ਼ੁਰੂ ਕਰੋ", or: "📞 କଲ୍ ଆରମ୍ଭ କରନ୍ତୁ",
};
const FILLER_AFTER_MS = 900;   // a slow answer (the conversation model): say "hmm, okay…" instead of silence
const FILLER = {
  en: "Hmm, okay…", hi: "हम्म, अच्छा…", kn: "ಹ್ಮ್, ಸರಿ…", ta: "ம்ம், சரி…", te: "అలాగా, సరే…", mr: "हं, बरं…",
  bn: "হুম, আচ্ছা…", gu: "હમ્મ, બરાબર…", ml: "ഉം, ശരി…", pa: "ਹਮ, ਅੱਛਾ…", or: "ହଁ, ଆଚ୍ଛା…",
};

let voice, detector, info;
let callId = null, key = null, ended = false, typedOnly = false;
let typedResolve = null, pendingTyped = null, speakingReply = null, earlyAnswer = null;

function banner(html, kind = "") {
  $("banners").insertAdjacentHTML("beforeend", `<div class="banner ${kind}">${html}</div>`);
}

function setOrb(mode, label) {
  $("orb").className = `orb ${mode || ""}`;
  $("state").textContent = label;
}

function bubble(who, html) {
  const div = document.createElement("div");
  div.className = `bubble ${who}`;
  div.innerHTML = html;
  $("chat").appendChild(div);
  $("chat").scrollTop = $("chat").scrollHeight;
  return div;
}

function agentBubble(reply) {
  const say = reply.say;
  const clauses = say.clauses && say.clauses.length ? say.clauses : [say];
  const body = clauses.map((c, i) => `<span data-i="${i}">${esc(c.text)}</span>`).join(" ");
  const en = reply.lang !== "en" && say.en && say.en !== say.text ? `<div class="en">${esc(say.en)}</div>` : "";
  return bubble("agent", `<div>${body}</div>${en}`);
}

function markCut(div, at) {
  div.querySelectorAll("span[data-i]").forEach((el) => { if (Number(el.dataset.i) > at) el.className = "unsaid"; });
}

function talk(path, body) {
  return api(`/talk/${path}`, { method: "POST", body: { token: TOKEN, ...body }, noRedirect: true });
}

function typedAnswer() {
  return new Promise((resolve) => { typedResolve = resolve; });
}

async function getAnswer(reply, afterBargeIn = false, preroll = null) {
  $("interim").textContent = "";
  const typed = typedAnswer();
  if (typedOnly) {
    setOrb("listening", "Type your answer below");
    return typed;
  }
  setOrb("listening", afterBargeIn ? "Go ahead, I'm listening…" : "Listening… speak now");
  const typedWins = typed.then((r) => { voice.cancelListening(); return r; });
  const opts = { quick: QUICK_STEPS.has(reply.step) && !reply.digression, afterBargeIn, writing: Boolean(reply.form?.cur), preroll };
  const spoken = voice.listen(reply.lang, reply.locale, (t) => { $("interim").textContent = t; }, opts)
    .catch(() => {
      banner("Your phone could not use the microphone for speech. Please type your answers below.", "bad");
      typedOnly = true;
      setOrb("listening", "Type your answer below");
      return typedWins;
    });
  const result = await Promise.race([spoken, typedWins]);
  if (result.cancelled) return typedWins;
  return result;
}

async function run(reply) {
  while (!ended) {
    const div = agentBubble(reply);
    voice.slow = Boolean(reply.slow);
    if (reply.barge_in === false && detector.mode !== "off") detector.mode = "off";   // too much background noise
    setOrb("speaking", "Astra is speaking… (you can interrupt)");
    if (detector.ready && detector.mode !== "off" && !reply.ended) detector.arm();
    speakingReply = reply;
    earlyAnswer = null;
    const spoken = await voice.speak(reply.say, reply.lang);
    speakingReply = null;
    detector.disarm();
    if (ended) return;
    if (reply.ended) return finish(reply);
    if (spoken.interrupted) markCut(div, spoken.at);

    let ans;
    if (pendingTyped) { ans = pendingTyped; pendingTyped = null; }
    else if (earlyAnswer && spoken.interrupted) ans = await earlyAnswer;
    else ans = await getAnswer(reply, spoken.interrupted);
    earlyAnswer = null;
    if (ended) return;
    const text = (ans.text || "").trim();
    const mine = bubble("me", text ? esc(text) : "<em>(silence)</em>");
    setOrb("thinking", "…");
    $("interim").textContent = "";
    let filler = null;
    const fillerTimer = text && !voice.captionsOnly
      ? setTimeout(() => { filler = voice.speak({ text: FILLER[reply.lang] || FILLER.en, roman: "Hmm, okay…", en: "" }, reply.lang).catch(() => {}); }, FILLER_AFTER_MS)
      : null;
    try {
      reply = await talk("turn", { call_id: callId, key, text, confidence: ans.confidence ?? null, silence: !text,
                                   interrupted_at: spoken.interrupted ? spoken.at : null });
    } catch (e) {
      clearTimeout(fillerTimer);
      banner(`Sorry, the call could not continue (${esc(e.message)}). Please try the link again.`, "bad");
      return finish(null);
    }
    clearTimeout(fillerTimer);
    if (filler) await filler;
    if (reply.private) mine.textContent = "[number said aloud: not stored]";
  }
}

function finish(reply) {
  ended = true;
  detector?.stop();
  voice?.stopSpeaking();
  voice?.cancelListening();
  typedResolve?.({ cancelled: true });
  $("during").hidden = true;
  $("after").hidden = false;
  if (reply?.status) $("byeText").textContent = `The call has ended (${reply.status}). Thank you for your time. You can close this page.`;
}

async function start() {
  $("start").disabled = true;
  const lang = $("lang").value;
  voice = new Voice(info.voice);
  voice.endpoints = { tts: "/api/talk/tts", stt: "/api/talk/stt" };
  voice.unlock();   // inside the tap: phones only play sound that a tap started
  detector = new BargeInDetector();
  detector.mode = "speaker";
  detector.onBargeIn = () => {
    const reply = speakingReply;
    const preroll = detector.takePreroll();
    if (!voice.interrupt()) return;
    setOrb("listening", "Go ahead, I'm listening…");
    if (reply && !reply.ended && !typedOnly && !pendingTyped) earlyAnswer = getAnswer(reply, true, preroll);
  };
  if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
    typedOnly = true;
  } else if (!(await detector.start())) {
    banner("The microphone is blocked. Allow it in your browser's site settings and reload, or type your answers below.", "bad");
    typedOnly = true;
  } else if (info.voice !== "sarvam" && !canRecognise) {
    banner("This browser cannot recognise speech. Open the link in Chrome, or type your answers below.");
    typedOnly = true;
  }
  let first;
  try {
    first = await talk("start", { language: lang });
  } catch (e) {
    banner(esc(e.message), "bad");
    $("start").disabled = false;
    detector.stop();
    return;
  }
  callId = first.call_id;
  key = first.key;
  voice.callId = callId;
  voice.extra = { token: TOKEN, key };
  $("intro").hidden = true;
  $("during").hidden = false;
  run(first);
}

function hangUp() {
  if (ended) return;
  if (callId) talk("hangup", { call_id: callId, key }).catch(() => {});
  finish(null);
}

$("start").addEventListener("click", start);
$("hangup").addEventListener("click", hangUp);
$("lang").addEventListener("change", () => { $("start").textContent = START[$("lang").value] || START.en; });
$("typebox").addEventListener("submit", (e) => {
  e.preventDefault();
  const v = $("typed").value.trim();
  if (!v) return;
  $("typed").value = "";
  if (voice?.speaking) {   // typed while Astra talks: that interrupts her too
    pendingTyped = { text: v, confidence: null };
    voice.interrupt();
    return;
  }
  typedResolve?.({ text: v, confidence: null });
});
// Closing the tab ends the call, so the record says so instead of waiting.
window.addEventListener("pagehide", () => {
  if (!callId || ended) return;
  fetch("/api/talk/hangup", { method: "POST", keepalive: true, headers: { "Content-Type": "application/json", "X-Astra": "1" },
                              body: JSON.stringify({ token: TOKEN, call_id: callId, key }) }).catch(() => {});
});

(async function init() {
  $("lang").innerHTML = LANGS.map((l) => `<option value="${l}">${esc(LANG_LABEL[l] || l)}</option>`).join("");
  if (!TOKEN) {
    $("what").textContent = "This link is incomplete. Please open the full link from your message.";
    return;
  }
  try {
    info = await talk("info", {});
  } catch (e) {
    $("what").textContent = e.message;
    return;
  }
  $("biz").textContent = info.business;
  $("hello").textContent = info.first_name ? `Hello ${info.first_name}` : "Hello";
  $("what").textContent = info.flow === "form"
    ? `${info.business} invites you to talk with Astra, our voice assistant. She will help you fill in your form, box by box, in your language.`
    : `${info.business} invites you to talk with Astra, our voice assistant, to confirm your KYC details. It takes about two minutes.`;
  if (!info.calls_left) {
    banner("This link has been used for all its calls. Please ask us for a new one.", "bad");
    return;
  }
  if (info.language === "auto") {   // the language of the customer's area, chosen on the server
    $("lang").insertAdjacentHTML("afterbegin", `<option value="auto">${esc(LANG_LABEL.auto)}</option>`);
  }
  const lang = info.language === "auto" || LANGS.includes(info.language) ? info.language : "en";
  $("lang").value = lang;
  $("start").textContent = START[lang] || START.en;
  $("start").disabled = false;
})();
