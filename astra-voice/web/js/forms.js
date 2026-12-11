import { api, esc, fmtTime, staffNav } from "./common.js";

const $ = (id) => document.getElementById(id);
let me = null;
let kinds = [], languages = [];
const isAdmin = () => me.permissions.includes("admin");

function showMsg(lines, kind, where = "msg") {
  $(where).innerHTML = lines.length ? `<div class="banner ${kind}">${lines.map(esc).join("<br>")}</div>` : "";
}

// ------------------------------------------------------------------ list
function formHtml(f) {
  const id = encodeURIComponent(f.id);
  const marked = f.fields.filter((x) => x.box).length;
  return `<section class="card form-section">
    <div class="toolbar">
      <div><h2 style="margin:0">${f.code ? `Form ${esc(f.code)}: ` : ""}${esc(f.title)}</h2>
        <span class="sub">${f.fields.length} boxes · ${f.source === "designed" ? "designed in Astra" : `PDF ${esc(f.filename)}${marked ? `, ${marked} marked` : ""}`} · by ${esc(f.uploaded_by)} ${esc(fmtTime(f.created_at))}</span></div>
      <span class="spacer"></span>
      ${f.source !== "designed" ? `<a class="btn small" href="/api/forms/${id}/pdf" target="_blank" rel="noopener">Open PDF</a>` : ""}
      ${isAdmin() ? `<button class="btn small primary" data-edit="${esc(f.id)}">${f.source === "designed" ? "Edit" : "Edit / mark boxes"}</button>` : ""}
      ${isAdmin() ? `<button class="btn small danger" data-remove="${esc(f.id)}" data-title="${esc(f.title)}">Remove</button>` : ""}
    </div>
    <div class="form-boxes" style="max-height:none">${f.fields.map((x) => `<div class="form-box"><span class="n">${x.n}</span>
      <span>${esc(x.label)}${x.options.length ? `<small>${x.options.map((o) => `(${esc(o.letter)}) ${esc(o.label)}`).join(" ")}</small>` : ""}</span>
      ${x.help ? `<em style="color:var(--ok)">own help: ${Object.keys(x.help).map((l) => esc(l.toUpperCase())).join(" ")}</em>`
        : x.kind === "generic" ? `<em style="color:var(--warn)" title="Astra has no specific explanation for this box. Add your own help text in the designer.">basic help only</em>` : ""}</div>`).join("")}</div>
  </section>`;
}

