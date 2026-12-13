import { api, esc, pill, param, loadConfig, providerBanner, staffNav, fmtTime } from "./common.js";
import { Voice, canRecognise } from "./voice.js";
import { BargeInDetector, BARGE_MODES } from "./bargein.js";

const $ = (id) => document.getElementById(id);
const STEP_GROUP = {
  consent: "consent", helper_check: "consent", dob: "identity", pan: "identity", otp: "identity",
  confirm_name: "name", capture_name: "name", confirm_address: "address", capture_address: "address",
  menu: "menu", form_select: "form", form_fill: "fill", ended: "done",
};
const KYC_ORDER = ["consent", "identity", "name", "address", "done"];
let ORDER = param("flow") === "form" ? ["menu", "form", "fill", "done"] : KYC_ORDER;
// Yes/no questions: a short pause means the customer has finished.
const QUICK_STEPS = new Set(["form_select", "consent", "helper_check", "confirm_name", "confirm_address", "confirm_correction"]);
// What a person says while thinking about a reply. Spoken only when the server takes
// longer than FILLER_AFTER_MS (in practice: a conversation-model turn), so Astra is never
// silent for long. Needs the same native-speaker review as the other lines.
const FILLER_AFTER_MS = 900;
const FILLER = {
  en: { text: "Hmm, okay…", roman: "Hmm, okay…" },
  hi: { text: "हम्म, अच्छा…", roman: "Hmm, achha…" },
  kn: { text: "ಹ್ಮ್, ಸರಿ…", roman: "Hmm, sari…" },
  ta: { text: "ம்ம், சரி…", roman: "Mm, sari…" },
  te: { text: "అలాగా, సరే…", roman: "Alaaga, sare…" },
  mr: { text: "हं, बरं…", roman: "Hm, bara…" },
  bn: { text: "হুম, আচ্ছা…", roman: "Hum, achchha…" },
  gu: { text: "હમ્મ, બરાબર…", roman: "Hmm, barabar…" },
  ml: { text: "ഉം, ശരി…", roman: "Um, shari…" },
  pa: { text: "ਹਮ, ਅੱਛਾ…", roman: "Hm, achha…" },
  or: { text: "ହଁ, ଆଚ୍ଛା…", roman: "Han, achha…" },
};
const LANG_NAME = { kn: "Kannada", hi: "Hindi", en: "English", ta: "Tamil", te: "Telugu",
                    mr: "Marathi", bn: "Bengali", gu: "Gujarati", ml: "Malayalam", pa: "Punjabi", or: "Odia" };
