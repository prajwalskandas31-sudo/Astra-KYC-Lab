// Call queue: calls waiting to be dialled, in dialling order. Edit (time, workflow), reorder (drag or arrows,
// "Call next"), delete; retry failed ones. Every change is written to the audit log by the server.
import { api, esc, fmtTime, fmtWhen, pill, staffNav } from "./common.js";

const $ = (id) => document.getElementById(id);
let data = null;
let workflows = [];
let editing = null;   // id of the row being edited

function flash(html, kind = "info") {
  $("msg").innerHTML = html ? `<div class="banner ${kind}">${html}</div>` : "";
  if (html && kind === "info") setTimeout(() => { $("msg").innerHTML = ""; }, 6000);
}

const flowName = (it) => it.workflow || (it.flow === "form" ? "Form help" : "Standard KYC script");
// ISO -> value for <input type="datetime-local">, in India time (the picker's value is sent with +05:30)
const localInput = (iso) => new Date(new Date(iso).getTime() + 5.5 * 3600e3).toISOString().slice(0, 16);
const istISO = (v) => `${v}:00+05:30`;
const RESULT = { done: "Completed", failed: "Refused", cancelled: "No answer" };

function waitingRow(it, i, n) {
  const can = data.can_edit && it.status === "scheduled";
  if (editing === it.id) {
    return `<tr data-id="${esc(it.id)}" class="editing">
      <td></td><td class="num">${i + 1}</td>
      <td><strong>${esc(it.customer.name)}</strong><div class="num sub">${esc(it.customer.phone)}</div></td>
      <td><input type="datetime-local" class="select-sm" id="e_at" value="${esc(localInput(it.due_at))}"></td>
      <td><select class="select-sm" id="e_flow"><option value="kyc">Standard KYC script</option>
        ${workflows.map((w) => `<option value="flow:${esc(w.id)}" ${it.flow === `flow:${w.id}` ? "selected" : ""}>${esc(w.name)}</option>`).join("")}</select></td>
      <td class="sub">${esc(it.source_label)}</td>
      <td class="act"><div class="act-row">
        <button class="btn small" data-cancel type="button">Cancel</button>
        <button class="btn small primary" data-save="${esc(it.id)}" type="button">Save</button></div></td></tr>`;
  }
  return `<tr data-id="${esc(it.id)}" ${can ? 'draggable="true"' : ""}>
    <td class="grip" title="${can ? "Drag to change the order" : ""}">${can ? "⋮⋮" : ""}</td>
    <td class="num">${i + 1}</td>
    <td><strong>${esc(it.customer.name)}</strong><div class="num sub">${esc(it.customer.phone)}</div></td>
    <td class="num">${it.status === "dialing" ? pill("Dialling") : esc(fmtWhen(it.due_at))}${it.attempts ? `<div class="sub">attempt ${it.attempts + 1}</div>` : ""}</td>
    <td>${esc(flowName(it))}</td>
    <td class="sub">${esc(it.source_label)}${it.created_by ? ` · ${esc(it.created_by)}` : ""}${it.last_error ? `<div class="bad-text">${esc(it.last_error)}</div>` : ""}</td>
    <td class="act">${can ? `<div class="act-row">
      <button class="btn small icon" data-up="${esc(it.id)}" ${i === 0 ? "disabled" : ""} aria-label="Move ${esc(it.customer.name)} up" title="Move up">↑</button>
      <button class="btn small icon" data-down="${esc(it.id)}" ${i === n - 1 ? "disabled" : ""} aria-label="Move ${esc(it.customer.name)} down" title="Move down">↓</button>
      <button class="btn small" data-next="${esc(it.id)}" ${i === 0 ? "disabled" : ""} title="Dial this one in the next round">Call next</button>
      <button class="btn small" data-edit="${esc(it.id)}" type="button">Edit</button>
      <button class="btn small danger" data-del="${esc(it.id)}" type="button">Delete</button></div>` : ""}</td></tr>`;
}

