// Join with an invite link: /invite.html#<token>. The token stays in the #fragment, which browsers never send to a server.
import { api, esc, fmtTime } from "/js/common.js";

const $ = (id) => document.getElementById(id);
const token = decodeURIComponent(location.hash.slice(1));
const fail = (text) => { $("msg").innerHTML = `<div class="banner bad">${esc(text)}</div>`; };

(async () => {
  if (!token) { $("offer").innerHTML = ""; return fail("This invite link is incomplete. Open the full link you were sent."); }
  try {
    const r = await api("/invites/check", { method: "POST", noRedirect: true, body: { token } });
    $("offer").innerHTML = `<p class="lede"><strong>${esc(r.invited_by)}</strong> invited you to ${r.org ? `<strong>${esc(r.org)}</strong> on ` : ""}${esc(r.business)} Astra Voice.</p>
      <div class="role-pick" style="grid-template-columns:1fr"><label style="cursor:default;border-color:var(--brand);background:var(--brand-soft)">
        <strong>Your role: ${esc(r.role_label)}</strong><small>${esc(r.about)}</small>
        ${r.features ? `<small>Features your organisation uses: ${r.features.map((f) => `<span class="chip on">${esc(f)}</span>`).join("") || "none yet"}</small>` : ""}
      </label></div>
      <p class="foot" style="margin-top:0">This link works once and expires ${esc(fmtTime(r.expires_at))}.</p>`;
    $("form").hidden = false;
    $("username").focus();
  } catch (err) {
    $("offer").innerHTML = "";
    fail(err.message);
  }
})();

$("form").addEventListener("submit", async (e) => {
  e.preventDefault();
  if ($("password").value !== $("password2").value) return fail("The two passwords are not the same.");
  try {
    const r = await api("/invites/accept", { method: "POST", noRedirect: true,
      body: { token, username: $("username").value.trim(), password: $("password").value } });
    history.replaceState(null, "", "/invite.html");   // the used token leaves the address bar and history
    location.href = r.next || "/";
  } catch (err) { fail(err.message); }
});