const TRY = {
  kn: ["ಹೌದು", "ಇಲ್ಲ, 21 MG Road, Hubli", "ಮನುಷ್ಯರ ಜೊತೆ ಮಾತಾಡಬೇಕು", "Hindi mein baat karo"],
  hi: ["हाँ जी", "नहीं, मेरा पता 21 MG Road है", "किसी इंसान से बात कराइए", "ಕನ್ನಡದಲ್ಲಿ ಮಾತಾಡಿ"],
  en: ["Yes", "No, it's 21 MG Road, Hubli", "Talk to a person", "Speak in Kannada"],
  ta: ["ஆமாம்", "இல்லை, 21 MG Road, Chennai", "ஒரு மனிதரிடம் பேச வேண்டும்", "English please"],
  te: ["అవును", "కాదు, 21 MG Road, Hyderabad", "మనిషితో మాట్లాడాలి", "English please"],
  mr: ["होय", "नाही, माझा पत्ता 21 MG Road, Pune आहे", "माणसाशी बोलायचे आहे", "Hindi mein baat karo"],
  bn: ["হ্যাঁ", "না, আমার ঠিকানা 21 MG Road, Kolkata", "একজন মানুষের সাথে কথা বলতে চাই", "English please"],
  gu: ["હા", "ના, મારું સરનામું 21 MG Road, Ahmedabad છે", "કોઈ માણસ સાથે વાત કરવી છે", "Hindi mein baat karo"],
  ml: ["അതെ", "അല്ല, എന്റെ വിലാസം 21 MG Road, Kochi ആണ്", "ഒരു ജീവനക്കാരനോട് സംസാരിക്കണം", "English please"],
  pa: ["ਹਾਂ ਜੀ", "ਨਹੀਂ, ਮੇਰਾ ਪਤਾ 21 MG Road, Ludhiana ਹੈ", "ਕਿਸੇ ਬੰਦੇ ਨਾਲ ਗੱਲ ਕਰਾਓ", "Hindi mein baat karo"],
  or: ["ହଁ", "ନା, ମୋ ଠିକଣା 21 MG Road, Bhubaneswar", "ଜଣେ କର୍ମଚାରୀଙ୍କ ସହ କଥା ହେବି", "English please"],
};
const MORE = {
  kn: ["ನಿಲ್ಲಿಸಿ", "ಆಮೇಲೆ ಕರೆ ಮಾಡಿ", "ನಿಧಾನವಾಗಿ ಹೇಳಿ", "ಹೌದು, ನನ್ನ ಮಗ"],
  hi: ["बंद करो", "बाद में कॉल करो", "धीरे बोलिए", "हाँ, मेरा बेटा"],
  en: ["Stop", "Call me later", "Please speak slowly", "Yes, my son is helping"],
  ta: ["நிறுத்துங்கள்", "பிறகு அழையுங்கள்", "மெதுவாக பேசுங்கள்", "ஆமாம், என் மகன்"],
  te: ["ఆపండి", "తర్వాత కాల్ చేయండి", "నెమ్మదిగా మాట్లాడండి", "అవును, నా కొడుకు"],
  mr: ["कॉल बंद करा", "नंतर कॉल करा", "हळू बोला", "होय, माझा मुलगा"],
  bn: ["কল বন্ধ করুন", "পরে ফোন করুন", "আস্তে বলুন", "হ্যাঁ, আমার ছেলে"],
  gu: ["બંધ કરો", "પછી કૉલ કરો", "ધીમે બોલો", "હા, મારો દીકરો"],
  ml: ["നിർത്തൂ", "പിന്നെ വിളിക്കൂ", "പതുക്കെ പറയൂ", "അതെ, എന്റെ മകൻ"],
  pa: ["ਕਾਲ ਬੰਦ ਕਰੋ", "ਬਾਅਦ ਵਿੱਚ ਕਾਲ ਕਰੋ", "ਹੌਲੀ ਬੋਲੋ", "ਹਾਂ, ਮੇਰਾ ਪੁੱਤ"],
  or: ["ବନ୍ଦ କରନ୍ତୁ", "ପରେ କଲ୍ କରନ୍ତୁ", "ଧୀରେ କୁହନ୍ତୁ", "ହଁ, ମୋ ପୁଅ"],
};

// ------------------------------------------------------------------ the customer calls us (?flow=form): form help or KYC
let FORM_MODE = param("flow") === "form";
// ?flow=flow:<id>: the call follows a workflow built in the Workflows page.
const WORKFLOW = (param("flow") || "").startsWith("flow:") ? param("flow") : null;
const FORM_LANGS = ["en", "hi", "kn", "ta", "te"];
const FORM_TRY = {
  en: ["I need help", "Option 1 (form) or Option 2 (KYC)", "Form A", "Start", "Number 18", "Where do I sign?", "Next", "I don't have email", "Give me an example", "Number 9, then say 5000"],
  hi: ["मुझे मदद चाहिए", "विकल्प एक", "फॉर्म ए", "शुरू", "नंबर अठारह", "हस्ताक्षर कहाँ करना है?", "आगे", "ईमेल नहीं है", "उदाहरण बताइए", "समझ नहीं आया"],
  kn: ["ನನಗೆ ಸಹಾಯ ಬೇಕು", "ಆಯ್ಕೆ ಒಂದು", "ಫಾರ್ಮ್ ಎ", "ಶುರು", "ಸಂಖ್ಯೆ ಹದಿನೆಂಟು", "ಸಹಿ ಎಲ್ಲಿ?", "ಮುಂದೆ", "ಇಮೇಲ್ ಇಲ್ಲ", "ಉದಾಹರಣೆ ಹೇಳಿ", "ಅರ್ಥ ಆಗಲಿಲ್ಲ"],
  ta: ["எனக்கு உதவி வேண்டும்", "விருப்பம் ஒன்று", "படிவம் ஏ", "ஆரம்பி", "எண் ஐந்து", "கையெழுத்து எங்கே?", "அடுத்து", "மின்னஞ்சல் இல்லை", "உதாரணம் சொல்லுங்கள்"],
  te: ["నాకు సహాయం కావాలి", "ఆప్షన్ ఒకటి", "ఫారం ఎ", "మొదలు", "నంబర్ ఐదు", "సంతకం ఎక్కడ?", "తర్వాత", "ఈమెయిల్ లేదు", "ఉదాహరణ చెప్పండి"],
};
let forms = [];
let kycSteps = "";

