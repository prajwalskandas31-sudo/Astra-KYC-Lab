// Workflow builder: a canvas of blocks (triggers -> call steps -> actions), saved as a graph the server runs.
import { api, esc, param, staffNav, fmtTime } from "./common.js";

const $ = (id) => document.getElementById(id);
const GROUPS = { trigger: "Triggers", call: "Call steps", action: "Actions", event: "After the call" };
const PORT = { next: "Next", yes: "Yes", no: "No", match: "Matches", mismatch: "Doesn't match", verified: "Verified",
  failed: "Failed", confirmed: "Confirmed", corrected: "Corrected", completed: "Completed", not_completed: "Not completed" };
const DAY = { mon: "Mon", tue: "Tue", wed: "Wed", thu: "Thu", fri: "Fri", sat: "Sat", sun: "Sun" };
const KIND = { trigger: "Trigger", call: "Call step", action: "Action", event: "After the call" };
// what an exit means decides the colour of its link: green = it went well, rose = it did not, violet = just "next"
const GOOD = new Set(["yes", "match", "verified", "confirmed", "completed"]);
const BAD = new Set(["no", "mismatch", "failed", "not_completed"]);
const tone = (port) => (GOOD.has(port) ? "good" : BAD.has(port) ? "bad" : "plain");
const STILL = matchMedia("(prefers-reduced-motion: reduce)").matches;

let me, lib, wf = null, graph = { nodes: [], edges: [] };
let sel = null;            // {kind: "node"|"edge", id | index}
let view = { x: 40, y: 30, z: 1 };
let dirty = false;
let tab = "blocks";
let editLang = "en";
const canEdit = () => me.permissions.includes("workflows_edit");   // platform admin and organisation admins

function note(html, kind = "info", where = "editMsg") {
  $(where).innerHTML = html ? `<div class="banner ${kind}">${html}</div>` : "";
  if (html && kind !== "bad") setTimeout(() => { if ($(where).innerHTML.includes(html.slice(0, 20))) $(where).innerHTML = ""; }, 4000);
}

// ------------------------------------------------------------------ list view
async function showList() {
  $("listView").hidden = false;
  $("newBtn").hidden = !canEdit();
  const list = await api("/workflows");
  $("wfList").innerHTML = list.length ? list.map((w) => `<article class="card wf-card">
      <div class="toolbar"><h3>${esc(w.name)}</h3><span class="spacer"></span>
        <div class="wf-meta">${w.active ? '<span class="on">● On</span>' : "<span>Off</span>"}${w.problems.length ? `<span class="warn">${w.problems.length} to fix</span>` : ""}</div></div>
      ${w.description ? `<p>${esc(w.description)}</p>` : ""}
      <div class="wf-meta">${w.triggers.map((t) => `<span>${esc(t)}</span>`).join("")}<span>${w.blocks} blocks</span><span>${w.calls} calls</span></div>
      <p style="font-size:12px">Updated ${esc(fmtTime(w.updated_at))}${w.updated_by ? ` by ${esc(w.updated_by)}` : ""}</p>
      <div class="toolbar"><a class="btn small primary" href="/workflows.html?id=${encodeURIComponent(w.id)}">${canEdit() ? "Open builder" : "View"}</a>
        ${canEdit() ? `<button class="btn small" data-toggle="${esc(w.id)}" data-on="${w.active}">${w.active ? "Switch off" : "Switch on"}</button>
        <span class="spacer"></span><button class="btn small danger" data-del="${esc(w.id)}" data-name="${esc(w.name)}">Delete</button>` : ""}</div>
    </article>`).join("")
    : `<div class="card empty">No workflows yet.${canEdit() ? " Click <strong>New workflow</strong> and pick a ready-made flow for your sector." : ""}</div>`;
}

$("wfList").addEventListener("click", async (e) => {
  const t = e.target.closest("button[data-toggle]");
  const d = e.target.closest("button[data-del]");
  try {
    if (t) await api(`/workflows/${t.dataset.toggle}/active`, { method: "POST", body: { active: t.dataset.on !== "true" } });
    if (d) {
      if (!confirm(`Delete "${d.dataset.name}"? Queued calls for it are cancelled; past call records are kept.`)) return;
      await api(`/workflows/${d.dataset.del}`, { method: "DELETE" });
    }
    if (t || d) { note("", "info", "msg"); showList(); }
  } catch (err) { note(esc(err.message), "bad", "msg"); }
});

// new workflow dialog: sector chips + ready-made flows + the company's own flow cards
let pick = "";
function renderTemplates(sector) {
  const own = lib.cards.filter((c) => c.kind === "flow");
  const items = [
    ...Object.entries(lib.templates).map(([k, t]) => ({ key: k, name: t.name, description: t.description, sector: t.sector })),
    ...own.map((c) => ({ key: `card:${c.id}`, name: c.name, description: `Your card · ${c.blocks} blocks · by ${c.from || "staff"}`, sector: c.sector })),
  ].filter((t) => sector === "all" || t.sector === sector);
  $("tplGrid").innerHTML = `<button type="button" class="tpl ${pick === "" ? "on" : ""}" data-k=""><span class="sec">Blank</span><strong>Empty canvas</strong><small>Start with just a trigger and build it yourself.</small></button>`
    + items.map((t) => `<button type="button" class="tpl ${pick === t.key ? "on" : ""}" data-k="${esc(t.key)}"><span class="sec">${esc(lib.sectors[t.sector] || t.sector)}</span>
      <strong>${esc(t.name)}</strong><small>${esc(t.description)}</small></button>`).join("");
}
$("newBtn").addEventListener("click", () => {
  pick = "";
  const sectors = { all: "All sectors", ...lib.sectors };
  $("sectorChips").innerHTML = Object.entries(sectors).map(([k, v], i) => `<button type="button" data-s="${esc(k)}" class="${i ? "" : "on"}">${esc(v)}</button>`).join("");
  renderTemplates("all");
  $("newDlg").showModal();
});
$("sectorChips").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-s]");
  if (!b) return;
  $("sectorChips").querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
  renderTemplates(b.dataset.s);
});
$("tplGrid").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-k]");
  if (!b) return;
  pick = b.dataset.k;
  $("tplGrid").querySelectorAll(".tpl").forEach((x) => x.classList.toggle("on", x === b));
  if (!$("newName").value) $("newName").value = b.querySelector("strong").textContent;
});
$("newDlg").addEventListener("close", async () => {
  if ($("newDlg").returnValue !== "ok") return;
  try {
    const w = await api("/workflows", { method: "POST", body: { name: $("newName").value.trim(), template: pick || null } });
    location.href = `/workflows.html?id=${encodeURIComponent(w.id)}`;
  } catch (err) { note(esc(err.message), "bad", "msg"); }
});

