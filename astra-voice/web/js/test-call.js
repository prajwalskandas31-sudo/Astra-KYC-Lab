import { api, esc, fmtTime, pill, LANG_LABEL, staffNav } from "./common.js";

const $ = (id) => document.getElementById(id);
let poll = null;

function flash(text, kind = "info") {
  $("msg").innerHTML = text ? `<div class="banner ${kind}">${esc(text)}</div>` : "";
}

async function load() {
  const d = await api("/test-calls");
  $("answers").innerHTML = `<dt>Date of birth</dt><dd>15 January 1990</dd><dt>PAN last 4 digits</dt><dd>${esc(d.answers.pan_last4)}</dd>
    <dt>SMS code</dt><dd>If SMS is set up, Astra texts you a 4-digit code during the call: read it back</dd>`;
  $("left").textContent = `${d.left_today} of ${d.per_day} test calls left today · recording ${d.recording ? "on" : "off"}`;
  $("go").disabled = !d.phone_ready || d.left_today < 1;
  if (!d.phone_ready) {
    flash(`Phone calls are not set up yet${d.warnings.length ? `: ${d.warnings.join(" ")}` : ""}. An admin can add Twilio on the Secrets screen.`, "warn");
  }
  $("calls").innerHTML = d.calls.map((c) => `<tr><td>${esc(fmtTime(c.started_at))}</td><td>${esc(LANG_LABEL[c.lang] || c.lang || "")}</td>
      <td>${pill(c.status)}</td><td>${c.recording ? "✓ Ready" : c.status === "In progress" ? "After the call" : "—"}</td>
      <td><a class="btn small" href="/record.html?id=${encodeURIComponent(c.call_id)}">Open</a></td></tr>`).join("")
    || `<tr><td colspan="5" class="empty">No test calls yet.</td></tr>`;
  const live = d.calls.some((c) => c.status === "In progress" || (!c.recording && d.recording && Date.now() - new Date(c.started_at) < 15 * 60e3));
  clearTimeout(poll);
  if (live) poll = setTimeout(load, 5000);   // keep the list fresh until the call ends and its recording arrives
}

$("form").addEventListener("submit", async (e) => {
  e.preventDefault();
  $("go").disabled = true;
  try {
    await api("/test-calls", { method: "POST", body: { phone: $("phone").value, language: $("lang").value } });
    flash("Calling you now. Pick up, and answer as the test customer.");
  } catch (err) {
    flash(err.message, "bad");
  }
  load();
});

(async () => {
  await staffNav();
  $("lang").innerHTML = Object.entries(LANG_LABEL).filter(([k]) => k !== "auto")
    .map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("");
  try { await load(); } catch (err) { flash(err.message, "bad"); }
})();