function renderForm(p) {
  if (!p) return;
  $("formCard").hidden = false;
  const form = forms.find((f) => f.id === p.form_id);
  if (!form) {
    $("formBoxes").innerHTML = `<p class="sub">Option 1: Astra asks which form the customer has: ${forms.map((f) => esc(f.code ? `Form ${f.code}` : f.title)).join(", ")}.</p>`;
    return;
  }
  $("formTitle").textContent = `${form.code ? `Form ${form.code}: ` : ""}${form.title}`;
  $("formPdf").hidden = false;
  $("formPdf").href = `/api/forms/${encodeURIComponent(form.id)}/pdf`;
  $("formBoxes").innerHTML = form.fields.map((f) => {
    const state = f.n === p.cur ? "now" : p.skipped.includes(f.n) ? "skipped" : p.explained.includes(f.n) ? "done" : "";
    return `<div class="form-box ${state}"><span class="n">${f.n}</span><span>${esc(f.label)}${f.options.length ? `<small>${f.options.map((o) => `(${esc(o.letter)}) ${esc(o.label)}`).join(" ")}</small>` : ""}</span>${state === "skipped" ? "<em>left blank</em>" : state === "done" ? "<em>✓</em>" : ""}</div>`;
  }).join("");
  // Scroll only the list, never the page.
  const now = $("formBoxes").querySelector(".now");
  if (now) $("formBoxes").scrollTop = now.offsetTop - $("formBoxes").clientHeight / 2;
}

// Option 2: a pop-up starts the KYC call. Resolves true on "Start KYC call", false on "Hang up".
function confirmKyc() {
  const popup = $("kycPopup");
  $("kycPopupWho").textContent = customer.name;
  setOrb("", "The customer chose KYC. Start the KYC call?");
  return new Promise((resolve) => {
    let chosen = false;
    const close = (go) => { chosen = true; popup.close(); resolve(go); };
    // Esc must not leave the call hanging; browsers force the pop-up shut on a second Esc, so reopen it.
    popup.oncancel = (e) => e.preventDefault();
    popup.onclose = () => { if (!chosen) popup.showModal(); };
    $("kycPopupStart").onclick = () => close(true);
    $("kycPopupEnd").onclick = () => close(false);
    popup.showModal();
  });
}

// The same call then goes on as a KYC call.
function switchToKyc() {
  FORM_MODE = false;
  ORDER = KYC_ORDER;
  $("formCard").hidden = true;
  $("steps").innerHTML = kycSteps;
  $("cheatTitle").textContent = "Practice sheet: the record on file and things to try";
  $("hint").textContent = "KYC call. The customer only speaks, and can interrupt, say “stop”, “call me later” or “slowly” at any time.";
  renderCheat();
}

async function initFormMode() {
  kycSteps = $("steps").innerHTML;
  document.querySelector("header .sub").textContent = "The customer calls Astra (simulated)";
  document.querySelectorAll("#lang option").forEach((o) => { if (o.value !== "auto" && !FORM_LANGS.includes(o.value)) o.remove(); });
  $("steps").innerHTML = ["1 · Form or KYC?", "2 · Which form", "3 · Box by box", "4 · Close"]
    .map((t, i) => `<span data-s="${["menu", "form", "fill", "done"][i]}">${t}</span>`).join("");
  $("hint").textContent = "The customer holds the paper form and writes on it. They say a box number, the name of a box, or “next”. Astra never asks for the answers.";
  $("cheatTitle").textContent = "Practice sheet: things to say";
  forms = await api("/forms");
  renderForm({ form_id: null });
  if (!forms.length) {
    banner('No form uploaded yet. An admin uploads the PDFs on the <a href="/forms.html">Forms page</a>.', "warn", "noforms");
  }
}

let customer = null, cfg = null, voice = null, callId = null, detector = null;
let active = false, ended = false, typedOnly = false, typedResolve = null;
let pendingTyped = null; // answer typed while Astra was still talking (typed barge-in)
let speakingReply = null; // the reply Astra is saying right now (what a barge-in answers)
let earlyAnswer = null;   // listening started the instant the customer interrupted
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

