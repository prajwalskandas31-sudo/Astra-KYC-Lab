import { api, esc, staffNav, LANG_LABEL } from "./common.js";

const $ = (id) => document.getElementById(id);
const pct = (v) => (v == null ? "—" : `${Math.round(v * 100)}%`);
const inr = (v) => (v == null ? "—" : `₹${Number(v).toFixed(2)}`);

function bars(byStatus) {
  const total = Object.values(byStatus).reduce((a, b) => a + b, 0) || 1;
  return Object.entries(byStatus).map(([s, n]) => `
    <div class="bar-row"><span class="bar-label">${esc(s)}</span>
      <span class="bar-track"><span class="bar-fill pill-${esc(s.replace(/\s+/g, "-"))}" style="width:${(100 * n) / total}%"></span></span>
      <span class="num">${n}</span></div>`).join("");
}

(async () => {
  await staffNav();
  let m;
  try { m = await api("/metrics"); } catch (e) { $("msg").innerHTML = `<div class="banner bad">${esc(e.message)}</div>`; return; }
  $("kpis").innerHTML = [
    ["Calls", m.total_calls], ["Finished", m.finished_calls], ["Completion rate", pct(m.completion_rate)],
    ["Handed to staff", pct(m.handoff_rate)], ["Avg duration", m.avg_duration_seconds != null ? `${m.avg_duration_seconds}s` : "—"],
    ["Corrections", m.corrections_flagged], ["Callbacks waiting", m.callbacks.scheduled],
  ].map(([l, n]) => `<div class="card stat"><div class="n">${esc(n)}</div><div class="l">${esc(l)}</div></div>`).join("");
  $("status").innerHTML = bars(m.by_status);
  const c = m.cost;
  $("cost").innerHTML = c.configured ? `
    <dl class="kv">
      <dt>Average cost per Astra call</dt><dd><strong>${inr(c.avg_cost_per_call)}</strong></dd>
      <dt>Cost per human call</dt><dd>${c.assumptions.human_call ? inr(c.assumptions.human_call) : "not set"}</dd>
      <dt>Estimated saving so far</dt><dd>${m.estimated_saving != null ? inr(m.estimated_saving) : "—"}</dd>
      <dt>Rates used</dt><dd>telephony ${inr(c.assumptions.telephony_per_min)}/min · STT ${inr(c.assumptions.stt_per_min)}/min · TTS ${inr(c.assumptions.tts_per_min)}/min · SMS ${inr(c.assumptions.sms)}</dd>
    </dl>` : `<p>No cost rates set. Add <code>COST_TELEPHONY_PER_MIN</code>, <code>COST_STT_PER_MIN</code>, <code>COST_TTS_PER_MIN</code>, <code>COST_PER_SMS</code> and <code>COST_PER_HUMAN_CALL</code> to <code>.env</code> (see docs/BUSINESS_CASE.md).</p>`;
  const langs = Object.entries(m.per_language);
  $("langs").innerHTML = langs.length ? langs.map(([l, d]) => `<tr>
      <td>${esc(LANG_LABEL[l] || l)}</td><td class="num">${d.calls}</td><td class="num">${d.completed}</td><td class="num">${d.handoff}</td>
      <td class="num">${pct(d.completion_rate)}</td><td class="num">${pct(d.unclear_rate)}</td></tr>`).join("")
    : `<tr><td colspan="6">No finished calls yet.</td></tr>`;
  const a = m.anchors;
  $("anchors").innerHTML = a.valid
    ? `<p>✅ ${a.entries} anchored call${a.entries === 1 ? "" : "s"}; chain and signatures verify.</p>${a.path ? `<p class="foot">Stored at <code>${esc(a.path)}</code></p>` : ""}`
    : `<div class="banner bad">${a.broken_at != null ? `Anchor log broken at entry ${esc(a.broken_at)}: ` : ""}${esc(a.reason)}</div>`;
})();
