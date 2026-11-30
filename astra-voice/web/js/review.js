import { api, esc, fmtTime, staffNav } from "./common.js";

const $ = (id) => document.getElementById(id);
const msg = (html, kind = "info") => { $("msg").innerHTML = html ? `<div class="banner ${kind}">${html}</div>` : ""; };

async function load() {
  let items;
  try { items = await api("/reviews"); } catch (e) { msg(esc(e.message), "bad"); return; }
  const corr = items.filter((x) => x.kind === "correction");
  const flags = items.filter((x) => x.kind === "flag");
  $("corr").innerHTML = corr.length ? corr.map((c) => `
    <tr>
      <td><strong>${esc(c.customer)}</strong></td>
      <td>${esc(c.field)}</td>
      <td class="addr">${esc(c.old)}</td>
      <td class="addr"><strong>${esc(c.new)}</strong></td>
      <td>${esc(fmtTime(c.at))}</td>
      <td><a href="/record.html?id=${encodeURIComponent(c.call_id)}">Record</a></td>
      <td style="text-align:right;white-space:nowrap">
        <button class="btn small primary" data-act="approve" data-call="${esc(c.call_id)}" data-i="${c.index}">Approve</button>
        <button class="btn small danger" data-act="reject" data-call="${esc(c.call_id)}" data-i="${c.index}">Reject</button>
      </td>
    </tr>`).join("") : `<tr><td colspan="7">Nothing to review. 🎉</td></tr>`;
  $("flags").innerHTML = flags.length ? flags.map((f) => `
    <tr>
      <td><strong>${esc(f.customer)}</strong></td>
      <td>${f.flags.map((x) => `<span class="tag">${esc(x)}</span>`).join(" ")}</td>
      <td>${esc(fmtTime(f.at))}</td>
      <td><a href="/record.html?id=${encodeURIComponent(f.call_id)}">Record</a></td>
      <td style="text-align:right"><button class="btn small" data-act="ack" data-call="${esc(f.call_id)}">Checked</button></td>
    </tr>`).join("") : `<tr><td colspan="5">No flagged calls.</td></tr>`;
}

document.body.addEventListener("click", async (e) => {
  const b = e.target.closest("button[data-act]");
  if (!b) return;
  b.disabled = true;
  try {
    if (b.dataset.act === "ack") {
      await api(`/calls/${encodeURIComponent(b.dataset.call)}/flags/ack`, { method: "POST" });
      msg("Marked as checked.");
    } else {
      const r = await api(`/calls/${encodeURIComponent(b.dataset.call)}/corrections/${b.dataset.i}`, { method: "POST", body: { decision: b.dataset.act } });
      msg(`${esc(r.status)}: ${esc(r.field)} → ${esc(r.new)}`, r.status.startsWith("Approved") ? "info" : "warn");
    }
  } catch (err) { msg(esc(err.message), "bad"); }
  load();
});
$("refresh").addEventListener("click", load);
staffNav().then(load);
