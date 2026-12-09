#!/usr/bin/env python3
"""Build the job board page (site/index.html) from jobs.json.

Usage: python3 build_site.py [--jobs jobs.json] [--out site]
The page is a single self-contained HTML file; job data is embedded as JSON
and rendered in the browser (with textContent, so job text can't inject HTML).
"""
import argparse
import json
import os
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Job Radar</title>
<style>
:root {
  --bg: #f6f7f9; --surface: #ffffff; --text: #16181d; --muted: #5d6470; --line: #e3e6eb;
  --accent: #0a66c2; --accent-soft: #e8f1fb; --good: #137a3f; --good-soft: #e5f5ec;
  --mid: #8a5a00; --mid-soft: #fdf2dc; --chip: #eef0f3; --shadow: 0 1px 2px rgba(16,24,40,.06);
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #0f1115; --surface: #171a20; --text: #e8eaee; --muted: #9aa3af; --line: #2a2f38;
    --accent: #5aa9f5; --accent-soft: #15283d; --good: #4cc584; --good-soft: #12301f;
    --mid: #e0b25a; --mid-soft: #33270f; --chip: #222731; --shadow: none;
  }
}
:root[data-theme="dark"] {
  --bg: #0f1115; --surface: #171a20; --text: #e8eaee; --muted: #9aa3af; --line: #2a2f38;
  --accent: #5aa9f5; --accent-soft: #15283d; --good: #4cc584; --good-soft: #12301f;
  --mid: #e0b25a; --mid-soft: #33270f; --chip: #222731; --shadow: none;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--text);
  font: 15px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }
.wrap { max-width: 920px; margin: 0 auto; padding: 24px 16px 64px; }
header h1 { margin: 0; font-size: 24px; letter-spacing: -.01em; }
header p { margin: 4px 0 0; color: var(--muted); font-size: 14px; }
.toolbar { position: sticky; top: 0; z-index: 2; background: var(--bg); padding: 14px 0 10px;
  display: flex; flex-wrap: wrap; gap: 8px; align-items: center; border-bottom: 1px solid var(--line); margin-bottom: 8px; }
.toolbar input[type=search], .toolbar select { font: inherit; color: var(--text); background: var(--surface);
  border: 1px solid var(--line); border-radius: 8px; padding: 7px 10px; min-width: 0; }
.toolbar input[type=search] { flex: 1 1 220px; }
.toolbar label { display: inline-flex; gap: 6px; align-items: center; color: var(--muted); font-size: 14px; white-space: nowrap; }
.counts { color: var(--muted); font-size: 13px; width: 100%; }
h2 { font-size: 15px; text-transform: uppercase; letter-spacing: .06em; color: var(--muted); margin: 22px 0 8px; }
.card { background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 14px 16px;
  margin: 10px 0; box-shadow: var(--shadow); }