function agentBubble({ say, lang, digression }) {
  const showEn = lang !== "en" && say.en && say.en !== say.text;
  const clauses = say.clauses && say.clauses.length ? say.clauses : [say];
  const body = clauses.map((c, i) => `<span class="said" data-i="${i}">${esc(c.text)}</span>`).join(" ");
  const tag = digression ? " · <span class=\"kind-tag\">side conversation</span>" : "";
  return addBubble("agent", `<div class="meta">Astra · ${esc(LANG_NAME[lang] || lang)}${tag}</div><div>${body}</div>${showEn ? `<div class="en">EN: ${esc(say.en)}</div>` : ""}`);
}

// The customer talked over Astra at clause `at`: show what they never heard.
function markCut(bubble, at) {
  bubble.classList.add("cut");
  bubble.querySelectorAll("span[data-i]").forEach((el) => {
    const i = Number(el.dataset.i);
    if (i > at) el.className = "unsaid";
    if (i === at) el.insertAdjacentHTML("afterend", ` <span class="cut-mark">✋ interrupted</span>`);
  });
}

function bargeEnabled() {
  return detector?.ready && detector.mode !== "off";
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

async function getAnswer(reply, afterBargeIn = false, preroll = null) {
  $("interim").textContent = "";
  const typed = typedAnswer();
  if (typedOnly) {
    setOrb("listening", "Waiting for the typed answer…");
    return typed;
  }
  setOrb("listening", afterBargeIn ? "Astra stopped. Go ahead, I'm listening…" : reply.form?.cur ? "Customer is writing… listening" : "Listening… speak now");
  const typedWins = typed.then((r) => { voice.cancelListening(); return r; });
  const opts = { quick: QUICK_STEPS.has(reply.step) && !reply.digression, afterBargeIn, writing: Boolean(reply.form?.cur), preroll };
  const spoken = voice.listen(reply.lang, reply.locale, (t) => { $("interim").textContent = t; }, opts)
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
  let group = ORDER[0];
  if (reply.lang_source) banner(`🌐 ${esc(reply.lang_source)}. The customer can switch by saying a language's name.`, "info", "lang-auto");
  while (!ended) {
    if (FORM_MODE && !reply.form) {
      if (!(await confirmKyc())) return hangUp();
      switchToKyc();
      group = "consent";
    }
    const bubbleA = agentBubble(reply);
    voice.slow = Boolean(reply.slow);
    group = setStep(reply.step, group);
    renderForm(reply.form);
    if (reply.step === "otp") showSms();
    warnIfNoNativeVoice(reply.lang);
    if (reply.barge_in === false && detector && detector.mode !== "off") {
      detector.mode = "off";
      banner("Background noise kept interrupting Astra, so interruptions are switched off for the rest of this call. The customer can still answer after each question.", "info", "barge-off");
    }
    setOrb("speaking", reply.digression ? "Astra is speaking (side conversation)…" : bargeEnabled() ? "Astra is speaking… (the customer can interrupt)" : "Astra is speaking…");
    if (bargeEnabled() && !reply.ended) detector.arm();
    speakingReply = reply;
    earlyAnswer = null;
    const spoken = await voice.speak(reply.say, reply.lang);
    speakingReply = null;
    detector?.disarm();
    if (ended) return;
    if (reply.ended) return finishCall(reply.status);
    if (spoken.interrupted) markCut(bubbleA, spoken.at);

    let ans;
    if (pendingTyped) {
      ans = pendingTyped;
      pendingTyped = null;
    } else if (earlyAnswer && spoken.interrupted) {
      ans = await earlyAnswer;   // already listening since the moment the customer cut in
    } else {
      ans = await getAnswer(reply, spoken.interrupted);
    }
    earlyAnswer = null;
    if (ended) return;
    const text = (ans.text || "").trim();
    const bubble = addBubble("customer", `<div class="meta">Customer</div><div>${text ? esc(text) : "<em>(silence)</em>"}</div>`);
    setOrb("thinking", "Understanding…");
    $("interim").textContent = "";
    const lang = reply.lang;
    let filler = null;
    const fillerTimer = text && !voice.captionsOnly
      ? setTimeout(() => { filler = voice.speak(FILLER[lang] || FILLER.en, lang).catch(() => {}); }, FILLER_AFTER_MS)
      : null;
    try {
      reply = await api(`/calls/${callId}/turn`, {
        method: "POST",
        body: { text, confidence: ans.confidence ?? null, silence: !text,
                interrupted_at: spoken.interrupted ? spoken.at : null },
      });
    } catch (e) {
      clearTimeout(fillerTimer);
      banner(`The server could not process that answer (${esc(e.message)}). The call record so far is saved.`, "bad", "server");
      return finishCall();
    } finally {
      clearTimeout(fillerTimer);
    }
    if (filler) await filler; // let "hmm, okay…" finish before the reply
    if (ended) return;
    if (reply.private) bubble.children[1].textContent = "[private number said aloud, not stored]";
    if (reply.note) bubble.insertAdjacentHTML("beforeend", `<div class="note">→ ${esc(reply.note)}</div>`);
  }
}

function finishCall(status) {
  ended = true;
  active = false;
  clearInterval(tick);
  detector?.stop();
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
  $("barge").disabled = true;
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
  // Barge-in: keep the mic open while Astra speaks so the customer can interrupt her.
  detector.mode = $("barge").value;
  localStorage.setItem("astra.barge", detector.mode);
  if (!typedOnly && detector.mode !== "off" && !(await detector.start())) {
    banner("Could not keep the microphone open while Astra speaks, so the customer can't interrupt her by voice. Typing an answer while she talks still interrupts.", "warn", "barge");
  }
  let reply;
  try {
    reply = await api("/calls", { method: "POST", body: { customer_id: customer.id, language: $("lang").value, flow: FORM_MODE ? "form" : WORKFLOW || "kyc" } });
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
  if (FORM_MODE) {
    $("cheatBody").innerHTML = `<ul style="margin:0;padding-left:18px">${(FORM_TRY[$("lang").value] || FORM_TRY.en).map((t) => `<li>“${esc(t)}”</li>`).join("")}
      <li>Interrupt her with another number while she talks</li><li>Say an account number aloud: she refuses it and it is not stored</li><li>Stay quiet: she waits while you write</li></ul>`;
    return;
  }
  const t = TRY[$("lang").value] || TRY.en;
  const m = MORE[$("lang").value] || MORE.en;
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
      <li>“Can you repeat that?” repeats the question; gibberish gets a simpler question, then yes/no options, then a choice (Astra never hangs up on you)</li>
      <li>Ask like a person would: “What details do you need?” · “Is there any fee?” · “Where did you get my number?” · “How are you?”</li>
      <li>Say how you feel: “How many times will you call me?” · “I'm driving” · “My father passed away” (she offers another time)</li>
      <li>End the call only when you want: “Cut the call” · “Phone rakh do” · “ಕಾಲ್ ಕಟ್ ಮಾಡಿ”</li>
      <li>Stay silent three times in a row: “Are you still there?”, then the call ends as No answer</li>
      <li>Any time: “${esc(m[0])}” (stop) · “${esc(m[1])}” (callback) · “${esc(m[2])}” (slower)</li>
      <li>Helper question: “${esc(m[3])}” records an assisted call</li>
      <li>After the date of birth, read the 4-digit code from the <strong>Customer's phone</strong> panel</li>
    </ul>
    <p style="margin:10px 0 4px"><strong>Interrupt Astra (barge-in) and side conversations:</strong></p>
    <ul style="margin:0;padding-left:18px">
      <li>Just start talking while Astra is speaking: she stops at once and listens</li>
      <li>“Mm-hmm” / “okay” while she talks: she carries on from the sentence she was on</li>
      <li>A side question: “Will you call me tomorrow?” → “okay” → she asks “Shall we continue?” → “yes” → she resumes exactly where she stopped</li>
      <li>Also try “Who are you?”, “Why are you calling?”, “How long will this take?”, “Wait, one minute”</li>
      <li>Saying “yes” over the privacy notice doesn't count as consent: she finishes the notice first</li>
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
  if (v && voice?.speaking) {
    // Typed while Astra is talking: that's a barge-in too.
    $("typed").value = "";
    pendingTyped = { text: v, confidence: null };
    voice.interrupt();
    return;
  }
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
    const r = await api("/calls", { method: "POST", body: { customer_id: customer.id, language: $("lang").value, channel: "phone", flow: FORM_MODE ? "form" : WORKFLOW || "kyc" } });
    banner(`Dialling ${esc(customer.phone)} via ${esc(r.channel)}. The conversation runs on the phone; <a href="/record.html?id=${encodeURIComponent(r.call_id)}">open the live record</a>.`, "info", "phone");
  } catch (e) {
    banner(`Phone call failed: ${esc(e.message)}`, "bad", "phonefail");
    $("phone").disabled = false;
  }
}

(async function init() {
  await staffNav();
  cfg = await loadConfig();
  if (WORKFLOW) {
    api(`/workflows/${encodeURIComponent(WORKFLOW.slice(5))}`).then((w) => {
      banner(`This call follows the workflow <strong>${esc(w.name)}</strong>. <a href="/workflows.html?id=${encodeURIComponent(w.id)}">Open it in the builder</a>.`, "info", "wf");
    }).catch(() => banner("This workflow no longer exists.", "bad", "wf"));
  }
  $("phone").hidden = !cfg.telephony?.ready;
  providerBanner(cfg, $("banners"));
  // a phone setup that was started but is incomplete: say why only browser calls are offered
  const phoneWhy = (cfg.telephony?.warnings || []).filter((w) => !w.includes("WEBHOOK_SECRET"));
  if (!cfg.telephony?.ready && phoneWhy.length) {
    banner(`Phone calls are off, so this call runs in the browser. ${phoneWhy.map(esc).join(" ")} <a href="/secrets.html">Open Secrets</a>.`, "warn", "phoneoff");
  }
  voice = new Voice(cfg.provider.active);
  voice.onNotice = (msg) => banner(esc(msg), "info", msg);
  detector = new BargeInDetector();
  detector.onBargeIn = () => {
    const reply = speakingReply;
    const preroll = detector.takePreroll();   // what the customer has said so far: don't lose it
    if (!voice.interrupt()) return;
    setOrb("listening", "Customer is talking: Astra stopped. Listening…");
    // Start listening now, not after Astra's audio has wound down: every moment of delay is the
    // start of the customer's sentence missing from the transcript.
    if (reply && !reply.ended && !typedOnly && !pendingTyped) earlyAnswer = getAnswer(reply, true, preroll);
  };
  $("barge").innerHTML = Object.entries(BARGE_MODES).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("");
  $("barge").value = BARGE_MODES[localStorage.getItem("astra.barge")] ? localStorage.getItem("astra.barge") : "speaker";
  if (!window.isSecureContext) {
    banner(`The microphone only works on <strong>http://localhost:3000</strong> or HTTPS. This page is open on <code>${esc(location.origin)}</code>, so answers must be typed. Open it on localhost for voice.`, "bad", "insecure");
    typedOnly = true;
  } else if (!canRecognise && cfg.provider.active !== "sarvam") {
    banner(MIC_HELP.unsupported, "warn", "unsupported");
    typedOnly = true;
  }
  if (FORM_MODE) await initFormMode();
  const id = param("customer");
  if (FORM_MODE && !id) {
    customer = { id: "guest", name: "Walk-in caller", phone: "Not in the customer list", language: "en" };
  } else try {
    customer = await api(`/customers/${encodeURIComponent(id || "-")}`);
  } catch {
    $("who").textContent = "Customer not found";
    $("start").disabled = true;
    banner(`Customer not found. <a href="/customers.html">Back to customers</a>.`, "bad", "nf");
    return;
  }
  $("who").textContent = customer.name;
  $("num").textContent = customer.phone;
  $("avatar").textContent = customer.name.split(/\s+/).map((w) => w[0]).join("").slice(0, 2).toUpperCase();
  const autoOpt = $("lang").querySelector('[value="auto"]');
  if (autoOpt && customer.auto_language) {   // what Auto would pick, and from what, before the call starts
    autoOpt.textContent = `📍 Auto: ${customer.auto_language.name}`;
    $("lang").title = `Auto: ${customer.auto_language.name}, ${customer.auto_language.why}. Pick a language to override it for this call.`;
  }
  // Calls start on Auto (the language of the customer's area); staff can pick another language for this call.
  const want = param("lang") || (FORM_MODE && customer.id === "guest" ? customer.language : "auto");
  $("lang").value = want;
  if (!$("lang").value) { // form help: Marathi, Gujarati, Punjabi -> Hindi, others -> English (same as the server)
    $("lang").value = ["mr", "gu", "pa"].includes(want) ? "hi" : "en";
  }
  if (FORM_MODE && customer.id === "guest") { $("phone").hidden = true; $("lang").querySelector('[value="auto"]').remove(); }
  renderCheat();
})();