// ------------------------------------------------------------------ builder: helpers
const spec = (n) => lib.blocks[n.type];
const nodeById = (id) => graph.nodes.find((n) => n.id === id);
function cfgVal(n, key) {
  const v = (n.config || {})[key];
  if (v !== undefined && v !== null) return v;
  return (spec(n).config.find((f) => f.key === key) || {}).default;
}
function textOf(v) { return typeof v === "string" ? { en: v } : (v || {}); }
function newId(type) {
  const base = type.split(".")[1].replace(/_.*/, "").slice(0, 6);
  let i = 1;
  while (nodeById(`${base}${i}`)) i++;
  return `${base}${i}`;
}
function setDirty(v = true) {
  dirty = v;
  $("dirty").textContent = v ? "Unsaved changes" : "Saved";
}
window.addEventListener("beforeunload", (e) => { if (dirty) { e.preventDefault(); e.returnValue = ""; } });

function summary(n) {
  const s = spec(n);
  const bits = [];
  for (const f of s.config) {
    const v = cfgVal(n, f.key);
    if (v == null || v === "") continue;
    if (f.kind === "message") { const t = textOf(v); const one = t[editLang] || t.en || Object.values(t)[0]; if (one) bits.push(`“${one}”`); }
    else if (f.kind === "days") bits.push(v.map((d) => DAY[d]).join(" "));
    else if (f.key === "save_as") bits.push(`→ saves {answer.${v}}`);
    else if (f.kind === "number") bits.push(`${v}${f.unit ?? " min"}`);
    else bits.push(String(v));
  }
  return bits.join(" · ") || s.help;
}

// ------------------------------------------------------------------ canvas rendering
function renderNodes() {
  $("nodes").innerHTML = graph.nodes.map((n, i) => {
    const s = spec(n);
    const linked = new Set(graph.edges.filter((e) => e.from === n.id).map((e) => e.port));
    const ports = s.ports.map((p) => `<div class="port ${tone(p)}"><span>${esc(PORT[p] || p)}</span><i class="dot ${linked.has(p) ? "linked" : ""}" data-port="${p}" title="Drag to link “${esc(PORT[p] || p)}”"></i></div>`).join("");
    return `<div class="node ${s.group} ${sel?.kind === "node" && sel.id === n.id ? "sel" : ""}"
        data-id="${esc(n.id)}" style="left:${Number(n.x) || 0}px;top:${Number(n.y) || 0}px;--i:${i}" tabindex="-1">
      ${s.group === "trigger" || s.group === "event" ? "" : '<i class="dot in"></i>'}
      <div class="hd"><span class="ic" aria-hidden="true">${esc(s.icon)}</span><div><b>${esc(s.label)}</b><small>${esc(KIND[s.group])}</small></div></div>
      <div class="sum">${esc(summary(n))}</div>
      ${ports ? `<div class="ports">${ports}</div>` : ""}</div>`;
  }).join("");
  $("hint").hidden = graph.nodes.length > 2;
  if (wf) showProblems();
  renderEdges();
}

function portPos(nodeId, port) {
  const el = $("nodes").querySelector(`.node[data-id="${CSS.escape(nodeId)}"]`);
  const n = nodeById(nodeId);
  if (!el || !n) return null;
  const nx = Number(n.x) || 0, ny = Number(n.y) || 0;
  if (!port) return { x: nx, y: ny + 27 };
  const dot = el.querySelector(`.dot[data-port="${port}"]`);
  if (!dot) return null;
  let x = dot.offsetLeft + dot.offsetWidth / 2, y = dot.offsetTop + dot.offsetHeight / 2;
  for (let p = dot.offsetParent; p && p !== el; p = p.offsetParent) { x += p.offsetLeft; y += p.offsetTop; }
  return { x: nx + x, y: ny + y };
}
// a link's path plus the point where its label sits; links that run backwards (to the next row) loop round
function route(a, b) {
  if (b.x >= a.x + 30) {
    const dx = Math.max(40, (b.x - a.x) / 2);
    return { d: `M${a.x},${a.y} C${a.x + dx},${a.y} ${b.x - dx},${b.y} ${b.x},${b.y}`, mx: (a.x + b.x) / 2, my: (a.y + b.y) / 2 };
  }
  const lane = b.y > a.y + 60 ? b.y - 46 : Math.max(a.y, b.y) + 120;
  const r = 34;
  return {
    d: `M${a.x},${a.y} C${a.x + 2 * r},${a.y} ${a.x + 2 * r},${lane} ${a.x},${lane} L${b.x},${lane} C${b.x - 2 * r},${lane} ${b.x - 2 * r},${b.y} ${b.x},${b.y}`,
    mx: (a.x + b.x) / 2, my: lane,
  };
}
const MARKERS = `<defs>${["good", "bad", "plain", "sel"].map((t) => `<marker id="arr-${t}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,1 L9,5 L0,9 z" class="tip ${t}"/></marker>`).join("")}</defs>`;
function renderEdges(temp) {
  const lines = [], labels = [];
  graph.edges.forEach((e, i) => {
    const a = portPos(e.from, e.port), b = portPos(e.to);
    if (!a || !b) return;
    const { d, mx, my } = route(a, { x: b.x - 6, y: b.y });
    const t = tone(e.port), on = sel?.kind === "edge" && sel.index === i;
    lines.push(`<g class="link ${t} ${on ? "sel" : ""}"><path d="${d}" class="glow"/><path d="${d}" class="line" marker-end="url(#arr-${on ? "sel" : t})"/>
      ${STILL ? "" : `<path d="${d}" class="flow"/>`}<path d="${d}" class="hit" data-edge="${i}"/></g>`);
    // short hops already read from the exit's own label on the block; long and looping links get a tag
    if (e.port !== "next" && (b.x - a.x > 140 || b.x < a.x)) {
      const txt = PORT[e.port] || e.port, w = txt.length * 6.3 + 16;
      labels.push(`<g class="tag ${t}" transform="translate(${mx},${my})"><rect x="${-w / 2}" y="-10" width="${w}" height="20" rx="10"/><text y="4">${esc(txt)}</text></g>`);
    }
  });
  if (temp) lines.push(`<path class="temp" d="${route(temp.a, temp.b).d}"/>`);
  $("edges").innerHTML = MARKERS + lines.join("") + labels.join("");
  drawMap();
}

