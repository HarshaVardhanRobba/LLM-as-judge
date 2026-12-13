"""Build a self-contained HTML page for reading reports next to their findings.

Usage: uv run python -m scripts.make_report_viewer
Then open notes/report_viewer.html in a browser.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/raw/reports.jsonl"
SCORES = ROOT / "notes/draft_scores.json"
OUT = ROOT / "notes/report_viewer.html"

PAGE = r"""<!DOCTYPE html>
<html lang="en">
<meta charset="utf-8">
<title>Report reader</title>
<style>
* { box-sizing: border-box; }
body { margin: 0; font: 15px/1.6 system-ui, sans-serif; color: #1f2328; display: flex; flex-direction: column; height: 100vh; }
header { display: flex; gap: 8px; align-items: center; padding: 8px 12px; border-bottom: 1px solid #d8dee4; background: #f6f8fa; }
select, input, button, textarea { font: inherit; border: 1px solid #c9d1d9; border-radius: 6px; background: #fff; padding: 5px 9px; }
button { cursor: pointer; }
#pick { flex: 1; min-width: 0; }
main { flex: 1; display: grid; grid-template-columns: 1.15fr 1fr; min-height: 0; }
section { overflow-y: auto; padding: 16px 24px; }
#report { border-right: 1px solid #d8dee4; }
#question { background: #fff8c5; border: 1px solid #eadb7a; border-radius: 8px; padding: 10px 12px; font-weight: 600; }
#draft { border: 1px solid #c9d1d9; border-radius: 8px; padding: 10px 12px; margin-top: 10px; background: #f6f8fa; font-size: 14px; }
.score { display: inline-block; margin: 0 6px 6px 0; padding: 2px 8px; border-radius: 999px; }
.s1 { background: #ffebe9; color: #a40e26; } .s2 { background: #fff1c2; color: #7d4e00; } .s3 { background: #dafbe1; color: #116329; }
h1 { font-size: 20px; line-height: 1.35; } h2 { font-size: 16px; margin-top: 26px; }
.cite { color: #0969da; background: #ddf4ff; border: 0; border-radius: 4px; padding: 0 4px; font: 12px ui-monospace, monospace; cursor: pointer; }
.cite:hover { background: #b6e3ff; }
#search { width: 100%; position: sticky; top: 0; }
.finding { border: 1px solid #d8dee4; border-radius: 8px; padding: 10px 12px; margin-top: 10px; }
.finding.hit { border-color: #bf8700; background: #fff8c5; }
.finding.uncited { opacity: .6; }
.meta { font-size: 12px; color: #59636e; }
.meta b { font-family: ui-monospace, monospace; color: #1f2328; }
blockquote { margin: 6px 0; padding-left: 10px; border-left: 3px solid #d8dee4; color: #424a53; }
.finding a { font-size: 12px; color: #0969da; overflow-wrap: anywhere; }
footer { border-top: 1px solid #d8dee4; padding: 8px 12px; background: #f6f8fa; }
#note { width: 100%; height: 76px; resize: vertical; display: block; }
</style>
<header>
  <button id="prev">Previous</button>
  <select id="pick"></select>
  <button id="next">Next</button>
  <label><input type="checkbox" id="citedOnly"> cited findings only</label>
  <button id="download">Download my notes</button>
</header>
<main>
  <section id="report"></section>
  <section>
    <input id="search" placeholder="Search findings: F-012, or any word">
    <div id="findings"></div>
  </section>
</main>
<footer>
  <textarea id="note" placeholder="Your notes on this report. What is good? What is bad? Why? (saved in this browser as you type)"></textarea>
</footer>
<script>
const rows = __DATA__;
const $ = id => document.getElementById(id);
const esc = s => s.replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let i = 0;
const key = r => 'report-note:' + r.run_id;
const load = k => { try { return localStorage.getItem(k) || ''; } catch { return ''; } };
const save = (k, v) => { try { localStorage.setItem(k, v); } catch {} };

function inline(text) {
  return esc(text)
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/\[(F-\d+(?:\s*,\s*F-\d+)*)\]/g, (m, ids) =>
      ids.split(/\s*,\s*/).map(id => `<button class="cite" data-id="${id}">${id}</button>`).join(' '));
}
function markdown(md) {
  return md.split('\n').map(line => {
    let m;
    if ((m = line.match(/^(#{1,3}) (.*)/))) return `<h${m[1].length}>${inline(m[2])}</h${m[1].length}>`;
    if ((m = line.match(/^\s*[-*] (.*)/))) return `<div>&bull; ${inline(m[1])}</div>`;
    return line.trim() ? `<p>${inline(line)}</p>` : '';
  }).join('');
}
function draft(r) {
  const d = r.draft;
  if (!d) return '';
  const chips = Object.entries(d.scores).map(([k, v]) => `<span class="score s${v}">${k.replace('_', ' ')}: <b>${v}</b></span>`).join('');
  const check = d.check.split(/,\s*/).map(id => `<button class="cite" data-id="${esc(id)}">${esc(id)}</button>`).join(' ');
  return `<div id="draft"><div><b>Claude's draft scores</b> (check them)</div>${chips}<div>${esc(d.reason)}</div><div>Click to check: ${check}</div></div>`;
}
function filter() {
  const q = $('search').value.trim().toLowerCase(), only = $('citedOnly').checked;
  document.querySelectorAll('.finding').forEach(el => {
    el.hidden = (q && !el.textContent.toLowerCase().includes(q)) || (only && el.classList.contains('uncited'));
  });
}
function show(n) {
  i = (n + rows.length) % rows.length;
  const r = rows[i], cited = new Set(r.report.match(/F-\d+/g) || []);
  $('pick').value = i;
  $('report').innerHTML = `<div id="question">${esc(r.question)}</div>` + draft(r) + markdown(r.report);
  $('findings').innerHTML = r.findings.map(f => {
    const link = /^https?:\/\//.test(f.source_url)
      ? `<a href="${esc(f.source_url)}" target="_blank" rel="noopener">${esc(f.source_title || f.source_url)}</a>` : esc(f.source_url);
    return `<div class="finding${cited.has(f.finding_id) ? '' : ' uncited'}" id="${f.finding_id}">
      <div class="meta"><b>${f.finding_id}</b> &middot; ${f.origin === 'graphrag' ? 'Graph RAG (arXiv)' : 'web'}${cited.has(f.finding_id) ? '' : ' &middot; not cited'}</div>
      <div>${esc(f.claim)}</div><blockquote>${esc(f.snippet)}</blockquote>${link}</div>`;
  }).join('');
  $('search').value = '';
  $('note').value = load(key(r));
  $('report').scrollTop = 0;
  filter();
}
$('pick').innerHTML = rows.map((r, n) => `<option value="${n}">${n + 1}. ${esc(r.question)}</option>`).join('');
$('pick').onchange = e => show(+e.target.value);
$('prev').onclick = () => show(i - 1);
$('next').onclick = () => show(i + 1);
$('search').oninput = filter;
$('citedOnly').onchange = filter;
$('note').oninput = e => save(key(rows[i]), e.target.value);
$('report').onclick = e => {
  if (!e.target.classList.contains('cite')) return;
  $('search').value = ''; filter();
  document.querySelectorAll('.finding.hit').forEach(el => el.classList.remove('hit'));
  const el = document.getElementById(e.target.dataset.id);
  if (el) { el.hidden = false; el.classList.add('hit'); el.scrollIntoView({block: 'center'}); }
};
$('download').onclick = () => {
  const text = rows.map((r, n) => [n + 1, r, load(key(r)).trim()]).filter(x => x[2])
    .map(([n, r, note]) => `## ${n}. ${r.question}\nrun_id: ${r.run_id}\n\n${note}\n`).join('\n') || 'No notes yet.\n';
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], {type: 'text/markdown'}));
  a.download = 'rubric_notes.md';
  a.click();
};
show(0);
</script>
</html>
"""


def main() -> None:
    rows = [json.loads(line) for line in SOURCE.read_text(encoding="utf-8").splitlines() if line.strip()]
    # Bucket is left out on purpose: knowing a question is "adversarial" would bias the reader.
    keep = [{k: r[k] for k in ("run_id", "question", "report", "findings")} for r in rows]
    if SCORES.exists():
        drafts = {d["run_id"]: d for d in json.loads(SCORES.read_text(encoding="utf-8"))["reports"]}
        for row in keep:
            row["draft"] = drafts.get(row["run_id"])
    data = json.dumps(keep, ensure_ascii=False).replace("<", "\\u003c")
    OUT.write_text(PAGE.replace("__DATA__", data), encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(rows)} reports)")


if __name__ == "__main__":
    main()