function render() {
  const w = data.waiting;
  $("waitCount").textContent = w.length ? `(${w.length})` : "";
  $("hoursNote").innerHTML = data.phone_ready
    ? `From ${esc(data.number)} · ${esc(data.hours.replace("-", "–"))} IST · ${data.open_now ? "open now" : "<strong>closed now</strong>, resumes at the next opening"}`
    : "Phone calls are not set up: an admin adds Twilio on the Secrets screen.";
  $("waiting").innerHTML = w.length ? w.map((it, i) => waitingRow(it, i, w.length)).join("")
    : `<tr><td colspan="7" class="empty">Nothing waiting. Tick customers on the Customers page and press “Call now” or “Schedule”.</td></tr>`;
  $("recent").innerHTML = data.recent.length ? data.recent.map((it) => `<tr>
      <td><strong>${esc(it.customer.name)}</strong><div class="num sub">${esc(it.customer.phone)}</div></td>
      <td class="num">${esc(fmtTime(it.due_at))}</td>
      <td>${pill(RESULT[it.status] || it.status).replace(/>[^<]*</, `>${esc(it.status)}<`)}${it.last_error ? `<div class="sub">${esc(it.last_error)}</div>` : ""}</td>
      <td class="sub">${esc(it.source_label)}</td>
      <td class="act"><div class="act-row">${it.call_id ? `<a class="btn small" href="/record.html?id=${encodeURIComponent(it.call_id)}">Record</a>` : ""}
        ${data.can_edit && it.status !== "done" ? `<button class="btn small" data-retry="${esc(it.id)}" type="button">Retry</button>` : ""}</div></td></tr>`).join("")
    : `<tr><td colspan="5" class="empty">No finished calls yet.</td></tr>`;
}

async function load() {
  try { data = await api("/queue"); render(); }
  catch (e) { $("waiting").innerHTML = `<tr><td colspan="7">Could not load the queue: ${esc(e.message)}</td></tr>`; }
}

async function saveOrder(ids) {
  try { await api("/queue/order", { method: "POST", body: { ids } }); flash("New order saved."); }
  catch (e) { flash(`Could not reorder: ${esc(e.message)}`, "bad"); }
  load();
}
const order = () => data.waiting.filter((x) => x.status === "scheduled").map((x) => x.id);
function move(id, by) {
  const ids = order();
  const i = ids.indexOf(id), j = i + by;
  if (i < 0 || j < 0 || j >= ids.length) return;
  [ids[i], ids[j]] = [ids[j], ids[i]];
  saveOrder(ids);
}

$("waiting").addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  try {
    if (b.dataset.up) return move(b.dataset.up, -1);
    if (b.dataset.down) return move(b.dataset.down, 1);
    if (b.dataset.next) { await api(`/queue/${encodeURIComponent(b.dataset.next)}/next`, { method: "POST" }); flash("Moved to the front of the queue."); }
    if (b.dataset.edit) { editing = b.dataset.edit; return render(); }
    if (b.hasAttribute("data-cancel")) { editing = null; return render(); }
    if (b.dataset.save) {
      const at = $("e_at").value;
      await api(`/queue/${encodeURIComponent(b.dataset.save)}`, { method: "PATCH",
        body: { flow: $("e_flow").value, ...(at ? { due_at: istISO(at) } : {}) } });
      editing = null;
      flash("Saved. Times outside calling hours move to the next opening.");
    }
    if (b.dataset.del) {
      if (b.dataset.armed !== "1") {   // two clicks, like everywhere else in Astra
        b.dataset.armed = "1"; b.textContent = "Click to confirm";
        setTimeout(() => { b.dataset.armed = ""; b.textContent = "Delete"; }, 4000);
        return;
      }
      await api(`/queue/${encodeURIComponent(b.dataset.del)}`, { method: "DELETE" });
      flash("Removed from the queue.");
    }
  } catch (err) { flash(esc(err.message), "bad"); }
  load();
});

$("recent").addEventListener("click", async (e) => {
  const b = e.target.closest("button[data-retry]");
  if (!b) return;
  try { await api(`/queue/${encodeURIComponent(b.dataset.retry)}/retry`, { method: "POST" }); flash("Back in the queue."); }
  catch (err) { flash(esc(err.message), "bad"); }
  load();
});

// drag and drop to reorder
let dragId = null;
$("waiting").addEventListener("dragstart", (e) => {
  const tr = e.target.closest("tr[draggable]");
  if (!tr) return;
  dragId = tr.dataset.id;
  tr.classList.add("dragging");
  e.dataTransfer.effectAllowed = "move";
});
$("waiting").addEventListener("dragover", (e) => {
  const tr = e.target.closest("tr[draggable]");
  if (!dragId || !tr || tr.dataset.id === dragId) return;
  e.preventDefault();
  const dragged = $("waiting").querySelector(`tr[data-id="${CSS.escape(dragId)}"]`);
  const r = tr.getBoundingClientRect();
  tr.parentNode.insertBefore(dragged, e.clientY > r.top + r.height / 2 ? tr.nextSibling : tr);
});
$("waiting").addEventListener("dragend", () => {
  if (!dragId) return;
  const ids = [...$("waiting").querySelectorAll("tr[draggable]")].map((tr) => tr.dataset.id);
  dragId = null;
  if (ids.join() !== order().join()) saveOrder(ids); else render();
});

$("refresh").addEventListener("click", load);

(async () => {
  await staffNav();
  try { workflows = (await api("/workflows")).filter((w) => !w.problems.length); } catch { workflows = []; }
  await load();
  setInterval(() => { if (!editing && !dragId) load(); }, 20000);   // the worker keeps dialling: stay current
})();