// ------------------------------------------------------------------ minimap
const MAP_W = 150, MAP_H = 96;
function bounds() {
  if (!graph.nodes.length) return { x: 0, y: 0, w: 800, h: 500 };
  const xs = graph.nodes.map((n) => n.x), ys = graph.nodes.map((n) => n.y);
  const x = Math.min(...xs) - 40, y = Math.min(...ys) - 40;
  return { x, y, w: Math.max(...xs) + 256 - x, h: Math.max(...ys) + 190 - y };
}
let mapScale = 1, mapBox = null;
function drawMap() {
  const m = $("minimap");
  if (!m) return;
  const b = bounds(), r = $("wrap").getBoundingClientRect();
  const vw = { x: -view.x / view.z, y: -view.y / view.z, w: r.width / view.z, h: r.height / view.z };
  const x0 = Math.min(b.x, vw.x), y0 = Math.min(b.y, vw.y);
  const w = Math.max(b.x + b.w, vw.x + vw.w) - x0, h = Math.max(b.y + b.h, vw.y + vw.h) - y0;
  // the map only earns its place when the flow runs past the edges of the canvas
  m.hidden = b.x >= vw.x && b.y >= vw.y && b.x + b.w <= vw.x + vw.w && b.y + b.h <= vw.y + vw.h;
  mapScale = Math.min(MAP_W / w, MAP_H / h);
  mapBox = { x0, y0 };
  const S = (v) => (v * mapScale).toFixed(1);
  m.innerHTML = `<svg width="${MAP_W}" height="${MAP_H}" aria-hidden="true">${graph.nodes.map((n) =>
    `<rect class="${spec(n).group}" x="${S(n.x - x0)}" y="${S(n.y - y0)}" width="${S(216)}" height="${S(96)}" rx="2"/>`).join("")}
    <rect class="view" x="${S(vw.x - x0)}" y="${S(vw.y - y0)}" width="${S(vw.w)}" height="${S(vw.h)}" rx="3"/></svg>`;
}
function mapJump(ev) {
  if (!mapBox) return;
  const r = $("minimap").getBoundingClientRect(), w = $("wrap").getBoundingClientRect();
  const wx = (ev.clientX - r.left) / mapScale + mapBox.x0, wy = (ev.clientY - r.top) / mapScale + mapBox.y0;
  view.x = w.width / 2 - wx * view.z;
  view.y = w.height / 2 - wy * view.z;
  applyView();
}

// ------------------------------------------------------------------ tidy up: columns by step, wrapping into rows of four
// (same rules as workflows.layout() on the server, so ready-made flows open already tidy)
const COLW = 290, ROWH = 168, WRAP = 4, BANDGAP = 64, SECGAP = 110;
function tidy() {
  const byId = new Map(graph.nodes.map((n) => [n.id, n]));
  const portIx = (e) => spec(byId.get(e.from)).ports.indexOf(e.port);
  const out = (id) => graph.edges.filter((e) => e.from === id && byId.has(e.to)).sort((p, q) => portIx(p) - portIx(q));
  const placed = new Set();
  let top = 40;
  const section = (roots) => {
    const depth = new Map(), order = [], queue = [];
    for (const r of roots) if (!placed.has(r.id)) { placed.add(r.id); depth.set(r.id, 0); queue.push(r.id); }
    while (queue.length) {
      const id = queue.shift();
      order.push(id);
      for (const e of out(id)) if (!placed.has(e.to)) { placed.add(e.to); depth.set(e.to, depth.get(id) + 1); queue.push(e.to); }
    }
    if (!order.length) return;
    const rows = new Map(), at = new Map();
    for (const id of order) { const d = depth.get(id), r = rows.get(d) || 0; rows.set(d, r + 1); at.set(id, [d, r]); }
    const bands = Math.floor(Math.max(...depth.values()) / WRAP) + 1, bandTop = [];
    let y = top;
    for (let b = 0; b < bands; b++) {
      bandTop.push(y);
      let most = 1;
      for (let c = 0; c < WRAP; c++) most = Math.max(most, rows.get(b * WRAP + c) || 0);
      y += most * ROWH + BANDGAP;
    }
    for (const [id, [d, r]] of at) { const n = byId.get(id); n.x = 40 + (d % WRAP) * COLW; n.y = bandTop[Math.floor(d / WRAP)] + r * ROWH; }
    top = y - BANDGAP + SECGAP;
  };
  const group = (n) => spec(n).group;
  section(graph.nodes.filter((n) => group(n) === "trigger"));
  section(graph.nodes.filter((n) => group(n) === "event"));
  section(graph.nodes.filter((n) => !placed.has(n.id)));
}

