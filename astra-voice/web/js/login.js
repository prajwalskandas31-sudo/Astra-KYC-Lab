// Login page.
import { api, esc, param, loadConfig } from "/js/common.js";
loadConfig().then((cfg) => {
  const d = cfg.demo_login;
  if (!d) return;
  document.getElementById("demo").innerHTML =
    `<div class="banner warn"><strong>Demo login: ${esc(d.username)} / ${esc(d.password)}</strong><br>Demo mode: not for production.</div>`;
  const u = document.getElementById("username"), p = document.getElementById("password");
  if (!u.value && !p.value) { u.value = d.username; p.value = d.password; }
});
const next = param("next");
// only a path on this site: "//evil.com" and "/\evil.com" (browsers read the backslash as /) would leave it
const safeNext = next && /^\/(?![\/\\])[^\\\x00-\x20]*$/.test(next) ? next : "/";
document.getElementById("form").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    await api("/auth/login", { method: "POST", noRedirect: true,
      body: { username: document.getElementById("username").value, password: document.getElementById("password").value } });
    location.href = safeNext;
  } catch (err) {
    document.getElementById("msg").innerHTML = `<div class="banner bad">${esc(err.message)}</div>`;
  }
});
