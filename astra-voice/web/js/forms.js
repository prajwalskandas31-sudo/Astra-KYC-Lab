import { api, esc, fmtTime, staffNav } from "./common.js";

const $ = (id) => document.getElementById(id);
let me = null;

function showMsg(lines, kind) {
  $("msg").innerHTML = `<div class="banner ${kind}">${lines.map(esc).join("<br>")}</div>`;
}

function formHtml(f) {
  const id = encodeURIComponent(f.id);
  return `<section class="card form-section">
    <div class="toolbar">
      <div><h2 style="margin:0">${f.code ? `Form ${esc(f.code)}: ` : ""}${esc(f.title)}</h2>
        <span class="sub">${f.fields.length} boxes · ${esc(f.filename)} · uploaded by ${esc(f.uploaded_by)} ${esc(fmtTime(f.created_at))}</span></div>
      <span class="spacer"></span>
      <a class="btn small" href="/api/forms/${id}/pdf" target="_blank" rel="noopener">Open PDF</a>
      ${me.permissions.includes("admin") ? `<button class="btn small danger" data-remove="${esc(f.id)}" data-title="${esc(f.title)}">Remove</button>` : ""}
    </div>
    <div class="form-boxes" style="max-height:none">${f.fields.map((x) => `<div class="form-box"><span class="n">${x.n}</span>
      <span>${esc(x.label)}${x.options.length ? `<small>${x.options.map((o) => `(${esc(o.letter)}) ${esc(o.label)}`).join(" ")}</small>` : ""}</span>
      ${x.kind === "generic" ? `<em style="color:var(--warn)" title="Astra has no specific explanation for this box. She reads the label and suggests asking staff.">basic help only</em>` : ""}</div>`).join("")}</div>
  </section>`;
}

async function refresh() {
  const forms = await api("/forms");
  $("forms").innerHTML = forms.map(formHtml).join("") || `<p class="sub form-section">No forms yet.${me.permissions.includes("admin") ? " Upload Form A and Form B to begin." : " Ask an admin to upload one."}</p>`;
  $("go").disabled = !forms.length;
}

$("pdf").addEventListener("change", async (e) => {
  const lines = [];
  let bad = false;
  for (const file of e.target.files) {
    const fd = new FormData();
    fd.append("file", file);
    try {
      const f = await api("/forms/upload", { method: "POST", body: fd });
      lines.push(`${file.name}: ${f.fields.length} boxes found${f.replaced ? `, replaced the previous Form ${f.code}` : ""}. Check them below.`);
    } catch (err) {
      bad = true;
      lines.push(`${file.name}: ${err.message}`);
    }
  }
  e.target.value = "";
  showMsg(lines, bad ? "bad" : "info");
  refresh();
});

$("forms").addEventListener("click", async (e) => {
  const b = e.target.closest("button[data-remove]");
  if (!b || !confirm(`Remove "${b.dataset.title}"? Callers can no longer get help with it.`)) return;
  try { await api(`/forms/${encodeURIComponent(b.dataset.remove)}`, { method: "DELETE" }); } catch (err) { showMsg([err.message], "bad"); }
  refresh();
});

$("callForm").addEventListener("submit", (e) => {
  e.preventDefault();
  const who = $("who").value;
  location.href = `/call.html?flow=form${who ? `&customer=${encodeURIComponent(who)}` : ""}`;
});

(async () => {
  me = await staffNav();
  $("uploadLabel").hidden = !me.permissions.includes("admin");
  $("callForm").hidden = !me.permissions.includes("calls");
  try {
    await refresh();
    const customers = await api("/customers");
    $("who").insertAdjacentHTML("beforeend", customers.map((c) => `<option value="${esc(c.id)}">${esc(c.name)} (${esc(c.language)})</option>`).join(""));
  } catch (err) { showMsg([err.message], "bad"); }
})();