function applyView() {
  $("world").style.transform = `translate(${view.x}px, ${view.y}px) scale(${view.z})`;
  $("wrap").style.backgroundPosition = `${view.x}px ${view.y}px`;
  $("wrap").style.backgroundSize = `${22 * view.z}px ${22 * view.z}px`;
  drawMap();
}
function toWorld(ev) {
  const r = $("wrap").getBoundingClientRect();
  return { x: (ev.clientX - r.left - view.x) / view.z, y: (ev.clientY - r.top - view.y) / view.z };
}
// fit the flow's width so blocks stay readable (never below 70%); tall flows scroll down
function fitView() {
  const r = $("wrap").getBoundingClientRect();
  if (!graph.nodes.length) return { x: 40, y: 30, z: 1 };
  const b = bounds();
  const z = Math.max(0.7, Math.min(1, (r.width - 40) / b.w, Math.max((r.height - 40) / b.h, 0.7)));
  return { z, x: Math.max(20, (r.width - b.w * z) / 2) - b.x * z, y: 20 - b.y * z };
}
function glide(to, ms = 650) {
  const w = $("world");
  if (STILL) { view = to; return applyView(); }
  w.style.transition = `transform ${ms}ms cubic-bezier(.16, 1, .3, 1)`;
  view = to;
  applyView();
  setTimeout(() => { w.style.transition = ""; }, ms + 30);
}
function fit() { glide(fitView()); }
// the canvas flies in when a workflow opens: from slightly zoomed out and faded, into place
function flyIn() {
  const to = fitView(), r = $("wrap").getBoundingClientRect();
  $("world").classList.add("enter");
  setTimeout(() => $("world").classList.remove("enter"), 1600);
  if (STILL) { view = to; return applyView(); }
  const z0 = to.z * 0.82;
  view = { z: z0, x: r.width / 2 - ((r.width / 2 - to.x) / to.z) * z0, y: r.height / 3 - ((r.height / 3 - to.y) / to.z) * z0 };
  applyView();
  requestAnimationFrame(() => requestAnimationFrame(() => glide(to, 900)));
}

// ------------------------------------------------------------------ canvas interaction
let drag = null;
$("wrap").addEventListener("pointerdown", (ev) => {
  if (ev.button !== 0 || ev.target.closest(".zoom, .minimap, .problems")) return;
  const dot = ev.target.closest(".dot[data-port]");
  const nodeEl = ev.target.closest(".node");
  const edge = ev.target.closest("path[data-edge]");
  $("wrap").focus({ preventScroll: true });
  if (dot && canEdit()) {
    const from = nodeEl.dataset.id;
    drag = { kind: "link", from, port: dot.dataset.port, a: portPos(from, dot.dataset.port) };
  } else if (nodeEl) {
    select({ kind: "node", id: nodeEl.dataset.id });
    const n = nodeById(nodeEl.dataset.id), p = toWorld(ev);
    drag = canEdit() ? { kind: "node", n, dx: p.x - n.x, dy: p.y - n.y, moved: false } : null;
  } else if (edge) {
    select({ kind: "edge", index: Number(edge.dataset.edge) });
  } else {
    select(null);
    drag = { kind: "pan", sx: ev.clientX - view.x, sy: ev.clientY - view.y };
    $("wrap").classList.add("panning");
  }
  if (drag) $("wrap").setPointerCapture(ev.pointerId);
});
$("wrap").addEventListener("pointermove", (ev) => {
  if (!drag) return;
  if (drag.kind === "pan") { view.x = ev.clientX - drag.sx; view.y = ev.clientY - drag.sy; applyView(); }
  else if (drag.kind === "node") {
    const p = toWorld(ev);
    drag.n.x = Math.round((p.x - drag.dx) / 10) * 10;
    drag.n.y = Math.round((p.y - drag.dy) / 10) * 10;
    drag.moved = true;
    const el = $("nodes").querySelector(`.node[data-id="${CSS.escape(drag.n.id)}"]`);
    el.style.left = `${drag.n.x}px`; el.style.top = `${drag.n.y}px`;
    renderEdges();
  } else if (drag.kind === "link") {
    renderEdges({ a: drag.a, b: toWorld(ev) });
    $("nodes").querySelectorAll(".node").forEach((el) => el.classList.remove("drop-ok"));
    const over = document.elementFromPoint(ev.clientX, ev.clientY)?.closest(".node");
    if (over && linkable(drag.from, over.dataset.id)) over.classList.add("drop-ok");
  }
});
$("wrap").addEventListener("pointerup", (ev) => {
  if (!drag) return;
  $("wrap").classList.remove("panning");
  if (drag.kind === "node" && drag.moved) setDirty();
  if (drag.kind === "link") {
    const over = document.elementFromPoint(ev.clientX, ev.clientY)?.closest(".node");
    if (over && linkable(drag.from, over.dataset.id)) {
      graph.edges = graph.edges.filter((e) => !(e.from === drag.from && e.port === drag.port));
      graph.edges.push({ from: drag.from, port: drag.port, to: over.dataset.id });
      setDirty();
    }
    renderNodes();
  }
  drag = null;
});
function linkable(from, to) {
  const t = nodeById(to);
  return t && from !== to && !["trigger", "event"].includes(spec(t).group);
}
$("wrap").addEventListener("wheel", (ev) => {
  ev.preventDefault();
  const r = $("wrap").getBoundingClientRect();
  const mx = ev.clientX - r.left, my = ev.clientY - r.top;
  const z = Math.max(0.3, Math.min(1.8, view.z * (ev.deltaY < 0 ? 1.1 : 0.9)));
  view.x = mx - ((mx - view.x) * z) / view.z;
  view.y = my - ((my - view.y) * z) / view.z;
  view.z = z;
  applyView();
}, { passive: false });
$("zoomIn").onclick = () => { view.z = Math.min(1.8, view.z * 1.15); applyView(); };
$("zoomOut").onclick = () => { view.z = Math.max(0.3, view.z / 1.15); applyView(); };
$("zoomFit").onclick = fit;
$("tidyBtn").onclick = () => {
  tidy();
  setDirty();
  $("nodes").classList.add("moving");
  renderNodes();
  setTimeout(() => { $("nodes").classList.remove("moving"); renderEdges(); }, 520);
  fit();
};
let mapDrag = false;
$("minimap").addEventListener("pointerdown", (ev) => { mapDrag = true; $("minimap").setPointerCapture(ev.pointerId); mapJump(ev); });
$("minimap").addEventListener("pointermove", (ev) => { if (mapDrag) mapJump(ev); });
$("minimap").addEventListener("pointerup", () => { mapDrag = false; });

