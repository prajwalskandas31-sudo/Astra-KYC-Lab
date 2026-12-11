import { api, esc, pill, fmtTime, staffNav, loadConfig, providerBanner, LANG_LABEL } from "./common.js";

const $ = (id) => document.getElementById(id);
const STATUS_ORDER = ["Pending", "Completed", "Needs human", "Callback requested", "No answer", "Refused"];
const FLOW_NAME = { kyc: "Standard KYC", form: "Form help" };

function kpi(n, label, detail, href) {
  const tag = href ? "a" : "div";
  return `<${tag} class="card kpi" ${href ? `href="${href}"` : ""}><span class="l">${esc(label)}</span><span class="n">${esc(n)}</span><span class="d">${esc(detail)}</span></${tag}>`;
}

function render(d, me) {
  const can = (p) => me.permissions.includes(p);
  $("kpis").innerHTML = [
    kpi(d.calls_today, "Calls today", `${d.calls_7d} in the last 7 days`, can("customers") ? "/customers.html" : null),
    kpi(d.completion_7d == null ? "—" : `${d.completion_7d}%`, "Completed (7 days)", "of calls that ended"),
    kpi(d.pending_reviews, "Corrections to review", d.pending_reviews ? "waiting for staff" : "all clear", can("review") ? "/review.html" : null),
    kpi(d.callbacks_scheduled, "Calls queued", "callbacks and workflow calls"),
    kpi(d.customers, "Customers", `${d.in_progress} call(s) in progress`, can("customers") ? "/customers.html" : null),
    kpi(`${d.workflows.active}/${d.workflows.total}`, "Workflows switched on", `${d.forms} paper form(s)`, can("customers") ? "/workflows.html" : null),
  ].join("");

  const max = Math.max(1, ...d.per_day.map((x) => x.calls));
  $("bars").innerHTML = d.per_day.map((x) => {
    const day = new Date(x.date + "T00:00:00");
    const lbl = day.toLocaleDateString(undefined, { day: "numeric", month: "short" });
    return `<div class="b" title="${esc(lbl)}: ${x.calls} call(s), ${x.completed} completed">
      <div class="col" style="height:${(100 * x.calls) / max}%"><i style="height:${x.calls ? (100 * x.completed) / x.calls : 0}%"></i></div>
      <span class="x">${esc(day.toLocaleDateString(undefined, { day: "numeric" }))}</span></div>`;
  }).join("");

  const total = Math.max(1, d.customers);
  const keys = [...STATUS_ORDER, ...Object.keys(d.customer_status).filter((k) => !STATUS_ORDER.includes(k))];
  $("statuses").innerHTML = d.customers ? keys.filter((k) => d.customer_status[k]).map((k) => `<div class="row"><span>${pill(k)}</span>
      <span class="track"><i style="width:${(100 * d.customer_status[k]) / total}%"></i></span><span>${d.customer_status[k]}</span></div>`).join("")
    : `<p class="empty">No customers yet.</p>`;

  $("recent").innerHTML = d.recent.length ? d.recent.map((c) => `<tr class="clickable" data-call="${esc(c.id)}">
      <td><strong>${esc(c.customer)}</strong></td>
      <td>${esc(c.workflow || FLOW_NAME[c.flow] || "Workflow")}</td>
      <td>${esc(c.channel)}</td>
      <td><span class="lang">${esc(LANG_LABEL[c.lang] || c.lang || "")}</span></td>
      <td>${esc(fmtTime(c.started_at))}</td>
      <td>${pill(c.status)}</td></tr>`).join("")
    : `<tr><td colspan="6" class="empty">No calls yet. Start one from Customers.</td></tr>`;

  const quick = [];
  if (can("admin")) quick.push(["/customers.html", "Upload customers", "A CSV of the people to call"]);
  if (can("customers")) quick.push(["/workflows.html", "Design a call workflow", "Pick a ready-made flow for your sector, or build your own"]);
  if (can("customers")) quick.push(["/forms.html", "Design a form", "Build a form, or mark the boxes on a PDF"]);
  if (can("review")) quick.push(["/review.html", "Review corrections", "Approve what customers asked to change"]);
  $("quick").innerHTML = quick.map(([h, t, s]) => `<a href="${h}"><strong>${esc(t)}</strong><small>${esc(s)}</small></a>`).join("");
}

$("recent").addEventListener("click", (e) => {
  const tr = e.target.closest("tr[data-call]");
  if (tr) location.href = `/record.html?id=${encodeURIComponent(tr.dataset.call)}`;
});

(async () => {
  const me = await staffNav();
  const cfg = await loadConfig();
  providerBanner(cfg, $("banners"));
  const hour = new Date().getHours();
  $("hello").textContent = `${hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening"}, ${me.username}`;
  $("biz").textContent = `${cfg.business_name} · Dashboard`;
  $("today").textContent = new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  try {
    render(await api("/dashboard"), me);
  } catch (e) {
    $("kpis").innerHTML = `<div class="banner bad">Could not load the dashboard: ${esc(e.message)}</div>`;
  }
})();
