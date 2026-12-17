#!/usr/bin/env python3
"""Build the Job Radar page (site/index.html) from jobs.json.

Usage: python3 build_site.py [--jobs jobs.json] [--out site]
The page is a single self-contained HTML file; job data is embedded as JSON
and rendered in the browser (with textContent, so job text can't inject HTML).
"""
import argparse
import json
import os
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
RUN_HOURS_UTC = [0, 5, 10, 15, 20]  # must match the cron in .github/workflows/job-watch.yml
RUN_MINUTE_UTC = 15

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<meta name="theme-color" content="#4338ca">
<title>Job Radar</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Cdefs%3E%3ClinearGradient id='g' x1='0' y1='0' x2='1' y2='1'%3E%3Cstop offset='0' stop-color='%234f46e5'/%3E%3Cstop offset='1' stop-color='%2306b6d4'/%3E%3C/linearGradient%3E%3C/defs%3E%3Crect width='64' height='64' rx='16' fill='url(%23g)'/%3E%3Ccircle cx='32' cy='32' r='16' fill='none' stroke='white' stroke-width='4'/%3E%3Ccircle cx='32' cy='32' r='5' fill='white'/%3E%3C/svg%3E">
<style>
:root {
  --bg: #f4f5fb; --surface: #ffffff; --surface-2: #f8f9fd; --text: #0f172a; --muted: #5b6478; --faint: #8a93a6;
  --line: #e4e7f0; --brand: #4f46e5; --brand-2: #7c3aed; --brand-3: #06b6d4; --brand-soft: #eef0ff;
  --good: #059669; --good-soft: #e3f8ef; --warn: #d97706; --warn-soft: #fff4e0; --low: #64748b; --low-soft: #eef1f6;
  --chip: #f1f3f9; --ring-track: #e8ebf3;
  --shadow-sm: 0 1px 2px rgba(15, 23, 42, .05);
  --shadow: 0 1px 2px rgba(15, 23, 42, .04), 0 8px 24px -12px rgba(15, 23, 42, .18);
  --shadow-lg: 0 18px 40px -18px rgba(67, 56, 202, .45);
  --hero: linear-gradient(120deg, #312e81 0%, #4f46e5 38%, #7c3aed 70%, #0891b2 100%);
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #0b0d14; --surface: #131722; --surface-2: #171c29; --text: #e6e9f2; --muted: #a0a8bb; --faint: #6f788c;
    --line: #232a3a; --brand: #818cf8; --brand-2: #a78bfa; --brand-3: #22d3ee; --brand-soft: #1d2140;
    --good: #34d399; --good-soft: #0f2a22; --warn: #fbbf24; --warn-soft: #2e2410; --low: #94a3b8; --low-soft: #1c2230;
    --chip: #1b2131; --ring-track: #252c3d;
    --shadow-sm: none; --shadow: 0 0 0 1px rgba(255,255,255,.02); --shadow-lg: 0 18px 40px -20px rgba(0,0,0,.8);
    --hero: linear-gradient(120deg, #1e1b4b 0%, #312e81 40%, #4c1d95 72%, #164e63 100%);
  }
}
:root[data-theme="dark"] {
  --bg: #0b0d14; --surface: #131722; --surface-2: #171c29; --text: #e6e9f2; --muted: #a0a8bb; --faint: #6f788c;
  --line: #232a3a; --brand: #818cf8; --brand-2: #a78bfa; --brand-3: #22d3ee; --brand-soft: #1d2140;
  --good: #34d399; --good-soft: #0f2a22; --warn: #fbbf24; --warn-soft: #2e2410; --low: #94a3b8; --low-soft: #1c2230;
  --chip: #1b2131; --ring-track: #252c3d;
  --shadow-sm: none; --shadow: 0 0 0 1px rgba(255,255,255,.02); --shadow-lg: 0 18px 40px -20px rgba(0,0,0,.8);
  --hero: linear-gradient(120deg, #1e1b4b 0%, #312e81 40%, #4c1d95 72%, #164e63 100%);
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; background: var(--bg); color: var(--text);
  font: 15px/1.55 Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  -webkit-font-smoothing: antialiased; }
a { color: inherit; }
button, input, select { font: inherit; color: inherit; }
.wrap { width: 100%; max-width: 2200px; margin: 0 auto; padding: 0 clamp(14px, 2.2vw, 36px); }

/* top bar */
.hero { background: var(--hero); color: #fff; position: relative; overflow: hidden; }
.hero::before, .hero::after { content: ""; position: absolute; border-radius: 50%; filter: blur(60px); pointer-events: none; }
.hero::before { width: 420px; height: 420px; background: #22d3ee; top: -260px; right: 10%; opacity: .3; }
.hero::after { width: 360px; height: 360px; background: #a78bfa; bottom: -280px; left: -80px; opacity: .35; }
.hero .wrap { position: relative; z-index: 1; display: flex; flex-wrap: wrap; align-items: center; gap: 14px 28px; padding-top: 16px; padding-bottom: 16px; }
.brand { display: flex; align-items: center; gap: 12px; flex: 1 1 320px; min-width: 0; }
.logo { flex: none; width: 40px; height: 40px; border-radius: 12px; background: rgba(255,255,255,.16);
  display: grid; place-items: center; box-shadow: inset 0 0 0 1px rgba(255,255,255,.25); backdrop-filter: blur(6px); }
.brand h1 { margin: 0; font-size: 22px; font-weight: 800; letter-spacing: -.02em; }
.tagline { margin: 2px 0 0; font-size: 13.5px; color: rgba(255,255,255,.82); }
.status { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
.pill { display: inline-flex; align-items: center; gap: 7px; padding: 3px 10px; border-radius: 999px;
  background: rgba(255,255,255,.14); box-shadow: inset 0 0 0 1px rgba(255,255,255,.2); font-size: 12px; font-weight: 500; }
.dot { width: 7px; height: 7px; border-radius: 50%; background: #4ade80; box-shadow: 0 0 0 3px rgba(74,222,128,.25); }
.stats { display: grid; grid-template-columns: repeat(4, minmax(118px, 1fr)); gap: 10px; flex: 0 1 620px; }
.stat { background: rgba(255,255,255,.12); box-shadow: inset 0 0 0 1px rgba(255,255,255,.2); border-radius: 14px; padding: 9px 14px; }
.stat .label { color: rgba(255,255,255,.8); font-size: 12px; font-weight: 500; }
.stat .value { font-size: 22px; font-weight: 800; letter-spacing: -.02em; line-height: 1.2; }
.stat .sub { color: rgba(255,255,255,.65); font-size: 11px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

/* layout: filters sidebar + job grid */
.layout { display: grid; grid-template-columns: 270px minmax(0, 1fr); gap: 22px; align-items: start; padding-top: 18px; padding-bottom: 40px; }
.sidebar { position: sticky; top: 14px; display: flex; flex-direction: column; gap: 12px; max-height: calc(100vh - 28px); overflow: auto; padding-bottom: 6px; }
.panel { background: var(--surface); border: 1px solid var(--line); border-radius: 16px; padding: 12px; box-shadow: var(--shadow-sm); }
.panel h3 { margin: 0 0 8px; font-size: 11.5px; letter-spacing: .07em; text-transform: uppercase; color: var(--faint); font-weight: 700; }
.tabs { display: flex; flex-direction: column; gap: 2px; }
.tab { border: 0; background: transparent; padding: 8px 10px; border-radius: 10px; cursor: pointer; font-weight: 600; font-size: 14px;
  color: var(--muted); text-align: left; display: flex; justify-content: space-between; gap: 8px; }
.tab:hover { background: var(--surface-2); }
.tab[aria-selected="true"] { background: linear-gradient(135deg, var(--brand), var(--brand-2)); color: #fff; box-shadow: 0 6px 16px -8px rgba(79,70,229,.8); }
.tab .n { opacity: .8; font-weight: 600; font-variant-numeric: tabular-nums; }
.search { position: relative; display: block; }
.search svg { position: absolute; left: 11px; top: 50%; transform: translateY(-50%); color: var(--faint); }
.search input { width: 100%; padding: 9px 12px 9px 34px; border-radius: 11px; border: 1px solid var(--line); background: var(--surface-2); outline: none; }
.search input:focus, select:focus { border-color: var(--brand); box-shadow: 0 0 0 3px color-mix(in srgb, var(--brand) 20%, transparent); }
.filters { display: flex; flex-direction: column; gap: 8px; }
select { width: 100%; padding: 8px 10px; border-radius: 11px; border: 1px solid var(--line); background: var(--surface-2); outline: none; }
.toggle { display: inline-flex; align-items: center; gap: 8px; color: var(--muted); font-size: 13.5px; cursor: pointer; user-select: none; }
.toggle input { accent-color: var(--brand); width: 16px; height: 16px; }
.side-foot { font-size: 12px; color: var(--faint); line-height: 1.45; }
.side-foot .row { margin-top: 8px; }
.content { min-width: 0; }
.summary { color: var(--muted); font-size: 13px; margin: 2px 0 4px; }

/* groups + compact cards */
.group { margin-top: 16px; }
.group:first-of-type { margin-top: 6px; }
.group-head { display: flex; align-items: baseline; gap: 10px; margin: 0 0 10px; }
.group-head h2 { margin: 0; font-size: 16px; font-weight: 700; letter-spacing: -.01em; }
.group-head .count { color: var(--faint); font-size: 12.5px; }
.group-head .line { flex: 1; height: 1px; background: var(--line); }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); gap: 12px; }
.jcard { position: relative; display: flex; flex-direction: column; gap: 8px; background: var(--surface); border: 1px solid var(--line);
  border-radius: 14px; padding: 12px 12px 11px 15px; box-shadow: var(--shadow-sm); cursor: pointer; overflow: hidden;
  transition: transform .12s ease, box-shadow .12s ease, border-color .12s ease; min-width: 0; }
.jcard::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 4px; background: var(--accent, var(--low)); }
.jcard:hover, .jcard:focus-visible { transform: translateY(-2px); box-shadow: var(--shadow-lg); border-color: color-mix(in srgb, var(--brand) 35%, var(--line)); outline: none; }
.jcard.sel { border-color: var(--brand); box-shadow: 0 0 0 2px color-mix(in srgb, var(--brand) 35%, transparent); }
.jcard.done { opacity: .55; }
.hi { --accent: linear-gradient(180deg, #10b981, #06b6d4); }
.md { --accent: linear-gradient(180deg, #f59e0b, #f97316); }
.lo { --accent: linear-gradient(180deg, #94a3b8, #64748b); }
.jc-top { display: flex; gap: 10px; align-items: flex-start; }
.avatar { flex: none; width: 34px; height: 34px; border-radius: 10px; display: grid; place-items: center; color: #fff;
  font-weight: 800; font-size: 12.5px; letter-spacing: .02em; box-shadow: inset 0 0 0 1px rgba(255,255,255,.15); }
.jc-main { flex: 1; min-width: 0; }
.jc-title { margin: 0; font-size: 14.5px; font-weight: 700; line-height: 1.3; letter-spacing: -.01em;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; overflow-wrap: anywhere; }
.jc-co { margin-top: 2px; font-size: 12.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.jc-co b { color: var(--text); font-weight: 600; }
.score { flex: none; min-width: 34px; text-align: center; font-weight: 800; font-size: 13px; padding: 4px 7px; border-radius: 9px;
  font-variant-numeric: tabular-nums; }
.score.hi { background: var(--good-soft); color: var(--good); }
.score.md { background: var(--warn-soft); color: var(--warn); }
.score.lo { background: var(--low-soft); color: var(--low); }
.jc-meta { display: flex; flex-wrap: wrap; gap: 5px 10px; align-items: center; font-size: 12px; color: var(--muted); }
.jc-meta .fact svg { width: 12px; height: 12px; }
.jc-skills { display: flex; flex-wrap: nowrap; gap: 5px; overflow: hidden; }
.jc-skills span { flex: none; background: var(--chip); border: 1px solid var(--line); border-radius: 7px; padding: 1px 7px; font-size: 11.5px; font-weight: 500; white-space: nowrap; }
.jc-skills span.more { color: var(--faint); }

/* details drawer */
.scrim { position: fixed; inset: 0; background: rgba(15, 23, 42, .38); backdrop-filter: blur(2px); z-index: 30; opacity: 0; transition: opacity .18s; }
.scrim.on { opacity: 1; }
.drawer { position: fixed; top: 0; right: 0; bottom: 0; width: min(620px, 100vw); background: var(--surface); z-index: 31;
  box-shadow: -20px 0 50px -20px rgba(15,23,42,.45); display: flex; flex-direction: column; transform: translateX(104%); transition: transform .22s ease; }
.drawer.on { transform: none; }
.drawer-head { display: flex; align-items: center; gap: 8px; padding: 10px 14px; border-bottom: 1px solid var(--line); }
.drawer-head .crumb { flex: 1; font-size: 12.5px; color: var(--faint); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.icon-btn { border: 1px solid var(--line); background: var(--surface); border-radius: 10px; width: 34px; height: 34px; display: grid; place-items: center; cursor: pointer; color: var(--muted); }
.icon-btn:hover { background: var(--surface-2); color: var(--text); }
.drawer-body { flex: 1; overflow: auto; padding: 18px 20px 28px; overscroll-behavior: contain; }
.detail .head { display: flex; gap: 14px; align-items: flex-start; }
.detail .avatar { width: 46px; height: 46px; font-size: 16px; border-radius: 13px; }
.info { flex: 1; min-width: 0; }
.title { font-size: 19px; font-weight: 800; line-height: 1.3; text-decoration: none; letter-spacing: -.01em; overflow-wrap: anywhere; }
.title:hover { color: var(--brand); }
.company { margin-top: 3px; color: var(--muted); font-size: 14px; overflow-wrap: anywhere; }
.company b { color: var(--text); font-weight: 600; }
.ring { flex: none; width: 58px; height: 58px; border-radius: 50%; display: grid; place-items: center;
  background: conic-gradient(var(--ring) calc(var(--p) * 1%), var(--ring-track) 0); }
.ring span { width: 46px; height: 46px; border-radius: 50%; background: var(--surface); display: grid; place-items: center;
  font-weight: 800; font-size: 15px; line-height: 1; }
.ring small { display: block; font-size: 9px; font-weight: 600; color: var(--faint); margin-top: 2px; letter-spacing: .04em; }
.detail.hi .ring { --ring: var(--good); } .detail.md .ring { --ring: var(--warn); } .detail.lo .ring { --ring: var(--low); }
.facts { display: flex; flex-wrap: wrap; gap: 8px 14px; margin-top: 14px; color: var(--muted); font-size: 13px; }
.fact { display: inline-flex; align-items: center; gap: 5px; white-space: nowrap; min-width: 0; }
.fact span { overflow: hidden; text-overflow: ellipsis; }
.fact svg { flex: none; color: var(--faint); }
.badge { display: inline-flex; align-items: center; gap: 5px; padding: 2px 9px; border-radius: 999px; font-size: 11.5px; font-weight: 600; white-space: nowrap; }
.badge.new { background: linear-gradient(135deg, #10b981, #06b6d4); color: #fff; }
.badge.watch { background: var(--brand-soft); color: var(--brand); }
.badge.pend { background: var(--low-soft); color: var(--low); }
.badge.career { background: color-mix(in srgb, var(--good) 14%, var(--surface)); color: var(--good); }
.badge.skill { background: color-mix(in srgb, var(--brand-3) 14%, var(--surface)); color: color-mix(in srgb, var(--brand-3) 80%, var(--text)); }
.badge.applied { background: var(--good-soft); color: var(--good); }
.section-title { margin: 20px 0 8px; font-size: 12px; letter-spacing: .07em; text-transform: uppercase; color: var(--faint); font-weight: 700; }
.match { margin-top: 14px; display: flex; align-items: center; gap: 10px; font-size: 12.5px; color: var(--muted); }
.meter { flex: 0 1 200px; height: 6px; border-radius: 99px; background: var(--ring-track); overflow: hidden; }
.meter i { display: block; height: 100%; border-radius: 99px; background: linear-gradient(90deg, var(--brand), var(--brand-2), var(--brand-3)); }
.skills { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.skills span { background: var(--chip); border: 1px solid var(--line); border-radius: 8px; padding: 2px 8px; font-size: 12.5px; font-weight: 500; }
.skills span.dom { background: var(--warn-soft); border-color: transparent; color: var(--warn); }
details { margin-top: 12px; border-top: 1px dashed var(--line); padding-top: 10px; }
summary { cursor: pointer; color: var(--brand); font-weight: 600; font-size: 14px; list-style: none; display: inline-flex; align-items: center; gap: 6px; }
summary::-webkit-details-marker { display: none; }
summary::before { content: "›"; display: inline-block; transition: transform .15s; font-size: 18px; line-height: 1; }
details[open] summary::before { transform: rotate(90deg); }
.excerpt { white-space: pre-line; font-size: 14px; color: var(--text); margin: 10px 0 0; background: var(--surface-2);
  border: 1px solid var(--line); border-radius: 12px; padding: 12px 14px; }
.crit { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.crit span { font-size: 12px; color: var(--muted); background: var(--chip); border-radius: 6px; padding: 2px 8px; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px; }
.btn { display: inline-flex; align-items: center; gap: 7px; border-radius: 11px; padding: 8px 14px; font-size: 14px; font-weight: 600;
  cursor: pointer; border: 1px solid var(--line); background: var(--surface); text-decoration: none; transition: background .15s, transform .1s; }
.btn:hover { background: var(--surface-2); }
.btn:active { transform: scale(.98); }
.btn.primary { border: 0; color: #fff; background: linear-gradient(135deg, var(--brand), var(--brand-2)); box-shadow: 0 8px 18px -10px rgba(79,70,229,.9); }
.btn.primary:hover { filter: brightness(1.07); }
.btn.on { background: var(--good-soft); border-color: transparent; color: var(--good); }
.btn.off { background: var(--low-soft); border-color: transparent; color: var(--low); }
.skills span.extra { background: color-mix(in srgb, var(--brand-2) 12%, var(--surface)); border-color: transparent; color: color-mix(in srgb, var(--brand-2) 85%, var(--text)); }
.btn.ref { border-color: color-mix(in srgb, var(--brand) 40%, var(--line)); color: var(--brand); }
.btn.ref.open { background: var(--brand-soft); }
.badge.refs { background: var(--good-soft); color: var(--good); }
.badge.due { background: var(--warn-soft); color: var(--warn); }
.refpanel { margin-top: 14px; border: 1px solid color-mix(in srgb, var(--brand) 30%, var(--line)); border-radius: 14px;
  background: linear-gradient(180deg, var(--brand-soft), var(--surface) 140px); padding: 14px; }
.refpanel h4 { margin: 0 0 8px; font-size: 13px; text-transform: uppercase; letter-spacing: .06em; color: var(--muted); }
.refpanel .step { margin-top: 14px; }
.refpanel .step:first-child { margin-top: 0; }
.people { display: flex; flex-wrap: wrap; gap: 8px; }
.people a { display: inline-flex; flex-direction: column; gap: 1px; text-decoration: none; padding: 8px 12px; border-radius: 11px;
  background: var(--surface); border: 1px solid var(--line); font-weight: 600; font-size: 14px; }
.people a:hover { border-color: var(--brand); }
.people a small { font-weight: 500; color: var(--faint); font-size: 12px; }
.row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.refpanel input[type=text], .refpanel input[type=url], .refpanel textarea {
  font: inherit; font-size: 14px; color: var(--text); background: var(--surface); border: 1px solid var(--line); border-radius: 10px; padding: 8px 10px; outline: none; }
.refpanel input:focus, .refpanel textarea:focus { border-color: var(--brand); }
.refpanel textarea { width: 100%; min-height: 92px; resize: vertical; line-height: 1.45; margin-top: 8px; }
.chars { font-size: 12px; color: var(--faint); }
.chars.over { color: #dc2626; font-weight: 600; }
.contacts { list-style: none; margin: 8px 0 0; padding: 0; display: grid; gap: 6px; }
.contacts li { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; background: var(--surface); border: 1px solid var(--line);
  border-radius: 10px; padding: 6px 10px; font-size: 14px; }
.contacts li .who { flex: 1 1 140px; font-weight: 600; overflow-wrap: anywhere; }
.contacts li .who a { color: var(--brand); text-decoration: none; }
.contacts li .when { color: var(--faint); font-size: 12px; }
.contacts select { padding: 4px 8px; border-radius: 8px; font-size: 13px; box-shadow: none; }
.contacts button { border: 0; background: transparent; color: var(--faint); cursor: pointer; font-size: 16px; }
.tip { font-size: 12.5px; color: var(--muted); margin-top: 6px; }
.tip.plan { margin: 0 0 10px; font-size: 13.5px; color: var(--text); font-weight: 500; }
.tabs.notekind { margin-bottom: 10px; box-shadow: none; }
.tabs.notekind .tab { font-size: 13px; padding: 6px 12px; }
.toast { position: fixed; left: 50%; bottom: 24px; transform: translateX(-50%); background: #111827; color: #fff; padding: 9px 16px;
  border-radius: 999px; font-size: 14px; box-shadow: 0 10px 30px -10px rgba(0,0,0,.5); opacity: 0; transition: opacity .2s; pointer-events: none; z-index: 20; }
.toast.on { opacity: 1; }
.syncbar { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; margin-top: 10px; }
.empty { text-align: center; padding: 56px 20px; color: var(--muted); background: var(--surface); border: 1px dashed var(--line); border-radius: 18px; margin-top: 24px; }
.empty h3 { margin: 10px 0 4px; color: var(--text); font-size: 17px; }
footer { color: var(--faint); font-size: 13px; padding: 40px 0 56px; text-align: center; }
footer b { color: var(--muted); font-weight: 600; }

@media (max-width: 1100px) {
  .layout { grid-template-columns: minmax(0, 1fr); gap: 14px; }
  .panel, .content { min-width: 0; }
  .sidebar { position: static; max-height: none; overflow: visible; flex-direction: row; flex-wrap: wrap; }
  .sidebar .panel { flex: 1 1 260px; }
  .tabs { flex-direction: row; flex-wrap: wrap; }
  .tab { flex: 1 0 auto; justify-content: center; }
  .side-foot { flex-basis: 100%; }
}
@media (max-width: 760px) {
  .stats { grid-template-columns: repeat(2, minmax(0, 1fr)); flex-basis: 100%; }
}
@media (max-width: 640px) {
  .hero .wrap { padding-top: 12px; padding-bottom: 12px; }
  .brand h1 { font-size: 19px; }
  .tagline { display: none; }
  .stat { padding: 7px 10px; } .stat .value { font-size: 18px; } .stat .sub { display: none; }
  .sidebar { display: contents; }               /* let its panels flow in the page grid... */
  .layout { gap: 10px; padding-top: 12px; }
  .sidebar .panel { padding: 10px; border-radius: 14px; }
  .sidebar .panel h3 { display: none; }
  .content { order: 2; }
  .side-foot { order: 3; }                        /* ...so export/import sits below the jobs */
  .tabs { flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; }
  .tabs::-webkit-scrollbar { display: none; }
  .tab { flex: 0 0 auto; padding: 7px 11px; font-size: 13.5px; }
  .filters { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .filters .search { grid-column: 1 / -1; }
  .filters .toggle { grid-column: 1 / -1; }
  .grid { grid-template-columns: 1fr; gap: 10px; }
  .drawer { width: 100vw; }
  .drawer-body { padding: 14px 14px 28px; }
  .title { font-size: 17px; }
  .btn { flex: 1 1 auto; justify-content: center; }
}
</style>
</head>
<body>
<header class="hero">
  <div class="wrap">
    <div class="brand">
      <div class="logo"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4.5"/><path d="M12 12 19 5" stroke-linecap="round"/><circle cx="12" cy="12" r="1.4" fill="white"/></svg></div>
      <div>
        <h1>Job Radar</h1>
        <p class="tagline">Fresh roles matched to your skills — C++, Go, Python, distributed systems, networking &amp; security.</p>
        <div class="status">
          <span class="pill"><span class="dot"></span><span id="updated"></span></span>
          <span class="pill" id="nextrun"></span>
        </div>
      </div>
    </div>
    <section class="stats" aria-label="Summary">
      <div class="stat"><div class="label">Strong matches</div><div class="value" id="s-strong">0</div><div class="sub">score 8–10</div></div>
      <div class="stat"><div class="label">Posted today</div><div class="value" id="s-today">0</div><div class="sub">across all jobs</div></div>
      <div class="stat"><div class="label">Referrals asked</div><div class="value" id="s-refs">0</div><div class="sub" id="s-refs-sub">people contacted</div></div>
      <div class="stat"><div class="label">Applied</div><div class="value" id="s-applied">0</div><div class="sub">in this browser</div></div>
    </section>
  </div>
</header>

<div class="wrap layout">
  <aside class="sidebar" aria-label="Filters">
    <div class="panel">
      <h3>Show</h3>
      <div class="tabs" role="tablist">
        <button class="tab" role="tab" data-tab="strong" aria-selected="true" title="Score 8–10"><span>Strong · 8–10</span><span class="n" id="n-strong"></span></button>
        <button class="tab" role="tab" data-tab="medium" aria-selected="false" title="Score 5–7"><span>Medium · 5–7</span><span class="n" id="n-medium"></span></button>
        <button class="tab" role="tab" data-tab="below" aria-selected="false" title="Score below 5"><span>Below · &lt;5</span><span class="n" id="n-below"></span></button>
        <button class="tab" role="tab" data-tab="all" aria-selected="false"><span>All jobs</span><span class="n" id="n-all"></span></button>
      </div>
    </div>
    <div class="panel filters">
      <h3>Filter</h3>
      <label class="search"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5" stroke-linecap="round"/></svg>
        <input type="search" id="q" placeholder="Title, company, skill…" aria-label="Search"></label>
      <select id="company" aria-label="Company"><option value="">All companies</option></select>
      <select id="region" aria-label="Location">
        <option value="">All locations</option><option value="India">India</option>
        <option value="United States">United States</option><option value="Remote">Remote</option>
      </select>
      <select id="age" aria-label="Posted">
        <option value="0">Posted any time</option><option value="1">Posted today</option>
        <option value="2">Posted in last 2 days</option><option value="7">Posted in last 7 days</option>
        <option value="15">Posted in last 15 days</option>
      </select>
      <label class="toggle"><input type="checkbox" id="showDone"> Show applied &amp; hidden</label>
      <label class="toggle" title="Jobs whose LinkedIn description couldn't be read yet; scored from title and location"><input type="checkbox" id="showEst" checked> Include estimated scores</label>
    </div>
    <div class="panel side-foot">
      Jobs from LinkedIn and companies' careers sites, checked every 5 hours. "Applied", "Not interested" and your referral tracker are saved in this browser.
      <div class="row">
        <button class="btn" type="button" id="export">Export tracker</button>
        <label class="btn" for="importFile">Import</label>
        <input type="file" id="importFile" accept="application/json" hidden>
      </div>
    </div>
  </aside>

  <main class="content">
    <div class="summary" id="summary"></div>
    <div id="list"></div>
  </main>
</div>

<div class="scrim" id="scrim" hidden></div>
<aside class="drawer" id="drawer" role="dialog" aria-modal="true" aria-labelledby="drawer-title" hidden>
  <div class="drawer-head">
    <button class="icon-btn" type="button" id="drawer-close" aria-label="Close details">
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg>
    </button>
    <div class="crumb" id="drawer-crumb"></div>
    <button class="icon-btn" type="button" id="drawer-prev" aria-label="Previous job">‹</button>
    <button class="icon-btn" type="button" id="drawer-next" aria-label="Next job">›</button>
  </div>
  <div class="drawer-body" id="drawer-body"></div>
</aside>
<div class="toast" id="toast" role="status" aria-live="polite"></div>

<script type="application/json" id="data">__DATA__</script>
<script>
(function () {
  "use strict";
  var DATA = JSON.parse(document.getElementById("data").textContent);
  var jobs = DATA.jobs;
  var MONTHS = ["January","February","March","April","May","June","July","August","September","October","November","December"];
  var store = {};
  try { store = JSON.parse(localStorage.getItem("jobradar") || "{}") || {}; } catch (e) { store = {}; }
  function save() { try { localStorage.setItem("jobradar", JSON.stringify(store)); } catch (e) {} }
  // Referral tracker: { jobId: [ {name, url, status, date} ] }
  var refs = {};
  try { refs = JSON.parse(localStorage.getItem("jobradar_refs") || "{}") || {}; } catch (e) { refs = {}; }
  function saveRefs() { try { localStorage.setItem("jobradar_refs", JSON.stringify(refs)); } catch (e) {} }
  var REF = DATA.referral || {};
  var STATUSES = [["sent", "Request sent"], ["accepted", "Accepted"], ["replied", "Replied"],
                  ["referred", "Referred ✓"], ["no", "No response"]];
  var openPanels = {}, typedNames = {}, noteKinds = {};
  var openId = null, order = [];
  function toast(msg) {
    var t = document.getElementById("toast"); t.textContent = msg; t.classList.add("on");
    clearTimeout(toast._t); toast._t = setTimeout(function () { t.classList.remove("on"); }, 1800);
  }
  function copy(text) {
    function fallback() {
      var ta = document.createElement("textarea"); ta.value = text; document.body.appendChild(ta); ta.select();
      try { document.execCommand("copy"); toast("Copied"); } catch (e) { toast("Select the text and copy it"); }
      document.body.removeChild(ta);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { toast("Copied"); }, fallback);
    } else { fallback(); }
  }
  function cityOf(loc) {
    var first = (loc || "").split(/[;|]/)[0].trim();
    var m = first.match(/^[A-Z]{2},\s*[A-Z]{2,3},\s*(.+)$/);  // "IN, KA, Bengaluru" / "US, CA, Santa Clara"
    var city = m ? m[1] : first.split(",")[0];
    var m2 = city.match(/^(?:India|United States|USA|US|[A-Z][a-z]+)\s+-\s+(.+)$/);  // "India - Hyderabad"
    if (m2) city = m2[1];
    return city.split("/")[0].replace(/\s+(Division|Area)$/i, "").trim();
  }
  function fill(tpl, j, name) {
    var role = j.title.length > 60 ? j.title.slice(0, 57).trim() + "…" : j.title;
    return (tpl || "").replace(/\{name\}/g, name || "there").replace(/\{role\}/g, role)
      .replace(/\{company\}/g, j.company).replace(/\{job_id\}/g, j.id).replace(/\{url\}/g, j.url);
  }
  function peopleUrl(j, keywords) {
    var kw = keywords.replace(/\{city\}/g, cityOf(j.location)).trim();
    if (j.company_slug) {
      return "https://www.linkedin.com/company/" + encodeURIComponent(j.company_slug) + "/people/?keywords=" + encodeURIComponent(kw);
    }
    return "https://www.linkedin.com/search/results/people/?keywords=" + encodeURIComponent(j.company + " " + kw);
  }
  function followUpDue(c) {
    var days = REF.follow_up_after_days || 5;
    return (c.status === "sent" || c.status === "accepted") && (Date.now() - new Date(c.date).getTime()) > days * 86400000;
  }

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function svg(path) {
    var s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    s.setAttribute("width", "14"); s.setAttribute("height", "14"); s.setAttribute("viewBox", "0 0 24 24");
    s.setAttribute("fill", "none"); s.setAttribute("stroke", "currentColor"); s.setAttribute("stroke-width", "2");
    s.setAttribute("stroke-linecap", "round"); s.setAttribute("stroke-linejoin", "round");
    s.innerHTML = path; // fixed icon markup only, never job data
    return s;
  }
  var ICON = {
    cal: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/>',
    pin: '<path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    ext: '<path d="M14 4h6v6M20 4l-9 9M19 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1h5"/>',
    check: '<path d="M5 12l5 5 9-10"/>',
    x: '<path d="M6 6l12 12M18 6 6 18"/>',
    bag: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M3 13h18"/>',
    people: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0"/><circle cx="17" cy="9" r="2.5"/><path d="M16 14.2a5 5 0 0 1 5.5 5.8"/>'
  };

  // "2026-12-03" -> Date at local midnight
  function day(iso) { var p = (iso || "").split("-"); return p.length === 3 ? new Date(+p[0], +p[1] - 1, +p[2]) : null; }
  function today0() { var t = new Date(); return new Date(t.getFullYear(), t.getMonth(), t.getDate()); }
  function daysAgo(iso) { var d = day(iso); return d ? Math.round((today0() - d) / 86400000) : null; }
  // "3 December" (adds the year only if it isn't this year)
  function niceDate(iso) {
    var d = day(iso); if (!d) return "";
    return d.getDate() + " " + MONTHS[d.getMonth()] + (d.getFullYear() !== new Date().getFullYear() ? " " + d.getFullYear() : "");
  }
  function groupLabel(iso) {
    var n = daysAgo(iso);
    if (n === null) return "Date unknown";
    if (n <= 0) return "Today";
    if (n === 1) return "Yesterday";
    return niceDate(iso);
  }
  function ago(iso) {
    var s = (Date.now() - new Date(iso).getTime()) / 1000;
    if (s < 3600) return Math.max(1, Math.round(s / 60)) + " min ago";
    if (s < 86400) return Math.round(s / 3600) + " h ago";
    var d = Math.round(s / 86400); return d + (d === 1 ? " day ago" : " days ago");
  }
  function timeIST(iso) {
    var d = new Date(iso);
    var f = d.toLocaleString("en-IN", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Kolkata" });
    return f + " IST";
  }
  var PALETTE = [["#4f46e5","#7c3aed"],["#0891b2","#06b6d4"],["#059669","#10b981"],["#db2777","#f472b6"],
                 ["#ea580c","#f59e0b"],["#2563eb","#38bdf8"],["#7c3aed","#c084fc"],["#0f766e","#14b8a6"],["#be123c","#fb7185"]];
  function hash(s) { var h = 0; for (var i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0; return h; }
  function initials(name) {
    var w = name.replace(/[^A-Za-z0-9 ]/g, " ").trim().split(/\s+/);
    return ((w[0] || "?")[0] + (w[1] ? w[1][0] : (w[0] || "").slice(1, 2))).toUpperCase();
  }
  function level(score) { return score >= 7 ? "hi" : score >= 5 ? "md" : "lo"; }

  // header + stats
  document.getElementById("updated").textContent = "Updated " + timeIST(DATA.built_at);
  document.getElementById("nextrun").textContent = "Next refresh ~ " + timeIST(DATA.next_run);
  var cos = {};
  jobs.forEach(function (j) { cos[j.company] = (cos[j.company] || 0) + 1; });
  document.getElementById("s-strong").textContent = jobs.filter(function (j) { return tierOf(j) === "strong"; }).length;
  document.getElementById("s-today").textContent = jobs.filter(function (j) { return daysAgo(j.posted) === 0; }).length;

  var sel = document.getElementById("company");
  Object.keys(cos).sort(function (a, b) { return a.localeCompare(b); }).forEach(function (c) {
    var o = el("option", null, c + " (" + cos[c] + ")"); o.value = c; sel.appendChild(o);
  });

  var tab = "strong";
  // Tier from the score: Strong 8-10 (scored with the description), Medium 5-7, Below < 5.
  // "Estimated" jobs (description not read yet) can be Medium at most.
  function est(j) { return j.status === "pending"; }
  function tierOf(j) {
    if (!est(j) && j.status === "match" && j.score >= 8) return "strong";
    return j.score >= 5 ? "medium" : "below";
  }
  var q = document.getElementById("q"), region = document.getElementById("region"),
      age = document.getElementById("age"), showDone = document.getElementById("showDone"),
      showEst = document.getElementById("showEst");

  function fact(icon, text) { var f = el("span", "fact"); f.appendChild(svg(ICON[icon])); f.appendChild(el("span", null, text)); return f; }

  function compactCard(j) {
    var st = store[j.id] || "", pend = est(j), lv = { strong: "hi", medium: "md", below: "lo" }[tierOf(j)];
    var c = el("article", "jcard " + lv + (st ? " done" : "") + (openId === j.id ? " sel" : ""));
    c.tabIndex = 0; c.setAttribute("role", "button");
    c.setAttribute("aria-label", j.title + " at " + j.company + ", score " + j.score + " of 10. Open details.");
    var top = el("div", "jc-top");
    var av = el("div", "avatar", initials(j.company || "?"));
    var pal = PALETTE[hash(j.company || "") % PALETTE.length];
    av.style.background = "linear-gradient(135deg," + pal[0] + "," + pal[1] + ")";
    top.appendChild(av);
    var main = el("div", "jc-main");
    main.appendChild(el("h3", "jc-title", j.title));
    var co = el("div", "jc-co"); co.appendChild(el("b", null, j.company));
    co.appendChild(document.createTextNode(" · " + (cityOf(j.location) || j.region || "")));
    main.appendChild(co);
    top.appendChild(main);
    var sc = el("span", "score " + lv, pend ? "~" + j.score : String(j.score)); sc.title = pend ? "Estimated score (description not read yet)" : "Match score out of 10";
    top.appendChild(sc);
    c.appendChild(top);

    var meta = el("div", "jc-meta");
    if (j.posted) meta.appendChild(fact("cal", niceDate(j.posted)));
    if (j.exp) meta.appendChild(fact("bag", j.exp));
    if ((Date.now() - new Date(j.found_at).getTime()) < 6 * 3600 * 1000) meta.appendChild(el("span", "badge new", "New"));
    if (j.source === "careers site") meta.appendChild(el("span", "badge career", "Careers site"));
    if (pend) meta.appendChild(el("span", "badge pend", "Estimated"));
    if (st === "applied") meta.appendChild(el("span", "badge applied", "Applied"));
    var mine = refs[j.id] || [];
    if (mine.length) meta.appendChild(el("span", "badge " + (mine.some(followUpDue) ? "due" : "refs"),
                                          (mine.some(followUpDue) ? "Follow up · " : "") + mine.length + " asked"));
    c.appendChild(meta);

    var all = (j.skills || []).concat(j.extras || []);
    if (all.length) {
      var sk = el("div", "jc-skills");
      all.slice(0, 3).forEach(function (s) { sk.appendChild(el("span", null, s)); });
      if (all.length > 3) sk.appendChild(el("span", "more", "+" + (all.length - 3)));
      c.appendChild(sk);
    }
    c.onclick = function () { openJob(j.id); };
    c.onkeydown = function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openJob(j.id); } };
    return c;
  }

  function detailView(j) {
    var st = store[j.id] || "", pend = est(j), lv = { strong: "hi", medium: "md", below: "lo" }[tierOf(j)];
    var c = el("article", "detail " + lv);

    var head = el("div", "head");
    var av = el("div", "avatar", initials(j.company || "?"));
    var pal = PALETTE[hash(j.company || "") % PALETTE.length];
    av.style.background = "linear-gradient(135deg," + pal[0] + "," + pal[1] + ")";
    head.appendChild(av);

    var info = el("div", "info");
    var a = el("a", "title", j.title); a.id = "drawer-title"; a.href = j.url; a.target = "_blank"; a.rel = "noopener noreferrer";
    info.appendChild(a);
    var comp = el("div", "company"); comp.appendChild(el("b", null, j.company)); info.appendChild(comp);
    head.appendChild(info);

    var ring = el("div", "ring"); ring.style.setProperty("--p", Math.max(4, Math.min(100, j.score * 10)));
    ring.title = "Match score " + j.score + "/10";
    var rs = el("span"); rs.appendChild(document.createTextNode(String(j.score)));
    var sm = el("small", null, "/ 10"); rs.appendChild(sm); ring.appendChild(rs);
    head.appendChild(ring);
    c.appendChild(head);

    var facts = el("div", "facts");
    var isNew = (Date.now() - new Date(j.found_at).getTime()) < 6 * 3600 * 1000;
    if (isNew) facts.appendChild(el("span", "badge new", "New"));
    var SRC = { "skill search": ["skill", "Skill match"], "careers site": ["career", "Careers site"] };
    var src = SRC[j.source] || ["watch", "Watched company"];
    facts.appendChild(el("span", "badge " + src[0], src[1]));
    if (pend) facts.appendChild(el("span", "badge pend", "Estimated score"));
    if (st) facts.appendChild(el("span", "badge " + (st === "applied" ? "applied" : "pend"), st === "applied" ? "Applied" : "Not interested"));
    var mine = refs[j.id] || [];
    if (mine.length) {
      var replied = mine.filter(function (c) { return c.status === "replied" || c.status === "referred"; }).length;
      facts.appendChild(el("span", "badge refs", "Referrals: " + mine.length + " asked" + (replied ? " · " + replied + " replied" : "")));
      if (mine.some(followUpDue)) facts.appendChild(el("span", "badge due", "Follow up"));
    }
    if (j.posted) facts.appendChild(fact("cal", "Posted " + niceDate(j.posted)));
    if (j.exp) facts.appendChild(fact("bag", "Asks for " + j.exp));
    facts.appendChild(fact("pin", j.location));
    facts.appendChild(fact("clock", "Found " + ago(j.found_at)));
    c.appendChild(facts);

    var m = el("div", "match");
    var pct = Math.round(j.skill_ratio * 100);
    var meter = el("div", "meter"); var bar = el("i"); bar.style.width = Math.max(3, pct) + "%"; meter.appendChild(bar);
    m.appendChild(meter); m.appendChild(el("span", null, pct + "% of your skills (" + j.skills.length + " of 14)"));
    if (pend) {
      m.textContent = "";
      m.appendChild(el("span", null, "Estimated from the title, company and location: LinkedIn hasn't let the agent read this description yet. It's re-read on later runs (best estimates first) and gets a real score then."));
    }
    c.appendChild(m);

    var extras = j.extras || [];
    if (j.skills.length || j.domain || extras.length) {
      var sk = el("div", "skills");
      j.skills.forEach(function (s) { sk.appendChild(el("span", null, s)); });
      extras.forEach(function (s) { var x = el("span", "extra", s); x.title = "From your resume"; sk.appendChild(x); });
      if (j.domain) sk.appendChild(el("span", "dom", j.domain));
      c.appendChild(sk);
    }

    var crit = Object.keys(j.criteria || {});
    if (j.excerpt || crit.length) {
      c.appendChild(el("div", "section-title", "Job description"));
      if (j.excerpt) c.appendChild(el("p", "excerpt", j.excerpt));
      if (crit.length) {
        var cr = el("div", "crit");
        crit.forEach(function (k) { cr.appendChild(el("span", null, k + ": " + j.criteria[k])); });
        c.appendChild(cr);
      }
      var more = el("a", "tip", "Full description on " + (/linkedin\.com/i.test(j.url) ? "LinkedIn" : "the careers site") + " ↗");
      more.href = j.url; more.target = "_blank"; more.rel = "noopener noreferrer"; more.style.display = "inline-block";
      c.appendChild(more);
    }

    var act = el("div", "actions");
    var open = el("a", "btn primary"); open.href = j.url; open.target = "_blank"; open.rel = "noopener noreferrer";
    var onLinkedIn = /linkedin\.com/i.test(j.url);
    open.appendChild(el("span", null, onLinkedIn ? "Apply on LinkedIn" : "Apply on careers site")); open.appendChild(svg(ICON.ext));
    act.appendChild(open);
    var refBtn = el("button", "btn ref" + (openPanels[j.id] ? " open" : ""));
    refBtn.type = "button"; refBtn.appendChild(svg(ICON.people));
    refBtn.appendChild(el("span", null, "Get a referral"));
    refBtn.onclick = function () { openPanels[j.id] = !openPanels[j.id]; render(); };
    act.appendChild(refBtn);
    [["applied", "Applied", "check", "on"], ["hidden", "Not interested", "x", "off"]].forEach(function (b) {
      var btn = el("button", "btn" + (st === b[0] ? " " + b[3] : ""));
      btn.type = "button"; btn.appendChild(svg(ICON[b[2]]));
      btn.appendChild(el("span", null, st === b[0] ? (b[0] === "applied" ? "Applied" : "Hidden") : b[1]));
      btn.onclick = function () { if (store[j.id] === b[0]) delete store[j.id]; else store[j.id] = b[0]; save(); render(); };
      act.appendChild(btn);
    });
    c.appendChild(act);
    if (openPanels[j.id]) c.appendChild(referralPanel(j));
    return c;
  }

  function referralPanel(j) {
    var p = el("div", "refpanel");

    // 1) find people
    var s1 = el("div", "step"); s1.appendChild(el("h4", null, "1 · Find people at " + j.company));
    if (REF.plan) s1.appendChild(el("div", "tip plan", REF.plan));
    var ppl = el("div", "people");
    (REF.people_searches || []).forEach(function (ps) {
      var a = el("a"); a.href = peopleUrl(j, ps.keywords); a.target = "_blank"; a.rel = "noopener noreferrer";
      a.appendChild(document.createTextNode(ps.label.replace(/\{city\}/g, cityOf(j.location) || "the job's city")));
      if (ps.hint) a.appendChild(el("small", null, ps.hint));
      ppl.appendChild(a);
    });
    s1.appendChild(ppl);
    s1.appendChild(el("div", "tip", "Each opens LinkedIn's People search for this company in a new tab."));
    p.appendChild(s1);

    // 2) note
    var s2 = el("div", "step"); s2.appendChild(el("h4", null, "2 · Connection note"));
    var kind = noteKinds[j.id] || "referral";
    var kinds = el("div", "tabs notekind");
    [["referral", "Referral note (engineers)"], ["recruiter", "Recruiter note"]].forEach(function (k) {
      var b = el("button", "tab", k[1]); b.type = "button"; b.setAttribute("aria-selected", String(kind === k[0]));
      b.onclick = function () { noteKinds[j.id] = k[0]; render(); };
      kinds.appendChild(b);
    });
    if (REF.recruiter_note) s2.appendChild(kinds);
    var tpl = kind === "recruiter" && REF.recruiter_note ? REF.recruiter_note : REF.note;
    var row = el("div", "row");
    var nameIn = el("input"); nameIn.type = "text"; nameIn.placeholder = "Their first name"; nameIn.setAttribute("aria-label", "Their first name");
    var copyNote = el("button", "btn primary"); copyNote.type = "button"; copyNote.appendChild(el("span", null, "Copy note"));
    var copyFollow = el("button", "btn"); copyFollow.type = "button"; copyFollow.appendChild(el("span", null, "Copy follow-up message"));
    var chars = el("span", "chars");
    row.appendChild(nameIn); row.appendChild(copyNote); row.appendChild(copyFollow); row.appendChild(chars);
    s2.appendChild(row);
    var ta = el("textarea"); ta.setAttribute("aria-label", "Connection note");
    s2.appendChild(ta);
    function refresh() {
      ta.value = fill(tpl, j, nameIn.value.trim());
      var n = ta.value.length; chars.textContent = n + " / 300";
      chars.className = "chars" + (n > 300 ? " over" : "");
    }
    nameIn.value = typedNames[j.id] || "";
    nameIn.addEventListener("input", function () { typedNames[j.id] = nameIn.value; refresh(); });
    ta.addEventListener("input", function () { var n = ta.value.length; chars.textContent = n + " / 300"; chars.className = "chars" + (n > 300 ? " over" : ""); });
    copyNote.onclick = function () { copy(ta.value); };
    copyFollow.onclick = function () { copy(fill(REF.followup, j, nameIn.value.trim())); };
    refresh();
    s2.appendChild(el("div", "tip", "On their profile: Connect → Add a note → paste. Once they accept, send the follow-up message with the job link."));
    p.appendChild(s2);

    // 3) tracker
    var s3 = el("div", "step"); s3.appendChild(el("h4", null, "3 · Track who you asked"));
    var add = el("div", "row");
    var who = el("input"); who.type = "text"; who.placeholder = "Name"; who.setAttribute("aria-label", "Name");
    var link = el("input"); link.type = "url"; link.placeholder = "LinkedIn profile URL (optional)"; link.setAttribute("aria-label", "Profile URL");
    link.style.flex = "1 1 200px";
    var addBtn = el("button", "btn"); addBtn.type = "button"; addBtn.appendChild(el("span", null, "+ Add"));
    add.appendChild(who); add.appendChild(link); add.appendChild(addBtn);
    s3.appendChild(add);
    function addContact() {
      var name = who.value.trim() || nameIn.value.trim();
      if (!name) { who.focus(); return; }
      var url = link.value.trim();
      if (url && !/^https:\/\/([a-z]+\.)?linkedin\.com\//i.test(url)) url = "";
      (refs[j.id] = refs[j.id] || []).push({ name: name, url: url, status: "sent", date: new Date().toISOString() });
      saveRefs(); render(); toast("Added " + name);
    }
    addBtn.onclick = addContact;
    who.addEventListener("keydown", function (e) { if (e.key === "Enter") addContact(); });
    var list = el("ul", "contacts");
    (refs[j.id] || []).forEach(function (cnt, i) {
      var li = el("li");
      var w = el("span", "who");
      if (cnt.url) { var a = el("a", null, cnt.name); a.href = cnt.url; a.target = "_blank"; a.rel = "noopener noreferrer"; w.appendChild(a); }
      else w.textContent = cnt.name;
      li.appendChild(w);
      var sel2 = el("select"); sel2.setAttribute("aria-label", "Status");
      STATUSES.forEach(function (s) { var o = el("option", null, s[1]); o.value = s[0]; if (cnt.status === s[0]) o.selected = true; sel2.appendChild(o); });
      sel2.onchange = function () { cnt.status = sel2.value; cnt.date = new Date().toISOString(); saveRefs(); render(); };
      li.appendChild(sel2);
      li.appendChild(el("span", "when", (followUpDue(cnt) ? "⏰ follow up · " : "") + ago(cnt.date)));
      var del = el("button", null, "×"); del.type = "button"; del.title = "Remove";
      del.onclick = function () { refs[j.id].splice(i, 1); if (!refs[j.id].length) delete refs[j.id]; saveRefs(); render(); };
      li.appendChild(del);
      list.appendChild(li);
    });
    s3.appendChild(list);
    if (!(refs[j.id] || []).length) s3.appendChild(el("div", "tip", "Add each person after you send the request, then update the status as they respond."));
    p.appendChild(s3);
    return p;
  }

  document.getElementById("export").onclick = function () {
    var blob = new Blob([JSON.stringify({ app: "job-radar", exported_at: new Date().toISOString(), marks: store, referrals: refs }, null, 1)],
                        { type: "application/json" });
    var a = document.createElement("a"); a.href = URL.createObjectURL(blob);
    a.download = "job-radar-tracker.json"; document.body.appendChild(a); a.click(); a.remove();
  };
  document.getElementById("importFile").onchange = function (e) {
    var f = e.target.files[0]; if (!f) return;
    var r = new FileReader();
    r.onload = function () {
      try {
        var d = JSON.parse(r.result);
        if (!d || d.app !== "job-radar") throw new Error("not a Job Radar export");
        Object.keys(d.marks || {}).forEach(function (k) { if (typeof d.marks[k] === "string") store[k] = d.marks[k]; });
        Object.keys(d.referrals || {}).forEach(function (k) {
          var have = refs[k] || [];
          (d.referrals[k] || []).forEach(function (c) {
            if (c && typeof c.name === "string" && !have.some(function (h) { return h.name === c.name; })) {
              have.push({ name: c.name, url: /^https:\/\/([a-z]+\.)?linkedin\.com\//i.test(c.url || "") ? c.url : "",
                          status: String(c.status || "sent"), date: String(c.date || new Date().toISOString()) });
            }
          });
          if (have.length) refs[k] = have;
        });
        save(); saveRefs(); render(); toast("Tracker imported");
      } catch (err) { toast("Couldn't import that file"); }
      e.target.value = "";
    };
    r.readAsText(f);
  };

  function passes(j, ignoreTab) {
    if (!ignoreTab && tab !== "all" && tierOf(j) !== tab) return false;
    if (est(j) && !showEst.checked) return false;
    if (store[j.id] && !showDone.checked) return false;
    if (sel.value && j.company !== sel.value) return false;
    var rg = region.value;
    if (rg && j.region !== rg && !(rg === "Remote" && /remote/i.test(j.location))) return false;
    var days = +age.value;
    if (days) { var n = daysAgo(j.posted); if (n === null || n >= days) return false; }
    var text = q.value.trim().toLowerCase();
    if (text) {
      var hay = (j.title + " " + j.company + " " + j.location + " " + j.skills.join(" ") + " " + (j.excerpt || "")).toLowerCase();
      if (hay.indexOf(text) === -1) return false;
    }
    return true;
  }

  function render() {
    var list = document.getElementById("list"); list.textContent = "";
    var counts = { strong: 0, medium: 0, below: 0, all: 0 };
    jobs.forEach(function (j) { if (passes(j, true)) { counts[tierOf(j)]++; counts.all++; } });
    ["strong", "medium", "below", "all"].forEach(function (k) { document.getElementById("n-" + k).textContent = counts[k]; });
    var applied = 0; Object.keys(store).forEach(function (k) { if (store[k] === "applied") applied++; });
    document.getElementById("s-applied").textContent = applied;
    var asked = 0, due = 0, referred = 0;
    Object.keys(refs).forEach(function (k) {
      (refs[k] || []).forEach(function (c) { asked++; if (followUpDue(c)) due++; if (c.status === "referred") referred++; });
    });
    document.getElementById("s-refs").textContent = asked;
    document.getElementById("s-refs-sub").textContent =
      referred ? referred + " referred" + (due ? " · " + due + " to follow up" : "") :
      due ? due + " to follow up" : "people contacted";

    var shown = jobs.filter(function (j) { return passes(j, false); });
    document.getElementById("summary").textContent = shown.length + " job" + (shown.length === 1 ? "" : "s") +
      " · newest postings first";
    if (!shown.length) {
      var e = el("div", "empty");
      e.appendChild(el("div", null, "🛰️"));
      e.appendChild(el("h3", null, jobs.length ? "No jobs match these filters" : "No jobs yet"));
      e.appendChild(el("div", null, jobs.length ? "Try another tab, or clear the search and filters."
                                                : "The radar refreshes every 5 hours; new matches will land here."));
      list.appendChild(e); order = []; renderDrawer(); return;
    }
    var groups = [], cur = null;
    shown.forEach(function (j) {
      var key = j.posted || "";
      if (!cur || cur.key !== key) { cur = { key: key, items: [] }; groups.push(cur); }
      cur.items.push(j);
    });
    groups.forEach(function (g) {
      var sec = el("section", "group");
      var h = el("div", "group-head");
      h.appendChild(el("h2", null, groupLabel(g.key)));
      h.appendChild(el("span", "count", g.items.length + (g.items.length === 1 ? " job" : " jobs")));
      h.appendChild(el("span", "line"));
      sec.appendChild(h);
      var grid = el("div", "grid");
      g.items.forEach(function (j) { grid.appendChild(compactCard(j)); });
      sec.appendChild(grid);
      list.appendChild(sec);
    });
    order = shown.map(function (j) { return j.id; });
    renderDrawer();
  }

  Array.prototype.forEach.call(document.querySelectorAll(".tab"), function (b) {
    b.addEventListener("click", function () {
      tab = b.getAttribute("data-tab");
      Array.prototype.forEach.call(document.querySelectorAll(".tab"), function (x) {
        x.setAttribute("aria-selected", String(x === b));
      });
      render();
    });
  });
  [q, sel, region, age, showDone, showEst].forEach(function (n) { n.addEventListener("input", render); n.addEventListener("change", render); });

  // ----- details drawer: opened by clicking a card; #job=<id> in the URL so Back closes it -----
  var drawer = document.getElementById("drawer"), scrim = document.getElementById("scrim"),
      dbody = document.getElementById("drawer-body"), lastFocus = null;
  function byId(id) { for (var i = 0; i < jobs.length; i++) if (jobs[i].id === id) return jobs[i]; return null; }
  function renderDrawer() {
    var j = openId && byId(openId);
    if (!j) { hideDrawer(); return; }
    var keep = dbody.scrollTop;
    dbody.textContent = "";
    dbody.appendChild(detailView(j));
    dbody.scrollTop = keep;
    var i = order.indexOf(j.id);
    document.getElementById("drawer-crumb").textContent = i >= 0 ? "Job " + (i + 1) + " of " + order.length : j.company;
    document.getElementById("drawer-prev").disabled = i <= 0;
    document.getElementById("drawer-next").disabled = i < 0 || i >= order.length - 1;
  }
  function showDrawer() {
    if (!drawer.hidden && drawer.classList.contains("on")) return;
    lastFocus = document.activeElement;
    drawer.hidden = false; scrim.hidden = false;
    requestAnimationFrame(function () {
      if (!openId) return;  // closed again before the animation frame (e.g. quick Back)
      drawer.classList.add("on"); scrim.classList.add("on");
    });
    document.body.style.overflow = "hidden";
    document.getElementById("drawer-close").focus();
  }
  function hideDrawer() {
    if (drawer.hidden && !drawer.classList.contains("on")) return;
    drawer.classList.remove("on"); scrim.classList.remove("on");
    document.body.style.overflow = "";
    setTimeout(function () { if (!openId) { drawer.hidden = true; scrim.hidden = true; } }, 220);
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }
  function openJob(id, fromHistory) {
    openId = id;
    if (!fromHistory) {
      if (location.hash.indexOf("#job=") === 0) history.replaceState({ job: id }, "", "#job=" + encodeURIComponent(id));
      else history.pushState({ job: id }, "", "#job=" + encodeURIComponent(id));
    }
    dbody.scrollTop = 0;
    render(); showDrawer();
  }
  function closeJob() {
    if (location.hash.indexOf("#job=") === 0) { history.back(); return; }  // popstate does the rest
    openId = null; render();
  }
  function step(delta) {
    var i = order.indexOf(openId);
    if (i >= 0 && order[i + delta]) openJob(order[i + delta]);
  }
  window.addEventListener("popstate", function () {
    var m = location.hash.match(/^#job=(.+)$/);
    openId = m ? decodeURIComponent(m[1]) : null;
    if (openId) { dbody.scrollTop = 0; render(); showDrawer(); } else { render(); }
  });
  document.getElementById("drawer-close").onclick = closeJob;
  document.getElementById("drawer-prev").onclick = function () { step(-1); };
  document.getElementById("drawer-next").onclick = function () { step(1); };
  scrim.onclick = closeJob;
  document.addEventListener("keydown", function (e) {
    if (!openId) return;
    var tag = (e.target && e.target.tagName) || "";
    if (e.key === "Escape") closeJob();
    else if (!/INPUT|TEXTAREA|SELECT/.test(tag) && (e.key === "ArrowRight" || e.key === "j")) step(1);
    else if (!/INPUT|TEXTAREA|SELECT/.test(tag) && (e.key === "ArrowLeft" || e.key === "k")) step(-1);
  });

  var start = location.hash.match(/^#job=(.+)$/);
  if (start && byId(decodeURIComponent(start[1]))) { openId = decodeURIComponent(start[1]); render(); showDrawer(); }
  else render();
})();
</script>
</body>
</html>
"""


def next_run(now_utc):
    """Next scheduled run (UTC) after now, from RUN_HOURS_UTC / RUN_MINUTE_UTC."""
    for add_days in (0, 1):
        base = (now_utc + timedelta(days=add_days)).replace(minute=RUN_MINUTE_UTC, second=0, microsecond=0)
        for h in RUN_HOURS_UTC:
            t = base.replace(hour=h)
            if t > now_utc:
                return t
    return now_utc + timedelta(hours=5)


def main():
    ap = argparse.ArgumentParser()
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--jobs", default=os.path.join(here, "jobs.json"))
    ap.add_argument("--out", default=os.path.join(here, "site"))
    ap.add_argument("--profile", default=os.path.join(here, "profile.json"))
    args = ap.parse_args()
    try:
        with open(args.profile, encoding="utf-8") as f:
            profile = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        profile = {}
    referral = profile.get("referral", {})
    max_age = profile.get("max_posted_age_days", 15)

    try:
        with open(args.jobs, encoding="utf-8") as f:
            db = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        db = {}
    now_utc = datetime.now(timezone.utc)
    today = now_utc.astimezone(IST).date()

    def fresh(j):  # posted within max_posted_age_days (unknown date counts as fresh)
        try:
            return (today - datetime.strptime(j.get("posted", "")[:10], "%Y-%m-%d").date()).days <= max_age
        except ValueError:
            return True

    # Newest posting first; within a day, most recently found, then highest score.
    jobs = sorted((j for j in db.values() if fresh(j)),
                  key=lambda j: (j.get("posted", ""), j["found_at"], j["score"]), reverse=True)
    stale = len(db) - len(jobs)
    data = {
        "built_at": now_utc.isoformat(),
        "next_run": next_run(now_utc).isoformat(),
        "referral": referral,
        "jobs": jobs,
    }
    blob = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")  # safe inside <script>

    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "index.html"), "w", encoding="utf-8") as f:
        f.write(PAGE.replace("__DATA__", blob))
    print("Wrote %s with %d jobs (%d older than %d days left out)" % (
        os.path.join(args.out, "index.html"), len(jobs), stale, max_age))


if __name__ == "__main__":
    main()