$("wrap").addEventListener("keydown", (ev) => {
  if (!sel || !canEdit()) return;
  if (ev.key === "Delete" || ev.key === "Backspace") { ev.preventDefault(); removeSelected(); }
  const step = ev.shiftKey ? 50 : 10;
  const mv = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[ev.key];
  if (mv && sel.kind === "node") {
    ev.preventDefault();
    const n = nodeById(sel.id);
    n.x += mv[0]; n.y += mv[1];
    renderNodes(); setDirty();
  }
});
document.addEventListener("keydown", (ev) => {
  if ((ev.ctrlKey || ev.metaKey) && ev.key === "s" && !$("editView").hidden) { ev.preventDefault(); save(); }
});

function removeSelected() {
  if (sel?.kind === "node") {
    graph.nodes = graph.nodes.filter((n) => n.id !== sel.id);
    graph.edges = graph.edges.filter((e) => e.from !== sel.id && e.to !== sel.id);
  } else if (sel?.kind === "edge") {
    graph.edges.splice(sel.index, 1);
  }
  sel = null;
  setDirty();
  renderNodes();
  renderInspector();
}

function select(s) {
  sel = s;
  $("nodes").querySelectorAll(".node").forEach((el) => el.classList.toggle("sel", s?.kind === "node" && el.dataset.id === s.id));
  renderEdges();
  renderInspector();
}

function addBlock(type, config = {}, at = null) {
  if (!canEdit()) return;
  const r = $("wrap").getBoundingClientRect();
  const p = at || { x: (r.width / 2 - view.x) / view.z - 100, y: (r.height / 2 - view.y) / view.z - 40 };
  const n = { id: newId(type), type, x: Math.round(p.x / 10) * 10, y: Math.round(p.y / 10) * 10, config: JSON.parse(JSON.stringify(config)) };
  graph.nodes.push(n);
  // link the selected block's first free exit to the new block: building a flow is click, click, click
  const from = sel?.kind === "node" && nodeById(sel.id);
  if (from && linkable(from.id, n.id)) {
    const free = spec(from).ports.find((p2) => !graph.edges.some((e) => e.from === from.id && e.port === p2));
    if (free) {
      graph.edges.push({ from: from.id, port: free, to: n.id });
      if (!at) { n.x = from.x + 260; n.y = from.y + 40 * spec(from).ports.indexOf(free); }
    }
  }
  setDirty();
  renderNodes();
  select({ kind: "node", id: n.id });
  requestAnimationFrame(() => ensureVisible(n));
}
// a new block is never left off-screen: the canvas glides to it
function ensureVisible(n) {
  const r = $("wrap").getBoundingClientRect();
  const x = n.x * view.z + view.x, y = n.y * view.z + view.y;
  if (x > 20 && y > 20 && x + 216 * view.z < r.width - 20 && y + 120 * view.z < r.height - 20) return;
  glide({ ...view, x: r.width / 2 - (n.x + 108) * view.z, y: r.height / 2 - (n.y + 60) * view.z }, 450);
}

