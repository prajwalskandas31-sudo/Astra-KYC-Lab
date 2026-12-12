// Login page: password, or Google / Microsoft / GitHub when the server has them set up.
import { api, esc, param, loadConfig, SSO_LOGOS as LOGOS } from "/js/common.js";


const next = param("next");
// only a path on this site: "//evil.com" and "/\evil.com" (browsers read the backslash as /) would leave it
const safeNext = next && /^\/(?![\/\\])[^\\\x00-\x20]*$/.test(next) ? next : "";
const showMsg = (text, kind = "bad") => { document.getElementById("msg").innerHTML = `<div class="banner ${kind}">${esc(text)}</div>`; };
if (param("sso_error")) showMsg(param("sso_error"));

loadConfig().then((cfg) => {
  const d = cfg.demo_login;
  if (d) {
    document.getElementById("demo").innerHTML =
      `<div class="banner warn"><strong>Demo login: ${esc(d.username)} / ${esc(d.password)}</strong><br>Demo mode: not for production.</div>`;
    const u = document.getElementById("username"), p = document.getElementById("password");
    if (!u.value && !p.value) { u.value = d.username; p.value = d.password; }
  }
  const sso = cfg.sso || [];
  if (sso.length) {
    const box = document.getElementById("sso");
    const q = safeNext ? `?next=${encodeURIComponent(safeNext)}` : "";
    box.innerHTML = sso.map((p) => `<a class="sso-btn" href="/api/auth/sso/${encodeURIComponent(p.id)}/start${q}">${LOGOS[p.id] || ""}Continue with ${esc(p.name)}</a>`).join("")
      + `<div class="or">or with your password</div>`;
    box.hidden = false;
  }
});

document.getElementById("form").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const r = await api("/auth/login", { method: "POST", noRedirect: true,
      body: { username: document.getElementById("username").value, password: document.getElementById("password").value } });
    location.href = safeNext || r.next || "/";
  } catch (err) {
    showMsg(err.message);
  }
});