.card.done { opacity: .55; }
.top { display: flex; gap: 12px; align-items: flex-start; }
.top .main { flex: 1; min-width: 0; }
.title { font-size: 17px; font-weight: 600; color: var(--accent); text-decoration: none; overflow-wrap: anywhere; }
.title:hover { text-decoration: underline; }
.meta { color: var(--muted); font-size: 14px; margin-top: 2px; overflow-wrap: anywhere; }
.score { flex: none; font-weight: 700; font-size: 14px; border-radius: 999px; padding: 3px 10px; white-space: nowrap; }
.score.hi { background: var(--good-soft); color: var(--good); }
.score.md { background: var(--mid-soft); color: var(--mid); }
.score.lo { background: var(--chip); color: var(--muted); }
.chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.chip { background: var(--chip); border-radius: 999px; padding: 2px 9px; font-size: 13px; }
.chip.src { background: var(--accent-soft); color: var(--accent); }
.chip.new { background: var(--good-soft); color: var(--good); font-weight: 600; }
details { margin-top: 10px; }
summary { cursor: pointer; color: var(--muted); font-size: 14px; }
.excerpt { white-space: pre-line; font-size: 14px; margin: 8px 0 0; }
.crit { font-size: 13px; color: var(--muted); margin-top: 8px; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.actions a, .actions button { font: inherit; font-size: 14px; border-radius: 8px; padding: 6px 12px; cursor: pointer;
  border: 1px solid var(--line); background: var(--surface); color: var(--text); text-decoration: none; }
.actions a.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
.actions button.on { background: var(--good-soft); border-color: var(--good); color: var(--good); }
.empty { color: var(--muted); padding: 24px 0; text-align: center; }
footer { color: var(--muted); font-size: 13px; margin-top: 36px; }
@media (max-width: 560px) { .title { font-size: 16px; } .top { flex-direction: column-reverse; gap: 6px; }
  .toolbar { position: static; } }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>Job Radar</h1>
    <p id="sub"></p>
  </header>
  <div class="toolbar">
    <input type="search" id="q" placeholder="Search title, company, skill…" aria-label="Search">
    <select id="company" aria-label="Company"><option value="">All companies</option></select>
    <select id="region" aria-label="Region">
      <option value="">All locations</option><option value="India">India</option>
      <option value="United States">United States</option><option value="Remote">Remote</option>
    </select>
    <select id="age" aria-label="Found">
      <option value="0">Any time</option><option value="1">Last 24 h</option><option value="3">Last 3 days</option>
      <option value="7">Last 7 days</option>
    </select>
    <label><input type="checkbox" id="showDone"> Show applied / hidden</label>
    <div class="counts" id="counts"></div>
  </div>
  <section id="matches"><h2>Strong matches</h2><div id="list-match"></div></section>
  <section id="below"><h2>Below threshold</h2><div id="list-below"></div></section>
  <footer id="foot"></footer>
</div>
<script type="application/json" id="data">__DATA__</script>
<script>
(function () {
  var DATA = JSON.parse(document.getElementById("data").textContent);
  var jobs = DATA.jobs, built = new Date(DATA.built_at);
  var store = {};
  try { store = JSON.parse(localStorage.getItem("jobradar") || "{}"); } catch (e) { store = {}; }
  function save() { try { localStorage.setItem("jobradar", JSON.stringify(store)); } catch (e) {} }

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function ago(iso) {
    var s = (Date.now() - new Date(iso).getTime()) / 1000;
    if (s < 3600) return Math.max(1, Math.round(s / 60)) + " min ago";
    if (s < 86400) return Math.round(s / 3600) + " h ago";
    return Math.round(s / 86400) + " d ago";
  }

  document.getElementById("sub").textContent =
    "Updated " + built.toLocaleString() + " · " + jobs.length + " jobs from the last " + DATA.keep_days + " days";
  document.getElementById("foot").textContent =
    "Applied / hidden marks are saved in this browser only. Built from jobs.json by build_site.py.";

  var companies = {};
  jobs.forEach(function (j) { companies[j.company] = 1; });
  var sel = document.getElementById("company");
  Object.keys(companies).sort().forEach(function (c) { var o = el("option", null, c); o.value = c; sel.appendChild(o); });

  var q = document.getElementById("q"), region = document.getElementById("region"),
      age = document.getElementById("age"), showDone = document.getElementById("showDone");

  function card(j) {
    var st = store[j.id] || "";
    var c = el("article", "card" + (st ? " done" : ""));
    var top = el("div", "top"), main = el("div", "main");
    var a = el("a", "title", j.title); a.href = j.url; a.target = "_blank"; a.rel = "noopener noreferrer";
    main.appendChild(a);
    var meta = [j.company, j.location];
    if (j.posted) meta.push("posted " + j.posted);
    meta.push("found " + ago(j.found_at));
    main.appendChild(el("div", "meta", meta.join(" · ")));
    top.appendChild(main);
    top.appendChild(el("span", "score " + (j.score >= 7 ? "hi" : j.score >= 5 ? "md" : "lo"), j.score + "/10"));
    c.appendChild(top);

    var chips = el("div", "chips");
    if ((Date.now() - new Date(j.found_at).getTime()) < 6 * 3600 * 1000) chips.appendChild(el("span", "chip new", "New"));
    chips.appendChild(el("span", "chip src", j.source === "skill search" ? "Skill search" : "Watched company"));
    chips.appendChild(el("span", "chip", Math.round(j.skill_ratio * 100) + "% skills"));
    j.skills.forEach(function (s) { chips.appendChild(el("span", "chip", s)); });
    if (j.domain) chips.appendChild(el("span", "chip", j.domain));
    c.appendChild(chips);

    if (j.excerpt || (j.criteria && Object.keys(j.criteria).length)) {
      var d = el("details"); d.appendChild(el("summary", null, "Description"));
      if (j.excerpt) d.appendChild(el("p", "excerpt", j.excerpt));
      var crit = Object.keys(j.criteria || {}).map(function (k) { return k + ": " + j.criteria[k]; });
      if (crit.length) d.appendChild(el("div", "crit", crit.join(" · ")));
      c.appendChild(d);
    }

    var act = el("div", "actions");
    var open = el("a", "primary", "Open on LinkedIn"); open.href = j.url; open.target = "_blank"; open.rel = "noopener noreferrer";
    act.appendChild(open);
    [["applied", "Applied"], ["hidden", "Not interested"]].forEach(function (pair) {
      var b = el("button", st === pair[0] ? "on" : "", (st === pair[0] ? "✓ " : "") + pair[1]);
      b.type = "button";
      b.onclick = function () { if (store[j.id] === pair[0]) delete store[j.id]; else store[j.id] = pair[0]; save(); render(); };
      act.appendChild(b);
    });
    c.appendChild(act);
    return c;
  }

  function render() {
    var text = q.value.trim().toLowerCase(), co = sel.value, rg = region.value,
        days = +age.value, show = showDone.checked, shown = { match: 0, below: 0 }, doneCount = 0;
    var lists = { match: document.getElementById("list-match"), below: document.getElementById("list-below") };
    lists.match.textContent = ""; lists.below.textContent = "";
    jobs.forEach(function (j) {
      if (store[j.id]) doneCount++;
      if (store[j.id] && !show) return;
      if (co && j.company !== co) return;
      if (rg && j.region !== rg && !(rg === "Remote" && /remote/i.test(j.location))) return;
      if (days && (Date.now() - new Date(j.found_at).getTime()) > days * 86400000) return;
      if (text) {
        var hay = (j.title + " " + j.company + " " + j.location + " " + j.skills.join(" ") + " " + j.excerpt).toLowerCase();
        if (hay.indexOf(text) === -1) return;
      }
      lists[j.status].appendChild(card(j)); shown[j.status]++;
    });
    ["match", "below"].forEach(function (k) {
      if (!shown[k]) lists[k].appendChild(el("div", "empty", "Nothing here with these filters."));
    });
    document.getElementById("counts").textContent =
      shown.match + " strong · " + shown.below + " below threshold · " + doneCount + " applied/hidden";
  }

  [q, sel, region, age, showDone].forEach(function (n) { n.addEventListener("input", render); });
  render();
})();
</script>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser()
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--jobs", default=os.path.join(here, "jobs.json"))
    ap.add_argument("--out", default=os.path.join(here, "site"))
    ap.add_argument("--keep-days", type=int, default=30)
    args = ap.parse_args()

    try:
        with open(args.jobs, encoding="utf-8") as f:
            db = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        db = {}
    # Newest found first, then highest score.
    jobs = sorted(db.values(), key=lambda j: (j["found_at"][:13], j["score"]), reverse=True)
    data = {"built_at": datetime.now(IST).isoformat(), "keep_days": args.keep_days, "jobs": jobs}
    blob = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")  # safe inside <script>

    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "index.html"), "w", encoding="utf-8") as f:
        f.write(PAGE.replace("__DATA__", blob))
    print("Wrote %s with %d jobs" % (os.path.join(args.out, "index.html"), len(jobs)))


if __name__ == "__main__":
    main()