// ------------------------------------------------------------------ palette
function palItems() {
  const q = $("palSearch").value.trim().toLowerCase();
  const hit = (...xs) => !q || xs.some((x) => String(x || "").toLowerCase().includes(q));
  if (tab === "blocks") {
    return Object.entries(GROUPS).map(([g, title]) => {
      const items = Object.entries(lib.blocks).filter(([, b]) => b.group === g && hit(b.label, b.help))
        .map(([type, b]) => `<button class="pal-item" draggable="true" data-type="${type}" title="${esc(b.help)}">
          <span class="ic ${b.group}">${esc(b.icon)}</span><span>${esc(b.label)}</span><span></span></button>`).join("");
      return items ? `<div class="pal-group">${esc(title)}</div>${items}` : "";
    }).join("");
  }
  const sector = $("palSector").value;
  const cards = lib.cards.filter((c) => c.kind === "block" && (tab === "mine" ? !c.preset : c.preset && (sector === "all" || c.sector === sector))
    && hit(c.name, c.sector, lib.blocks[c.block.type].label));
  if (!cards.length) {
    return `<p class="sub">${tab === "mine" ? "No cards yet. Select a block on the canvas, set it up, then press <strong>Save as my card</strong> to reuse it in any workflow." : "No cards for this sector."}</p>`;
  }
  return cards.map((c) => `<div class="pal-item" draggable="true" data-card="${esc(c.id)}" title="${esc(lib.blocks[c.block.type].label)}">
      <span class="ic ${lib.blocks[c.block.type].group}">${esc(lib.blocks[c.block.type].icon)}</span>
      <span>${esc(c.name)}<small>${esc(lib.sectors[c.sector] || c.sector)} · ${esc(lib.blocks[c.block.type].label)}</small></span>
      ${!c.preset && canEdit() ? `<button class="x" data-delcard="${esc(c.id)}" aria-label="Delete card ${esc(c.name)}">×</button>` : "<span></span>"}</div>`).join("");
}
function renderPalette() {
  $("palSector").hidden = tab !== "sector";
  $("palList").innerHTML = palItems();
}
document.querySelector(".tabs").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-tab]");
  if (!b) return;
  tab = b.dataset.tab;
  document.querySelectorAll(".tabs button").forEach((x) => { x.classList.toggle("on", x === b); x.setAttribute("aria-selected", x === b); });
  renderPalette();
});
$("palSearch").addEventListener("input", renderPalette);
$("palSector").addEventListener("change", renderPalette);
function cardBlock(id) { return lib.cards.find((c) => c.id === id)?.block; }
$("palList").addEventListener("click", async (e) => {
  const del = e.target.closest("button[data-delcard]");
  if (del) {
    if (!confirm("Delete this card? Workflows that already use it are not changed.")) return;
    await api(`/workflow-cards/${encodeURIComponent(del.dataset.delcard)}`, { method: "DELETE" });
    lib = await api("/workflows/blocks");
    return renderPalette();
  }
  const it = e.target.closest(".pal-item");
  if (!it) return;
  if (it.dataset.type) addBlock(it.dataset.type);
  else { const b = cardBlock(it.dataset.card); if (b) addBlock(b.type, b.config); }
});
$("palList").addEventListener("dragstart", (e) => {
  const it = e.target.closest(".pal-item");
  if (!it) return;
  e.dataTransfer.setData("text/astra-block", it.dataset.type || `card:${it.dataset.card}`);
  e.dataTransfer.effectAllowed = "copy";
});
$("wrap").addEventListener("dragover", (e) => { if (e.dataTransfer.types.includes("text/astra-block")) e.preventDefault(); });
$("wrap").addEventListener("drop", (e) => {
  const v = e.dataTransfer.getData("text/astra-block");
  if (!v) return;
  e.preventDefault();
  const p = toWorld(e);
  const at = { x: p.x - 100, y: p.y - 20 };
  if (v.startsWith("card:")) { const b = cardBlock(v.slice(5)); if (b) addBlock(b.type, b.config, at); }
  else addBlock(v, {}, at);
});

// ------------------------------------------------------------------ inspector
function fieldHtml(n, f) {
  const v = cfgVal(n, f.key);
  const dis = canEdit() ? "" : "disabled";
  if (f.kind === "message") {
    const t = textOf(v);
    const langs = lib.languages;
    if (!langs.some((l) => l.code === editLang)) editLang = "en";
    return `<label>${esc(f.label)}
      <div class="lang-tabs" role="tablist" aria-label="Language">${langs.map((l) => `<button type="button" data-lang="${l.code}" class="${l.code === editLang ? "on" : ""} ${t[l.code] ? "has" : ""}" title="${esc(l.name)}">${l.code.toUpperCase()}</button>`).join("")}</div>
      <textarea class="input" data-msg="${f.key}" ${dis} placeholder="${editLang === "en" ? "What Astra says (English)" : `In ${esc(langs.find((l) => l.code === editLang).name)}. Blank = English is used.`}">${esc(t[editLang] || "")}</textarea></label>
      <div class="vars">${["{name}", "{first_name}", "{business}", ...answerKeys().map((k) => `{answer.${k}}`)].map((x) => `<button type="button" data-ins="${esc(x)}" ${dis}>${esc(x)}</button>`).join("")}</div>`;
  }
  if (f.kind === "select") {
    return `<label>${esc(f.label)}<select class="input" data-key="${f.key}" ${dis}>${f.options.map((o) => `<option ${o === v ? "selected" : ""}>${esc(o)}</option>`).join("")}</select></label>`;
  }
  if (f.kind === "days") {
    return `<div><strong style="font-size:13px">${esc(f.label)}</strong><div class="days">${Object.entries(DAY).map(([d, l]) => `<label><input type="checkbox" data-day="${d}" ${(v || []).includes(d) ? "checked" : ""} ${dis}>${l}</label>`).join("")}</div></div>`;
  }
  if (f.kind === "textarea") {
    return `<label>${esc(f.label)}<textarea class="input" data-key="${f.key}" maxlength="${f.max || 600}" ${dis}>${esc(v || "")}</textarea></label>`;
  }
  const type = { number: "number", time: "time", url: "url" }[f.kind] || "text";
  return `<label>${esc(f.label)}<input class="input" type="${type}" data-key="${f.key}" value="${esc(v ?? "")}" ${f.placeholder ? `placeholder="${esc(f.placeholder)}"` : ""}
    ${f.min != null ? `min="${f.min}" max="${f.max}"` : ""} ${type === "url" ? 'placeholder="https://"' : ""} ${dis}></label>`;
}
function answerKeys() {
  return [...new Set(graph.nodes.map((n) => (n.config || {}).save_as).filter(Boolean))];
}

