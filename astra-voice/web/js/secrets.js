import { api, esc, fmtTime, staffNav } from "./common.js";

const $ = (id) => document.getElementById(id);
const SOURCE = {
  org: ["This organisation", "pill ok"],
  platform: ["Platform default", "pill info"],
  server: ["From the server (.env)", "pill info"],
  inherited: ["Inherited (platform)", "pill info"],
};
const TESTS = { llm: ["llm", "Test the model"], phone: ["phone", "Check Twilio"], voice: ["voice", "Test Sarvam voice"] };
let scope = null;
let me = null;

function input(f) {
  const id = `f_${f.name}`;
  if (f.choices.length) {
    const opts = [`<option value="">${f.source && !f.own ? (f.value ? `Inherit (${esc(f.value)})` : "Inherit") : "Not set"}</option>`]
      .concat(f.choices.map((c) => `<option value="${esc(c)}" ${f.own && f.value === c ? "selected" : ""}>${esc(c)}</option>`));
    return `<select id="${id}" data-name="${esc(f.name)}" class="select-sm">${opts.join("")}</select>`;
  }
  if (f.secret) {
    // the saved value never comes back; typing replaces it
    return `<input id="${id}" data-name="${esc(f.name)}" type="password" autocomplete="new-password" spellcheck="false"
      placeholder="${f.set ? (f.value ? esc(f.value) + "  (type to replace)" : "Inherited  (type to set your own)") : "Not set"}" style="min-width:300px">`;
  }
  return `<input id="${id}" data-name="${esc(f.name)}" type="text" spellcheck="false" value="${f.own ? esc(f.value) : ""}"
    placeholder="${f.set && !f.own ? (f.value ? esc(f.value) + "  (inherited)" : "Inherited") : "Not set"}" style="min-width:300px">`;
}

function row(f) {
  const [label, cls] = SOURCE[f.source] || ["Not set", "pill"];
  const who = f.own && f.updated_by ? ` · saved by ${esc(f.updated_by)} ${esc(fmtTime(f.updated_at))}` : "";
  return `<tr>
    <td style="width:30%"><strong>${esc(f.label)}</strong><div class="sub">${esc(f.help)}</div></td>
    <td>${input(f)}${f.secret ? ` <button class="btn small" type="button" data-show="f_${esc(f.name)}" title="Show what you typed">Show</button>` : ""}
      ${f.secret && f.set ? `<div class="sub">${f.value ? `Saved: <code>${esc(f.value)}</code>. For safety the full key is never shown again; type a new one to replace it.` : "Set (inherited)."}</div>` : ""}</td>
    <td style="white-space:nowrap"><span class="${cls}">${label}</span><div class="sub">${who}</div></td>
    <td>${f.own ? `<button class="btn small" type="button" data-clear="${esc(f.name)}" title="Remove this organisation's value and use the inherited one">Clear</button>` : ""}</td>
  </tr>`;
}

function render(body) {
  scope = body.org_id;
  $("groups").innerHTML = body.groups.map((g) => `
    <section class="card" style="margin-top:16px" data-group="${esc(g.key)}">
      <div class="toolbar"><h2 style="margin:0">${esc(g.label)}</h2><span class="spacer"></span>
        ${TESTS[g.key] ? `<button class="btn small" type="button" data-test="${TESTS[g.key][0]}">${TESTS[g.key][1]}</button>` : ""}
        <button class="btn primary small" type="button" data-save="${esc(g.key)}">Save</button></div>
      ${g.key === "phone" ? phoneState(body.phone) : ""}
      <div class="table-wrap"><table><tbody>${g.fields.map(row).join("")}</tbody></table></div>
      <div class="test-out" data-out="${esc(g.key)}"></div>
    </section>`).join("");
}

function phoneState(p) {
  if (!p) return "";
  if (p.ready) return `<div class="banner info" style="margin:8px 0">✓ Phone calls are ready (${esc(p.provider)}). The call screen shows "Call by phone".</div>`;
  const why = p.warnings.length ? p.warnings.map(esc).join("<br>") : "Phone call provider is none, so calls run in the browser only.";
  return `<div class="banner warn" style="margin:8px 0">⚠ Phone calls are off, so the call screen offers browser calls only.<br>${why}</div>`;
}

function flash(text, kind = "info") {
  $("msg").innerHTML = `<div class="banner ${kind}">${esc(text)}</div>`;
  setTimeout(() => { $("msg").innerHTML = ""; }, 6000);
}

async function load() {
  const q = scope ? `?org_id=${encodeURIComponent(scope)}` : "";
  const body = await api(`/secrets${q}`);
  if (!me.org_id && body.scopes.length > 1) {
    $("scopeWrap").hidden = false;
    $("scope").innerHTML = body.scopes.map((s) => `<option value="${esc(s.id || "")}" ${(s.id || null) === body.org_id ? "selected" : ""}>${esc(s.name)}</option>`).join("");
  }
  $("howItWorks").textContent = body.org_id
    ? "Values set here are used for this organisation only. Empty fields use the platform's setup. Keys that belong together (your own model, Twilio, Exotel…) are never mixed: set one and set all of that provider's fields here."
    : "Platform defaults apply to every organisation that has not set its own value. Values already set up on the server are used until you save one here.";
  render(body);
}

document.addEventListener("click", async (e) => {
  const t = e.target.closest("button");
  if (!t) return;
  if (t.dataset.show) {
    const el = $(t.dataset.show);
    el.type = el.type === "password" ? "text" : "password";
    t.textContent = el.type === "password" ? "Show" : "Hide";
    return;
  }
  try {
    if (t.dataset.save) {
      const values = {};
      document.querySelectorAll(`[data-group="${t.dataset.save}"] [data-name]`).forEach((el) => {
        const changed = el.tagName === "SELECT" ? true : el.value.trim() !== "" || (el.type === "text" && el.defaultValue !== "");
        if (changed) values[el.dataset.name] = el.value.trim();
      });
      if (!Object.keys(values).length) return flash("Nothing to save.");
      t.disabled = true;
      render(await api("/secrets", { method: "PUT", body: { org_id: scope, values } }));
      flash("Saved. New calls use these settings straight away.");
    } else if (t.dataset.clear) {
      if (!confirm("Remove this value? The inherited one (platform or server) will be used.")) return;
      render(await api("/secrets", { method: "PUT", body: { org_id: scope, values: { [t.dataset.clear]: "" } } }));
      flash("Cleared.");
    } else if (t.dataset.test) {
      const out = document.querySelector(`[data-out="${t.dataset.test}"]`);
      out.innerHTML = `<p class="sub">Checking…</p>`;
      t.disabled = true;
      const r = await api("/secrets/test", { method: "POST", body: { org_id: scope, what: t.dataset.test } });
      out.innerHTML = `<div class="banner ${r.ok ? "info" : "warn"}" style="margin:12px 0 0">${r.ok ? "✓" : "⚠"} ${esc(r.detail)}</div>`;
      t.disabled = false;
    }
  } catch (err) {
    flash(err.message, "bad");
    t.disabled = false;
  }
});

(async () => {
  me = await staffNav();
  $("scope").addEventListener("change", (e) => { scope = e.target.value || null; load(); });
  try { await load(); } catch (err) { $("groups").innerHTML = `<div class="banner bad">${esc(err.message)}</div>`; }
})();
