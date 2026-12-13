import { api, esc, fmtTime, staffNav, loadConfig, providerBanner, LANG_LABEL } from "./common.js";

const $ = (id) => document.getElementById(id);
const STATUS = [["Completed", "#34d399"], ["Pending", "#94a3b8"], ["Needs human", "#fbbf24"], ["Callback requested", "#a78bfa"],
  ["No answer", "#60a5fa"], ["Refused", "#fb7185"], ["Dial failed", "#f87171"]];
const FLOW_NAME = { kyc: "Standard KYC", form: "Form help" };
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

function countTo(el, end, suffix = "") {
  if (still || !end) { el.textContent = `${end}${suffix}`; return; }
  const t0 = performance.now();
  const step = (t) => {
    const p = Math.min((t - t0) / 900, 1);
    el.textContent = `${Math.round(end * (1 - (1 - p) ** 3))}${suffix}`;
    if (p < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

function spark(days) {
  const w = 280, h = 70, max = Math.max(1, ...days.map((d) => d.calls));
  const pts = days.map((d, i) => [(i / (days.length - 1)) * w, h - 6 - (d.calls / max) * (h - 14)]);
  const line = pts.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
  $("spark").innerHTML = `<defs><linearGradient id="sg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#38bdf8" stop-opacity=".45"/><stop offset="1" stop-color="#38bdf8" stop-opacity="0"/></linearGradient></defs>
    <path d="${line} L${w},${h} L0,${h} Z" fill="url(#sg)"/><path d="${line}" class="spark-line"/>
    <circle cx="${pts.at(-1)[0]}" cy="${pts.at(-1)[1]}" r="4" class="spark-dot"/>`;
}

function render(d, me) {
  const can = (p) => me.permissions.includes(p);

  countTo($("wToday"), d.calls_today);
  $("wWeek").textContent = `${d.calls_7d} this week`;
  spark(d.per_day);

  const pct = d.completion_7d ?? 0;
  const C = 2 * Math.PI * 50;
  $("ringFg").style.strokeDasharray = `${C}`;
  $("ringFg").style.strokeDashoffset = `${C}`;
  requestAnimationFrame(() => requestAnimationFrame(() => { $("ringFg").style.strokeDashoffset = `${C * (1 - pct / 100)}`; }));
  if (d.completion_7d == null) $("ringN").textContent = "—"; else countTo($("ringN"), pct, "%");

  countTo($("wCust"), d.customers);
  $("wLive").textContent = d.in_progress ? `${d.in_progress} on a call now` : "";
  const parts = STATUS.filter(([s]) => d.customer_status[s]);
  $("stackBar").innerHTML = d.customers
    ? parts.map(([s, c]) => `<i style="flex:${d.customer_status[s]};background:${c}" title="${esc(s)}: ${d.customer_status[s]}"></i>`).join("")
    : '<i style="flex:1"></i>';
  $("legend").innerHTML = d.customers ? parts.map(([s, c]) => `<li><i style="background:${c}"></i>${esc(s)}<b>${d.customer_status[s]}</b></li>`).join("")
    : `<li>No customers yet. <a href="/customers.html">Upload a list</a> to start calling.</li>`;

  // Astra works through the list by itself (calling hours, retries, callbacks): staff watch where each one stands
  $("stages").innerHTML = d.customers ? ["queued", "in_progress", "callback_booked", "completed", "handed_off", "stopped"]
    .map((k) => `<span class="tag" title="${esc(d.stage_labels[k])}">${esc(d.stage_labels[k])} <b>${d.stages[k] || 0}</b></span>`).join(" ")
    : "";

  const todo = [];
  const handoffs = d.customer_status["Needs human"] || 0;
  const asked = d.customer_status["Callback requested"] || 0;
  if (handoffs) todo.push(["/customers.html?status=Needs%20human", "🙋", `${handoffs} customer${handoffs > 1 ? "s" : ""} waiting for a person`]);
  if (asked) todo.push(["/customers.html?status=Callback%20requested", "☎️", `${asked} customer${asked > 1 ? "s" : ""} asked to be called back`]);
  if (d.pending_reviews && can("review")) todo.push(["/review.html", "✏️", `${d.pending_reviews} correction${d.pending_reviews > 1 ? "s" : ""} to approve`]);
  if (d.callbacks_scheduled) todo.push(["/queue.html", "🔁", `${d.callbacks_scheduled} call${d.callbacks_scheduled > 1 ? "s" : ""} queued to dial`]);
  if (!d.customers && can("admin")) todo.push(["/customers.html", "⇪", "Upload your customer list"]);
  if (!d.workflows.total && can("admin")) todo.push(["/workflows.html", "✨", "Pick a ready-made workflow for your sector"]);
  if (!d.forms && can("admin")) todo.push(["/forms.html", "📝", "Add the paper forms customers ask about"]);
  if (d.workflows.total && !d.workflows.active && can("admin")) todo.push(["/workflows.html", "⏻", "Switch on a workflow to call automatically"]);
  $("todo").innerHTML = todo.length ? todo.map(([h, i, t]) => `<li><a href="${h}"><span>${i}</span>${esc(t)}</a></li>`).join("")
    : `<li class="all-clear"><span>✓</span>All clear. Nothing is waiting for you.</li>`;

  const max = Math.max(1, ...d.per_day.map((x) => x.calls));
  $("bars").innerHTML = d.per_day.map((x, i) => {
    const day = new Date(`${x.date}T00:00:00`);
    const lbl = day.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
    return `<div class="b" style="--i:${i}" title="${esc(lbl)}: ${x.calls} call(s), ${x.completed} completed">
      <div class="col ${x.calls ? "" : "none"}" style="height:${Math.max(3, (100 * x.calls) / max)}%"><i style="height:${x.calls ? (100 * x.completed) / x.calls : 0}%"></i></div>
      <span class="x">${day.getDate()}</span></div>`;
  }).join("");

  $("recent").innerHTML = d.recent.length ? d.recent.slice(0, 6).map((c) => `<li><a href="/record.html?id=${encodeURIComponent(c.id)}">
      <span class="avatar-s">${esc((c.customer || "?").split(/\s+/).map((w) => w[0]).join("").slice(0, 2).toUpperCase())}</span>
      <span class="who"><strong>${esc(c.customer)}</strong><small>${esc(c.workflow || FLOW_NAME[c.flow] || "Workflow")}, ${esc(LANG_LABEL[c.lang] || c.lang || "")}</small></span>
      <span class="when"><span class="dotst" data-s="${esc(c.status)}"></span>${esc(c.status)}<small>${esc(fmtTime(c.started_at))}</small></span></a></li>`).join("")
    : `<li class="empty">No calls yet. Open <a href="/customers.html">Customers</a> and press Ring phone, or Practise in browser under Customer info to try it here.</li>`;
}


function tick() {
  $("clock").textContent = new Date().toLocaleString(undefined, { weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
}

(async () => {
  tick();
  setInterval(tick, 15000);
  const me = await staffNav();
  const cfg = await loadConfig();
  providerBanner(cfg, $("banners"));
  const hour = new Date().getHours();
  $("hello").textContent = `${hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening"}, ${(me.full_name || "").split(" ")[0] || me.username}`;   // the name from My profile
  $("biz").textContent = cfg.header_name || "Astra Voice";
  $("today").textContent = `Here is what Astra is doing for ${cfg.org_name || "you"} today.`;
  try {
    render(await api("/dashboard"), me);
  } catch (e) {
    $("banners").insertAdjacentHTML("beforeend", `<div class="banner bad">Could not load the dashboard: ${esc(e.message)}</div>`);
  }
})();