let detailsOpen = false;
function showInspector(on) {
  $("inspector").hidden = !on;
  document.querySelector(".builder").classList.toggle("ins-open", on);
  $("detailsBtn").setAttribute("aria-pressed", String(detailsOpen && !sel));
}
const CLOSE = '<button type="button" class="ins-close" id="insClose" aria-label="Close panel">×</button>';
function renderInspector() {
  const box = $("inspector");
  showInspector(Boolean(sel) || detailsOpen);
  if (sel?.kind === "edge") {
    const e = graph.edges[sel.index];
    box.innerHTML = `${CLOSE}<h3>Link</h3><p class="help">From <strong>${esc(spec(nodeById(e.from)).label)}</strong> (${esc(PORT[e.port] || e.port)}) to <strong>${esc(spec(nodeById(e.to)).label)}</strong>.</p>
      ${canEdit() ? '<div class="ins-actions"><button class="btn small danger" id="insDel">Remove link</button></div>' : ""}`;
    $("insDel")?.addEventListener("click", removeSelected);
    return;
  }
  const n = sel?.kind === "node" && nodeById(sel.id);
  if (!n) {
    if (!detailsOpen) { box.innerHTML = ""; return; }
    box.innerHTML = `${CLOSE}<h3>${esc(wf.name)}</h3>
      <label>Description<textarea class="input" id="wfDesc" maxlength="300" ${canEdit() ? "" : "disabled"}>${esc(wf.description || "")}</textarea></label>
      <ol class="tips">
        <li>Start with a <strong>trigger</strong>: how the call begins.</li>
        <li>Add <strong>call steps</strong> in order. Select a block, then click another block in the list: it links automatically.</li>
        <li>Each exit (Yes / No, Matches / Doesn't match…) can go to a different block.</li>
        <li>Use <strong>When the call ends</strong> for follow-ups such as calling again or notifying your CRM.</li>
        <li>Lines you type are spoken as written; add each language you need (Astra's built-in lines already speak all 11).</li>
      </ol>
      <p class="help">The customer can always say stop, call me later, talk to a person, repeat, or switch language, on any block.</p>`;
    $("wfDesc").addEventListener("input", (e) => { wf.description = e.target.value; setDirty(); });
    return;
  }
  const s = spec(n);
  box.innerHTML = `${CLOSE}<h3><span class="ic ${s.group}">${esc(s.icon)}</span>${esc(s.label)}</h3><p class="help">${esc(s.help)}</p>
    ${s.config.map((f) => fieldHtml(n, f)).join("") || '<p class="help">Nothing to set up: this block uses Astra\'s reviewed lines in all 11 languages.</p>'}
    ${canEdit() ? `<div class="ins-actions">
      ${["call", "action"].includes(s.group) && s.config.length ? '<button class="btn small" id="insCard">Save as my card</button>' : ""}
      <button class="btn small" id="insDup">Duplicate</button><span class="spacer"></span>
      <button class="btn small danger" id="insDel">Delete block</button></div>` : ""}`;
  box.querySelectorAll("[data-key]").forEach((el) => el.addEventListener("input", () => {
    let val = el.value;
    if (el.type === "number") val = val === "" ? null : Number(val);
    n.config = { ...(n.config || {}), [el.dataset.key]: val };
    setDirty(); refreshNode(n);
  }));
  box.querySelectorAll("[data-day]").forEach((el) => el.addEventListener("change", () => {
    n.config = { ...(n.config || {}), days: [...box.querySelectorAll("[data-day]:checked")].map((x) => x.dataset.day) };
    setDirty(); refreshNode(n);
  }));
  box.querySelectorAll("textarea[data-msg]").forEach((el) => el.addEventListener("input", () => {
    const t = { ...textOf(cfgVal(n, el.dataset.msg)) };
    if (el.value.trim()) t[editLang] = el.value; else delete t[editLang];
    n.config = { ...(n.config || {}), [el.dataset.msg]: t };
    box.querySelector(`.lang-tabs button[data-lang="${editLang}"]`)?.classList.toggle("has", Boolean(el.value.trim()));
    setDirty(); refreshNode(n);
  }));
  box.querySelectorAll(".lang-tabs button").forEach((b) => b.addEventListener("click", () => { editLang = b.dataset.lang; renderInspector(); }));
  box.querySelectorAll("button[data-ins]").forEach((b) => b.addEventListener("click", () => {
    const ta = box.querySelector("textarea[data-msg]");
    const at = ta.selectionStart ?? ta.value.length;
    ta.value = ta.value.slice(0, at) + b.dataset.ins + ta.value.slice(ta.selectionEnd ?? at);
    ta.dispatchEvent(new Event("input"));
    ta.focus();
  }));
  $("insDel")?.addEventListener("click", removeSelected);
  $("insDup")?.addEventListener("click", () => {
    const copy = { ...JSON.parse(JSON.stringify(n)), id: newId(n.type), x: n.x + 30, y: n.y + 30 };
    graph.nodes.push(copy); setDirty(); renderNodes(); select({ kind: "node", id: copy.id });
  });
  $("insCard")?.addEventListener("click", () => openCardDialog({ kind: "block", block: { type: n.type, config: n.config || {} } }));
}
function refreshNode(n) {
  const el = $("nodes").querySelector(`.node[data-id="${CSS.escape(n.id)}"] .sum`);
  if (el) el.textContent = summary(n);
}

