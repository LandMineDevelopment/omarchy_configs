"""Write a private, self-contained local report. No HTTP listener or telemetry."""

import json
import tempfile
from datetime import date, timedelta
from html import escape
from pathlib import Path

from activity import duration

STYLE = """
:root{color-scheme:dark;--ink:#f4f0eb;--dim:#acaabb;--edge:#353546;--gold:#ffcc66;--blue:#95c6eb}
body{margin:0;background:#12121b;color:var(--ink);font:15px/1.5 system-ui,sans-serif}
main{max-width:1120px;width:92%;margin:44px auto}
header,nav,.caption{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px}
h1,h2,p{margin:0} h1{font-size:clamp(24px,5vw,38px);letter-spacing:-1px}h2{font-size:20px}
small,p,.caption,th{color:var(--dim)} small{display:block;font-size:13px}
strong{color:var(--gold);font-size:18px}
section{padding:22px 0;margin:12px 0;border-block:1px solid var(--edge)}
.chart{display:flex;height:122px;gap:4px;margin:12px 0 8px;align-items:stretch}
.day{flex:1;min-width:0;display:flex;align-items:end;background:#21212d;border-radius:4px}
.day span{width:100%;background:var(--gold);border-radius:4px;min-height:0}
button{color:inherit;background:none;border:0;padding:0;font:inherit;text-align:left;cursor:pointer}
button:hover,button:focus-visible,button[aria-pressed=true]{color:var(--gold);text-decoration:underline}
#reset{color:var(--blue);font-size:14px;margin-inline-start:8px}
.day:focus span,.day:hover span{background:var(--blue)}
input,select{color:inherit;padding:9px 12px;border:1px solid #535267;background:#21212d;border-radius:8px;font:inherit;max-width:100%}
input{width:175px} nav{justify-content:start;margin:22px 0 10px}nav h2{margin-right:auto}
.scroll{overflow:auto}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;white-space:nowrap}
th,td{text-align:right;padding:12px 8px;border-bottom:1px solid var(--edge)}th{font-size:13px;font-weight:500}
th:first-child,td:first-child,td:last-child,th:last-child{text-align:left}
td:first-child{font-weight:550}td:nth-child(2){color:var(--gold)}
td small{font-weight:400;white-space:normal;max-width:34ch}
em{color:var(--blue);font-style:normal}footer{margin-top:22px}#point{color:var(--gold)}
@media(max-width:640px){main{margin:18px auto}.chart{gap:2px}td:first-child,th:first-child{position:sticky;left:0;background:#12121b;max-width:35vw;white-space:normal;overflow-wrap:anywhere}}
"""
SCRIPT = """
const find = document.querySelector('input'), bucket = document.querySelector('select');
const rows = [...document.querySelectorAll('tbody tr')];
function filter(){
  for (const row of rows) row.hidden =
    !row.textContent.toLowerCase().includes(find.value.toLowerCase()) ||
    (bucket.value && row.dataset.install !== bucket.value);
  document.querySelector('#empty').hidden = rows.some(r => !r.hidden);
}
find.oninput = bucket.onchange = filter;
filter();
const buttons = [...document.querySelectorAll('[data-times]')];
for (const button of buttons) button.onclick = () => {
  const values = JSON.parse(button.dataset.times);
  const peak = Math.max(1,...values);
  buttons.forEach(b => b.setAttribute('aria-pressed', b === button));
  document.querySelector('#series').textContent = button.id === 'reset' ?
    'Active desktop time' : button.textContent;
  document.querySelector('strong').textContent = button.dataset.total;
  document.querySelector('#point').textContent = 'Daily active time';
  document.querySelectorAll('.day').forEach((bar,i) => {
    const n = values[i];
    bar.firstChild.style.height = (n / peak * 100) + '%';
    const text = n ? Math.floor(n / 3600)+'h '+Math.floor(n / 60 % 60)+'m '+n%60+'s' : 'No active time recorded';
    bar.title = bar.title.slice(0,10) + ' · ' + text;
    bar.setAttribute('aria-label',bar.title);
  });
};
for (const bar of document.querySelectorAll('.day')) {
  bar.onfocus = bar.onmouseenter = () => document.querySelector('#point').textContent = bar.title;
}
"""


def page(report):
    end = date.fromisoformat(report["end"][:10])
    first = date.fromisoformat(report["start"][:10])
    peak = max(report["daily"].values(), default=1)
    bars, dates = [], []
    day = first
    while day <= end:
        dates.append(day.isoformat())
        seconds = report["daily"].get(day.isoformat(), 0)
        label = f"{day} · " + (duration(seconds) if seconds else "No active time recorded")
        bars.append(
            f'<div class="day" tabindex="0" title="{label}" aria-label="{label}">'
            f'<span style="height:{seconds / peak:.2%}"></span></div>'
        )
        day += timedelta(days=1)

    def series(values):
        return json.dumps([values.get(d, 0) for d in dates])

    rows = []
    for r in report["apps"]:
        rows.append(f"""<tr data-install="{escape(r["install"])}">
        <td><button data-times="{series(r["daily"])}" data-total="{duration(r["active"])}"
        aria-pressed="false">{escape(r["app"])}</button><small>{escape(r["purpose"])}</small></td>
        <td>{duration(r["active"])}</td><td>{duration(r["idle"])}</td>
        <td>{duration(r["background"])}</td><td>{r["visits"]}</td><td>{r["days"]}</td>
        <td>{escape(r["last_active"][:16])}</td><td>{escape(r["install"])}</td>
        <td>{escape(r["usage"])}<small><em>{escape(r["suggestion"])}</em></small></td></tr>""")
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
    <title>Omarchy · App activity</title><style>{STYLE}</style><main>
    <header><div><small>OMARCHY &nbsp; / &nbsp; LOCAL HISTORY</small><h1>App activity</h1></div>
    <div><p>Updated {report["end"]}</p><small>Last sample {report["last_sample"]}</small></div></header>
    <section><div class="caption"><h2><span id="series">Active desktop time</span>
    <button id="reset" aria-pressed="true" data-times="{series(report["daily"])}"
    data-total="{duration(report["desktop"]["active"])}">All apps</button></h2>
    <strong>{duration(report["desktop"]["active"])}</strong></div>
    <div class="chart">{"".join(bars)}</div>
    <div class="caption"><span>{first}</span><span id="point">{report["coverage_days"]} days with 30+ min</span><span>{end}</span></div></section>
    <nav><h2>Apps and install priorities</h2><input aria-label="Find an app" placeholder="Find an app or use…">
    <select aria-label="Install priority"><option value="">All priorities</option><option>core</option>
    <option>later</option><option>unlisted</option><option>base</option><option>manual</option></select></nav>
    <small>Select an app to chart its daily active time.</small>
    <div class="scroll"><table><thead><tr><th>Application</th><th>Active</th><th>Idle</th><th>Background</th>
    <th>Visits</th><th>Days</th><th>Last active</th><th>Install</th><th>Usage</th></tr></thead>
    <tbody>{"".join(rows)}</tbody></table></div><p id="empty">No matching apps in this period.</p>
    <footer><p>Active means focused with input in the past minute. A visit starts when active focus resumes.
    Background apps overlap. Idle time and a locked desktop do not count as active.</p>
    <p>Low-use suggestions need 14 observed days after installation. Background tools may still be essential.
    Priorities change only after review.</p></footer></main><script>{SCRIPT}</script></html>"""


def publish(report, root):
    destination = root / "activity.html"
    with tempfile.NamedTemporaryFile(mode="w", dir=root, delete=False) as out:
        out.write(page(report))
    Path(out.name).replace(destination)
    return destination