async function refresh() {
  const forms = await api("/forms");
  $("forms").innerHTML = forms.map(formHtml).join("") || `<p class="sub form-section">No forms yet.${isAdmin() ? " Design one, or upload a blank PDF." : " Ask an admin to add one."}</p>`;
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
      lines.push(`${file.name}: ${f.fields.length} boxes found${f.replaced ? `, replaced the previous Form ${f.code}` : ""}. Use “Edit / mark boxes” to check them.`);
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
  const ed = e.target.closest("button[data-edit]");
  if (ed) return openEditor(ed.dataset.edit);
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

// ------------------------------------------------------------------ designer
let doc = null;       // {id?, code, title, source, pages, fields: [{label, section, kind, options: [str], help, box}]}
let cur = 0;          // selected box
let helpLang = "en";
let dirty = false;

function setDirty(v = true) { dirty = v; $("fdDirty").textContent = v ? "Unsaved changes" : ""; }
window.addEventListener("beforeunload", (e) => { if (dirty) { e.preventDefault(); e.returnValue = ""; } });

async function openEditor(id) {
  if (id) {
    doc = await api(`/forms/${encodeURIComponent(id)}`);
  } else {
    doc = { code: "", title: "", source: "designed", pages: 0, fields: [
      { label: "Full name", section: "PERSONAL DETAILS", kind: "", options: [] },
      { label: "Date of birth", section: "PERSONAL DETAILS", kind: "", options: [] },
      { label: "Signature", section: "DECLARATION", kind: "", options: [] }] };
  }
  doc.fields = doc.fields.map((f) => ({ ...f, options: (f.options || []).map((o) => o.label ?? o) }));
  cur = 0;
  $("listView").hidden = true;
  $("editView").hidden = false;
  $("fdCode").value = doc.code || "";
  $("fdTitle").value = doc.title || "";
  $("fdHint").textContent = doc.pages ? "Select a box, then drag on the page to mark it." : "";
  renderBoxes();
  renderPreview();
  setDirty(!id);
  $("fdTitle").focus();
}

function kindOptions(v) {
  return `<option value="">Auto (from label)</option>` + kinds.map((k) => `<option value="${esc(k)}" ${k === v ? "selected" : ""}>${esc(k.replace(/_/g, " "))}</option>`).join("");
}

function renderBoxes() {
  $("fdBoxes").innerHTML = doc.fields.map((f, i) => {
    const h = f.help || {};
    const open = i === cur;
    return `<div class="fd-box ${open ? "sel" : ""}" data-i="${i}">
      <div class="fd-row"><span class="n">${i + 1}</span>
        <input class="input" data-f="label" value="${esc(f.label)}" placeholder="What the box is for" aria-label="Box ${i + 1} label">
        <select class="input" data-f="kind" aria-label="Kind of box">${kindOptions(f.kind)}</select>
        <span class="fd-tools"><button type="button" data-mv="-1" aria-label="Move up">↑</button><button type="button" data-mv="1" aria-label="Move down">↓</button><button type="button" data-del aria-label="Delete box">✕</button></span></div>
      ${open ? `<div class="fd-more">
        <label>Section heading<input class="input" data-f="section" value="${esc(f.section || "")}" placeholder="e.g. PERSONAL DETAILS"></label>
        <label>Choices (comma separated)<input class="input" data-f="options" value="${esc(f.options.join(", "))}" placeholder="e.g. Male, Female, Other"></label>
      </div>
      <label style="display:grid;gap:4px;font-size:12.5px;font-weight:600">What Astra says about this box (optional: replaces her built-in explanation)
        <div class="lang-tabs">${languages.map((l) => `<button type="button" data-hl="${esc(l.code)}" class="${l.code === helpLang ? "on" : ""} ${h[l.code] ? "has" : ""}" title="${esc(l.name)}">${esc(l.code.toUpperCase())}</button>`).join("")}</div>
        <textarea class="input" data-help rows="2" maxlength="400" placeholder="${helpLang === "en" ? "e.g. Write the address where you live now, with the PIN code." : "Blank = English (or Astra's built-in line) is used."}">${esc(h[helpLang] || "")}</textarea></label>
      ${doc.pages ? `<span class="sub" style="font-size:12px">${f.box ? `Marked on page ${f.box.page}. Drag on the page again to move it. <button type="button" class="btn small" data-unmark>Clear mark</button>` : "Not marked on the PDF yet: drag on the page."}</span>` : ""}` : ""}
    </div>`;
  }).join("") || `<p class="empty">No boxes yet.</p>`;
}

function readOptions(s) { return s.split(",").map((x) => x.trim()).filter(Boolean).slice(0, 12); }

$("fdBoxes").addEventListener("input", (e) => {
  const box = e.target.closest(".fd-box");
  if (!box) return;
  const f = doc.fields[Number(box.dataset.i)];
  if (e.target.dataset.f === "options") f.options = readOptions(e.target.value);
  else if (e.target.dataset.f) f[e.target.dataset.f] = e.target.value;
  if (e.target.hasAttribute("data-help")) {
    f.help = { ...(f.help || {}) };
    if (e.target.value.trim()) f.help[helpLang] = e.target.value; else delete f.help[helpLang];
  }
  setDirty();
  renderPreview();
});
$("fdBoxes").addEventListener("change", (e) => {   // selects fire change, not always input
  if (e.target.dataset.f === "kind") {
    doc.fields[Number(e.target.closest(".fd-box").dataset.i)].kind = e.target.value;
    setDirty();
  }
});
$("fdBoxes").addEventListener("click", (e) => {
  const box = e.target.closest(".fd-box");
  if (!box) return;
  const i = Number(box.dataset.i);
  const mv = e.target.closest("button[data-mv]");
  const del = e.target.closest("button[data-del]");
  const unmark = e.target.closest("button[data-unmark]");
  const hl = e.target.closest("button[data-hl]");
  if (mv) {
    const j = i + Number(mv.dataset.mv);
    if (j < 0 || j >= doc.fields.length) return;
    [doc.fields[i], doc.fields[j]] = [doc.fields[j], doc.fields[i]];
    cur = j;
  } else if (del) {
    doc.fields.splice(i, 1);
    cur = Math.max(0, Math.min(cur, doc.fields.length - 1));
  } else if (hl) {
    helpLang = hl.dataset.hl;
  } else if (unmark) {
    delete doc.fields[i].box;
  } else {
    return;
  }
  if (mv || del || unmark) setDirty();
  renderBoxes(); renderPreview();
});
$("fdBoxes").addEventListener("focusin", (e) => {
  const box = e.target.closest(".fd-box");
  if (box && Number(box.dataset.i) !== cur) {
    cur = Number(box.dataset.i);
    const which = e.target.dataset.f;
    renderBoxes(); renderPreview();
    if (which) $("fdBoxes").querySelector(`.fd-box[data-i="${cur}"] [data-f="${which}"]`)?.focus();
  }
});
$("fdAdd").addEventListener("click", () => {
  doc.fields.push({ label: "", section: doc.fields.at(-1)?.section || "", kind: "", options: [] });
  cur = doc.fields.length - 1;
  setDirty(); renderBoxes(); renderPreview();
  $("fdBoxes").querySelector(`.fd-box[data-i="${cur}"] [data-f="label"]`)?.focus();
});

// preview: the PDF pages with the marked boxes, or a printable paper version of a designed form
function paperHtml() {
  let section = null;
  const rows = doc.fields.map((f, i) => {
    const head = f.section && f.section !== section ? `<h4>${esc(f.section)}</h4>` : "";
    section = f.section || section;
    const sign = /sign/i.test(f.label);
    return `${head}<div class="pf"><b>${i + 1}.</b><div>${esc(f.label || "…")}
      ${f.options.length ? `<div class="opts">${f.options.map((o, j) => `<span>(${"abcdefghijkl"[j]}) ${esc(o)}</span>`).join("")}</div>` : sign ? '<div class="sig"></div>' : '<div class="line"></div>'}</div></div>`;
  }).join("");
  return `<div class="paper" id="printArea"><h2>${esc($("fdTitle").value || "Untitled form")}</h2>
    <div class="ps">${$("fdCode").value ? `FORM ${esc($("fdCode").value.toUpperCase())} · ` : ""}Please write in capital letters. Call us and say a box number for help.</div>${rows}</div>`;
}
function renderPreview() {
  if (!doc.pages) {
    $("fdPreview").innerHTML = `<div class="toolbar" style="margin-bottom:8px"><h2 style="margin:0">Preview</h2><span class="spacer"></span><span class="sub">As printed</span></div>${paperHtml()}`;
    return;
  }
  const pages = [];
  for (let p = 1; p <= doc.pages; p++) {
    const marks = doc.fields.map((f, i) => (f.box && f.box.page === p
      ? `<div class="mark ${i === cur ? "sel" : ""}" style="left:${Number(f.box.x)}%;top:${Number(f.box.y)}%;width:${Number(f.box.w)}%;height:${Number(f.box.h)}%"><span>${i + 1}</span></div>` : "")).join("");
    pages.push(`<div class="page-wrap" data-page="${p}"><img src="/api/forms/${encodeURIComponent(doc.id)}/page/${p}.png" alt="Page ${p} of the form" draggable="false">${marks}</div>`);
  }
  $("fdPreview").innerHTML = `<div class="toolbar" style="margin-bottom:8px"><h2 style="margin:0">The PDF</h2><span class="spacer"></span>
    <span class="sub">${doc.fields[cur] ? `Drag to mark box ${cur + 1}` : "Add a box first"}</span></div>${pages.join("")}`;
}
let mark = null;
$("fdPreview").addEventListener("pointerdown", (e) => {
  const wrap = e.target.closest(".page-wrap");
  if (!wrap || !doc.fields[cur]) return;
  e.preventDefault();
  const r = wrap.getBoundingClientRect();
  const el = document.createElement("div");
  el.className = "mark draft sel";
  wrap.appendChild(el);
  mark = { wrap, r, el, box: null, x0: ((e.clientX - r.left) / r.width) * 100, y0: ((e.clientY - r.top) / r.height) * 100 };
  wrap.setPointerCapture(e.pointerId);
});
$("fdPreview").addEventListener("pointermove", (e) => {
  if (!mark) return;
  const x = Math.max(0, Math.min(100, ((e.clientX - mark.r.left) / mark.r.width) * 100));
  const y = Math.max(0, Math.min(100, ((e.clientY - mark.r.top) / mark.r.height) * 100));
  mark.box = { x: Math.min(x, mark.x0), y: Math.min(y, mark.y0), w: Math.abs(x - mark.x0), h: Math.abs(y - mark.y0) };
  Object.assign(mark.el.style, { left: `${mark.box.x}%`, top: `${mark.box.y}%`, width: `${mark.box.w}%`, height: `${mark.box.h}%` });
});
$("fdPreview").addEventListener("pointerup", () => {
  if (!mark) return;
  const b = mark.box;
  if (b && b.w > 0.8 && b.h > 0.4) {
    doc.fields[cur].box = { page: Number(mark.wrap.dataset.page), ...Object.fromEntries(Object.entries(b).map(([k, v]) => [k, Math.round(v * 100) / 100])) };
    setDirty();
    if (cur < doc.fields.length - 1 && !doc.fields[cur + 1].box) cur += 1;   // ready for the next box
  }
  mark = null;
  renderBoxes(); renderPreview();
});
$("fdTitle").addEventListener("input", () => { setDirty(); if (!doc.pages) renderPreview(); });
$("fdCode").addEventListener("input", () => { setDirty(); if (!doc.pages) renderPreview(); });
$("fdPrint").addEventListener("click", () => {
  if (doc.pages && doc.id) return window.open(`/api/forms/${encodeURIComponent(doc.id)}/pdf`, "_blank", "noopener");
  window.print();
});
$("fdBack").addEventListener("click", () => {
  if (dirty && !confirm("Leave without saving?")) return;
  setDirty(false);
  $("editView").hidden = true;
  $("listView").hidden = false;
  refresh();
});
$("fdSave").addEventListener("click", async () => {
  const body = {
    code: $("fdCode").value.trim(), title: $("fdTitle").value.trim(),
    fields: doc.fields.map((f) => ({ label: f.label, section: f.section, kind: f.kind || null, options: f.options,
      ...(f.help && Object.keys(f.help).length ? { help: f.help } : {}), ...(f.box ? { box: f.box } : {}) })),
  };
  if (!body.title) return showMsg(["Give the form a title."], "warn", "fdMsg");
  try {
    const saved = await api(doc.id ? `/forms/${encodeURIComponent(doc.id)}` : "/forms", { method: doc.id ? "PUT" : "POST", body });
    const pages = doc.pages;
    doc = { ...saved, pages, fields: saved.fields.map((f) => ({ ...f, options: f.options.map((o) => o.label) })) };
    setDirty(false);
    renderBoxes(); renderPreview();
    showMsg([`Saved. Callers now get help with ${saved.fields.length} boxes${saved.code ? ` on Form ${saved.code}` : ""}.`], "info", "fdMsg");
  } catch (err) { showMsg([err.message], "bad", "fdMsg"); }
});
$("designBtn").addEventListener("click", () => openEditor(null));

(async () => {
  me = await staffNav();
  $("uploadLabel").hidden = !isAdmin();
  $("designBtn").hidden = !isAdmin();
  $("callForm").hidden = !me.permissions.includes("calls");
  try {
    ({ kinds, languages } = await api("/form-kinds"));
    await refresh();
    const customers = await api("/customers");
    $("who").insertAdjacentHTML("beforeend", customers.map((c) => `<option value="${esc(c.id)}">${esc(c.name)} (${esc(c.language)})</option>`).join(""));
  } catch (err) { showMsg([err.message], "bad"); }
})();