// ------------------------------------------------------------------ cards: save a block or the whole flow
let cardDraft = null;
function openCardDialog(draft) {
  cardDraft = draft;
  $("cardTitle").textContent = draft.kind === "flow" ? "Save this flow as a card" : "Save this block as a card";
  $("cardHelp").textContent = draft.kind === "flow"
    ? "Your team can start new workflows from it (New workflow → your sector)."
    : "It appears under My cards, ready to drop into any workflow.";
  $("cardName").value = draft.kind === "flow" ? wf.name : "";
  $("sectorList").innerHTML = Object.entries(lib.sectors).map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join("");
  $("cardSector").value = localStorage.getItem("astra.sector") || "general";
  $("cardDlg").showModal();
}
$("cardDlg").addEventListener("close", async () => {
  if ($("cardDlg").returnValue !== "ok" || !cardDraft) return;
  const sector = $("cardSector").value.trim() || "general";
  localStorage.setItem("astra.sector", sector);
  try {
    if (cardDraft.kind === "flow" && dirty) await save();
    await api("/workflow-cards", { method: "POST", body: { name: $("cardName").value.trim(), sector, ...cardDraft, ...(cardDraft.kind === "flow" ? { workflow_id: wf.id } : {}) } });
    lib = await api("/workflows/blocks");
    renderPalette();
    note(`Card saved under ${esc(lib.sectors[sector] || sector)}.`);
  } catch (err) { note(esc(err.message), "bad"); }
});
$("cardFlowBtn").addEventListener("click", () => openCardDialog({ kind: "flow" }));
$("inspector").addEventListener("click", (e) => {
  if (!e.target.closest("#insClose")) return;
  detailsOpen = false;
  select(null);
});
$("detailsBtn").addEventListener("click", () => { detailsOpen = !(detailsOpen && !sel); select(null); });
$("problems").addEventListener("click", (e) => {
  const b = e.target.closest(".chip-warn");
  if (!b) return;
  const ul = $("problems").querySelector("ul");
  ul.hidden = !ul.hidden;
  b.setAttribute("aria-expanded", String(!ul.hidden));
});

// ------------------------------------------------------------------ save, switch on, test
let lastProblems = [];
// while the flow is just being started the hint says what to do; the readiness note comes once there is a flow to check
function showProblems(list = lastProblems) {
  lastProblems = list;
  const show = list.length > 0 && graph.nodes.length > 2;
  $("problems").hidden = !show;
  $("problems").innerHTML = show ? `<button type="button" class="chip-warn" aria-expanded="false">Not ready yet: ${list.length} ${list.length > 1 ? "steps" : "step"} to finish</button><ul hidden>${list.map((p) => `<li>${esc(p)}</li>`).join("")}</ul>` : "";
}
function renderState() {
  $("wfState").innerHTML = wf.active ? '<span class="pill Completed">● Switched on</span>' : '<span class="pill Pending">Off</span>';
  $("toggleBtn").textContent = wf.active ? "Switch off" : "Switch on";
}
async function save() {
  try {
    const r = await api(`/workflows/${wf.id}`, { method: "PUT", body: { name: $("wfName").value.trim() || wf.name, description: wf.description || "", graph } });
    wf = r;
    setDirty(false);
    showProblems(r.problems);
    renderState();
    note(r.problems.length ? "Saved as a draft. Fix the items on the canvas to run it." : "Saved.");
  } catch (err) { note(esc(err.message), "bad"); throw err; }
}
$("saveBtn").addEventListener("click", () => save().catch(() => {}));
$("wfName").addEventListener("input", () => setDirty());
$("toggleBtn").addEventListener("click", async () => {
  try {
    if (dirty) await save();
    wf = { ...wf, ...(await api(`/workflows/${wf.id}/active`, { method: "POST", body: { active: !wf.active } })) };
    renderState();
    note(wf.active ? "Switched on: its triggers now start calls automatically." : "Switched off.");
  } catch (err) { note(esc(err.message), "bad"); }
});
$("testBtn").addEventListener("click", async () => {
  try {
    if (dirty) await save();
    if (wf.problems.length) return note("Fix the items listed on the canvas first.", "warn");
    const customers = await api("/customers");
    if (!customers.length) return note("Add a customer first (Customers → Upload CSV).", "warn");
    $("testWho").innerHTML = customers.map((c) => `<option value="${esc(c.id)}">${esc(c.name)} · ${esc(c.language)}</option>`).join("");
    $("testDlg").showModal();
  } catch (err) { note(esc(err.message), "bad"); }
});
$("testDlg").addEventListener("close", () => {
  if ($("testDlg").returnValue !== "ok") return;
  location.href = `/call.html?customer=${encodeURIComponent($("testWho").value)}&flow=${encodeURIComponent(`flow:${wf.id}`)}`;
});

// the builder fills exactly the rest of the window, whatever the header and banners above it take
function sizeBuilder() {
  const b = document.querySelector(".builder");
  b.style.height = `${Math.max(480, innerHeight - b.getBoundingClientRect().top - 14)}px`;
  drawMap();
}
async function showEditor(id) {
  $("editView").hidden = false;
  wf = await api(`/workflows/${encodeURIComponent(id)}`);
  graph = wf.graph;
  graph.nodes ||= []; graph.edges ||= [];
  graph.nodes.forEach((n) => { n.x = Number(n.x) || 0; n.y = Number(n.y) || 0; });
  $("wfName").value = wf.name;
  $("wfName").disabled = !canEdit();
  for (const b of ["saveBtn", "toggleBtn", "cardFlowBtn", "tidyBtn"]) $(b).hidden = !canEdit();
  $("testBtn").hidden = !me.permissions.includes("calls");
  $("palSector").innerHTML = `<option value="all">All sectors</option>` + Object.entries(lib.sectors).map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join("");
  renderState();
  renderPalette();
  renderNodes();
  renderInspector();
  showProblems(wf.problems);
  setDirty(false);
  sizeBuilder();
  addEventListener("resize", sizeBuilder);
  requestAnimationFrame(() => { renderEdges(); flyIn(); });
  document.title = `${wf.name} · Workflows`;
}

(async () => {
  me = await staffNav();
  try {
    lib = await api("/workflows/blocks");
    const id = param("id");
    if (id) await showEditor(id); else await showList();
  } catch (err) {
    $("listView").hidden = false;
    note(`Could not load: ${esc(err.message)}`, "bad", "msg");
  }
})();
