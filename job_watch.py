#!/usr/bin/env python3
"""LinkedIn job watcher.

Reads companies.md and profile.json, searches LinkedIn's public (logged-out)
job listings for each company, scores new jobs against the profile, and
records them in seen_jobs.json and matches.md. Standard library only.

Usage:
  python3 job_watch.py              # normal run (writes files)
  python3 job_watch.py --dry-run    # print the report, write nothing
"""
import argparse
import html
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

import careers  # companies' own careers-site feeds (careers.py, next to this file)

IST = timezone(timedelta(hours=5, minutes=30))
SEARCH_URL = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
POSTING_URL = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{}"
VIEW_URL = "https://www.linkedin.com/jobs/view/{}"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
DAY_SECONDS = 86400

REGIONS = [
    ("India", {"location": "India"}),
    ("United States", {"location": "United States"}),
    ("Remote", {"location": "Worldwide", "f_WT": "2"}),
]


def log(msg):
    """Progress line, shown live in the GitHub Actions log."""
    print(msg, file=sys.stderr, flush=True)


class Blocked(Exception):
    """LinkedIn refused this one request (429/999); skip it and move on."""


class GiveUp(Exception):
    """The run's time budget or request cap is used up: stop making requests for this run.
    (LinkedIn refusals never end a run on their own; they're skipped and retried later.)"""


class Client:
    def __init__(self, max_requests, delay_range, time_budget_s):
        self.max_requests = max_requests
        self.delay_range = delay_range
        self.deadline = time.time() + time_budget_s
        self.time_budget_s = time_budget_s
        self.count = 0
        self.ok = 0
        self.blocked = 0

    def get(self, url):
        if self.count >= self.max_requests:
            raise GiveUp("hit the %d-request cap" % self.max_requests)
        if time.time() >= self.deadline:
            raise GiveUp("used this run's %d-minute search time" % (self.time_budget_s // 60))
        if self.count:
            time.sleep(random.uniform(*self.delay_range))
        self.count += 1
        req = urllib.request.Request(
            url,
            headers={"User-Agent": USER_AGENT, "Accept": "*/*", "Accept-Language": "en-US,en;q=0.9"},
        )
        started = time.time()
        what = urllib.parse.urlparse(url).path.rsplit("/", 1)[-1][:40]
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                body = resp.read().decode("utf-8", "replace")
            log("#%d %s -> 200 (%.1fs)" % (self.count, what, time.time() - started))
            self.ok += 1
            return body
        except urllib.error.HTTPError as e:
            log("#%d %s -> HTTP %d (%.1fs)" % (self.count, what, e.code, time.time() - started))
            if e.code in (429, 999):
                self.blocked += 1
                # Refusals come back instantly and are interleaved with successes: skip this one,
                # pause briefly, keep going. The run only ends on its time budget / request cap.
                wait = random.uniform(8, 15)
                log("refused; skipping this one, cooling off %.0fs" % wait)
                time.sleep(wait)
                raise Blocked("HTTP %d" % e.code)
            if e.code in (400, 404):
                return ""  # guest API answers 400 for an empty result page
            raise
        except Exception as e:
            log("#%d %s -> %s (%.1fs)" % (self.count, what, e, time.time() - started))
            raise


# ---------- input files ----------

def read_companies(path, include_inactive=False, auto=False):
    """Parse the markdown table in companies.md / companies_auto.md.

    Status: "active" (searched), "paused" (skipped), "never" (skipped, and never auto-added again).
    companies_auto.md has a 7th column, Added (YYYY-MM-DD).
    """
    companies = []
    try:
        f = open(path, encoding="utf-8")
    except FileNotFoundError:
        return companies
    with f:
        for line in f:
            line = line.strip()
            if not line.startswith("|") or set(line) <= set("|-: "):
                continue
            cells = [c.strip() for c in line.strip("|").split("|")]
            if cells[0].lower() == "company":
                continue
            cells += [""] * (7 - len(cells))
            name, cid, careers_page, status, extra, feed, added = cells[:7]
            status = (status or "active").lower().split()[0]
            if not name or (status in ("paused", "never") and not include_inactive):
                continue
            companies.append({
                "name": name,
                "id": re.sub(r"\D", "", cid),
                "careers": careers_page,
                "status": status,
                "keywords": [k.strip() for k in extra.split(",") if k.strip()],
                "feed": feed.strip("` "),  # e.g. "workday nvidia 5 NVIDIAExternalCareerSite"; see careers.py
                "added": added,
                "auto": auto,
            })
    return companies


AUTO_HEADER = """# Companies added automatically

The job agent adds the company of a **strong match** here when it isn't already watched (never recruiters /
consultancies; at most `max_new_per_run` per run and `max_active` active, see `profile.json` → `auto_watch`).
For each it tries to find a Greenhouse / Lever / Ashby careers feed; otherwise it's searched on LinkedIn
(India + Remote). A company with no strong match for `pause_after_days` days is set to `paused`.

You can edit this file: set Status to `never` to block a company for good, `paused` to stop it, or move the
row into `companies.md` to keep it permanently. Columns are the same as companies.md, plus Added.

| Company | LinkedIn ID | Careers page | Status | Extra keywords | Careers feed | Added |
|---|---|---|---|---|---|---|
"""


def write_auto_companies(path, rows):
    lines = [AUTO_HEADER.rstrip("\n")]
    for c in rows:
        lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            c["name"].replace("|", "/"), c.get("id", ""), c.get("careers", ""), c.get("status", "active"),
            ", ".join(c.get("keywords", [])), c.get("feed", ""), c.get("added", "")))
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, sort_keys=True, ensure_ascii=False)
        f.write("\n")


# ---------- LinkedIn parsing ----------

def strip_tags(s):
    s = re.sub(r"<(script|style)\b.*?</\1>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>|</p>|</li>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"[ \t\r\f\v]+", " ", html.unescape(s)).strip()


def parse_cards(page):
    jobs = []
    for chunk in re.split(r"<li\b", page)[1:]:
        m = re.search(r"urn:li:jobPosting:(\d+)", chunk) or re.search(r"/jobs/view/[^\"?]*?(\d{6,})", chunk)
        if not m:
            continue

        def grab(pattern):
            g = re.search(pattern, chunk, re.S)
            return strip_tags(g.group(1)) if g else ""

        jobs.append({
            "id": m.group(1),
            "title": grab(r'base-search-card__title[^>]*>(.*?)</h3>'),
            "company": grab(r'base-search-card__subtitle[^>]*>(.*?)</h4>'),
            "location": grab(r'job-search-card__location[^>]*>(.*?)</span>'),
            "posted": (re.search(r'<time[^>]*datetime="([\d-]+)"', chunk) or [None, ""])[1],
            "posted_text": grab(r'job-search-card__listdate[^>]*>(.*?)</time>'),
            # e.g. "netapp" from linkedin.com/company/netapp — used for the referral people searches
            "company_slug": (re.search(r'base-search-card__subtitle.*?linkedin\.com/company/([^/?"]+)', chunk, re.S)
                             or [None, ""])[1],
        })
    return jobs


def extract_description(raw, limit=900):
    """Return (excerpt, criteria) from a jobPosting page: the description's first ~900 chars,
    and LinkedIn's criteria list (Seniority level, Employment type, ...)."""
    m = re.search(r'show-more-less-html__markup[^>]*>(.*?)</div>', raw, re.S)
    body = strip_tags(m.group(1)) if m else ""
    body = "\n".join(line.strip() for line in body.splitlines() if line.strip())
    if len(body) > limit:
        cut = body.rfind(" ", 0, limit)
        body = body[: cut if cut > 0 else limit].rstrip() + "…"
    criteria = {}
    for k, v in re.findall(
            r'description__job-criteria-subheader[^>]*>(.*?)</h3>\s*<span[^>]*>(.*?)</span>', raw, re.S):
        criteria[strip_tags(k)] = strip_tags(v)
    return body, criteria


def city_of(location):
    """First city in a location. Handles Amazon/NVIDIA style "IN, KA, Bengaluru" / "US, CA, Santa Clara"."""
    first = re.split(r"[;|]", location or "")[0].strip()
    m = re.match(r"^[A-Z]{2},\s*[A-Z]{2,3},\s*(.+)$", first)
    city = m.group(1) if m else first.split(",")[0]
    m = re.match(r"^(?:India|United States|USA|US|California|Washington|Texas|[A-Z][a-z]+)\s+-\s+(.+)$", city)
    if m:  # Salesforce style "India - Hyderabad", "California - Palo Alto"
        city = m.group(1)
    return re.sub(r"\s+(Division|Area)$", "", city.split("/")[0]).strip()


def notify_phone(new, today):
    """One ntfy push for new strong matches posted in the last day (needs NTFY_TOPIC; see CLAUDE.md)."""
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    fresh = [j for j in new if posted_age_days(j, today) <= 1]
    if not topic or not fresh:
        return "no phone alert (%s)" % ("NTFY_TOPIC not set" if not topic else "no new strong matches from the last day")
    fresh.sort(key=lambda j: -j["score"])
    lines = ["%s — %s (%s) · %d/10" % (j["title"][:70], j["company"], city_of(j["location"]), j["score"])
             for j in fresh[:6]]
    if len(fresh) > 6:
        lines.append("+%d more on Job Radar" % (len(fresh) - 6))
    server = os.environ.get("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
    site = os.environ.get("SITE_URL", "https://job-radar-9565.pranav-pawar-job.workers.dev/")
    req = urllib.request.Request(
        "%s/%s" % (server, urllib.parse.quote(topic)), data="\n".join(lines).encode("utf-8"), method="POST",
        headers={"Title": "%d new strong job match%s" % (len(fresh), "" if len(fresh) == 1 else "es"),
                 "Click": site, "Tags": "briefcase",
                 "Priority": "4" if any(j["score"] >= 9 for j in fresh) else "3"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return "phone alert sent (%d jobs, HTTP %d)" % (len(fresh), r.status)
    except Exception as e:  # never fail the run over a notification
        return "phone alert failed: %s" % str(e)[:80]


def posted_age_days(job, today):
    """Days since the job was posted; 0 if the posting date is unknown."""
    try:
        return (today - date.fromisoformat((job.get("posted") or "")[:10])).days
    except ValueError:
        return 0


def update_jobs_db(path, new, low, unscored, dropped, now, keep_days, max_posted_age_days=15, title_ok=None):
    """jobs.json feeds the website, kept for `keep_days`.

    status: "match" / "below" (description read and scored), or "pending" (title fits but the
    description couldn't be read yet; scored on title + location only). A pending job is
    upgraded once a later run reads it, or removed if it then turns out not to fit (`dropped`).
    """
    db = load_json(path, {})
    for jid in dropped:
        if db.get(jid, {}).get("status") == "pending":
            del db[jid]
    for status, jobs in (("match", new), ("below", low), ("pending", unscored)):
        for j in jobs:
            old = db.get(j["id"])
            if status == "pending" and old and old["status"] != "pending":
                continue  # never downgrade a scored job
            db[j["id"]] = {
                "id": j["id"],
                "url": job_url(j),
                "title": j["title"],
                "company": j["company"],
                "location": j["location"],
                "region": j["region"],
                "posted": j.get("posted", ""),
                "found_at": old["found_at"] if old else j.get("found_at", now.isoformat()),
                "status": status,
                "score": j["score"],
                "skills": [r for r in j["reasons"] if not r.startswith("domain:")],
                "domain": next((r[8:] for r in j["reasons"] if r.startswith("domain:")), ""),
                "skill_ratio": round(j["skill_ratio"], 2),
                "source": j["source"],
                "excerpt": j.get("excerpt", ""),
                "criteria": j.get("criteria", {}),
                "company_slug": j.get("company_slug") or (old or {}).get("company_slug", ""),
                "extras": j.get("extras", []),
                "exp": j.get("exp", ""),  # experience the job asks for, e.g. "5–8 yrs"
            }
    # Keep a job only while it's fresh: posted within `max_posted_age_days`, found within `keep_days`.
    cutoff = now - timedelta(days=keep_days)
    db = {k: v for k, v in db.items()
          if datetime.fromisoformat(v["found_at"]) >= cutoff
          and posted_age_days(v, now.date()) <= max_posted_age_days
          and (title_ok is None or title_ok(v.get("title", "")))}  # drop jobs today's title rules reject
    save_json(path, db)


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def job_key(job):
    """Company + title + first city: spots the same opening found on LinkedIn and a careers site."""
    city = re.split(r"[,;/]", job.get("location", ""))[0]
    for junk in ("division", "area", "metropolitan"):
        city = city.lower().replace(junk, "")
    return "%s|%s|%s" % (norm(job.get("company", ""))[:12], norm(job.get("title", "")), norm(city))


def job_url(job):
    """The job's own link (careers site), or its LinkedIn page."""
    return job.get("url") or VIEW_URL.format(job["id"])


def excerpt_of(text, limit=900):
    body = "\n".join(line.strip() for line in (text or "").splitlines() if line.strip())
    if len(body) > limit:
        cut = body.rfind(" ", 0, limit)
        body = body[: cut if cut > 0 else limit].rstrip() + "…"
    return body


# ---------- matching ----------

class Matcher:
    def __init__(self, profile):
        flags = re.I
        self.p = profile
        self.include = [re.compile(x, flags) for x in profile["title_include"]]
        self.exclude = [re.compile(x, flags) for x in profile["title_exclude"]]
        self.skills = {k: re.compile(v, flags) for k, v in profile["skills"].items()}
        self.extras = {k: re.compile(v, flags) for k, v in profile.get("extra_keywords", {}).items()}
        self.domain = re.compile(profile["domain_pattern"], flags)
        # Experience asked for: "5-8 years", "5 to 8 yrs", "7+ years", "minimum 5 years", "at least 4 yrs".
        self.exp_range = re.compile(r"(\d{1,2})\s*(?:-|–|—|to)\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)\b", flags)
        self.exp_min = re.compile(r"(?:(?:minimum|min\.?|at least|over)\s*(?:of\s*)?(\d{1,2})\s*\+?\s*(?:years?|yrs?)\b)"
                                  r"|(?:(\d{1,2})\s*(?:\+|plus)\s*(?:years?|yrs?)\b)"
                                  r"|(?:(\d{1,2})\s*(?:years?|yrs?)\b(?=[^.\n]{0,40}experienc))", flags)

    def experience(self, title, text=""):
        """What experience the job asks for: {"min", "max" (or None), "label"}, or None if it doesn't say.
        The title wins (recruiter titles like "| 8-12 years"); otherwise mentions in the description that
        sit next to the word "experience" are used (the highest minimum; the highest upper bound)."""
        def scan(s, need_context):
            lows, highs, spans = [], [], []
            for m in self.exp_range.finditer(s):
                a, b = int(m.group(1)), int(m.group(2))
                ctx = s[max(0, m.start() - 40): m.end() + 60].lower()
                spans.append((m.start(), m.end()))
                if a <= b <= 25 and (not need_context or "experienc" in ctx):
                    lows.append(a); highs.append(b)
            for m in self.exp_min.finditer(s):
                if any(st <= m.start() < en for st, en in spans):
                    continue  # the "2 years" inside "0-2 years" is a range's upper end, not a minimum
                n = int(next(g for g in m.groups() if g))
                ctx = s[max(0, m.start() - 40): m.end() + 60].lower()
                if n <= 20 and (not need_context or "experienc" in ctx):
                    lows.append(n)
            return lows, highs
        lows, highs = scan(title or "", False)
        if not lows:
            lows, highs = scan(text or "", True)
        if not lows:
            return None
        lo, hi = max(lows), (max(highs) if highs else None)
        if hi is not None and hi < lo:
            hi = None
        return {"min": lo, "max": hi, "label": ("%d–%d yrs" % (lo, hi)) if hi is not None else ("%d+ yrs" % lo)}

    def experience_mismatch(self, exp):
        """Reason the experience doesn't fit my ~6 years, or "" if it fits (or isn't stated)."""
        if not exp:
            return ""
        mine = self.p.get("experience_years", 6)
        if exp["min"] > mine + self.p.get("exp_over_ok", 1):
            return "asks for %s (I have ~%d)" % (exp["label"], mine)
        if exp["max"] is not None and exp["max"] < mine - self.p.get("exp_under_ok", 2):
            return "asks for only %s (I have ~%d)" % (exp["label"], mine)
        return ""

    def title_ok(self, title):
        if not any(r.search(title) for r in self.include):
            return False, "title not in target family"
        for r in self.exclude:
            if r.search(title):
                return False, "title excluded (%s)" % r.pattern
        why = self.experience_mismatch(self.experience(title))
        if why:
            return False, "title " + why  # e.g. "Senior C++ Engineer | 8-12 years"
        return True, ""

    def too_senior(self, text, title=""):
        """Experience mismatch from the title or description (name kept for history)."""
        return self.experience_mismatch(self.experience(title, text))

    def score(self, job, text, region, today):
        p = self.p
        hay = job["title"] + "\n" + text
        skills = [k for k, r in self.skills.items() if r.search(hay)]
        job["skill_ratio"] = len(skills) / float(len(self.skills))
        job["skills_label"] = "skills %d/%d (%d%%)" % (len(skills), len(self.skills), round(100 * job["skill_ratio"]))
        score = min(len(skills), p["skill_points_cap"])
        reasons = list(skills)
        # Resume keywords: bonus points and chips, but not part of the 14-skill match %.
        job["extras"] = [k for k, r in self.extras.items() if r.search(hay)]
        score += min(len(job["extras"]), p.get("extra_points_cap", 0))
        dom = self.domain.search(hay)
        if dom:
            score += p["domain_points"]
            reasons.append("domain: " + dom.group(0).lower())
        loc = job["location"].lower()
        if region == "Remote" or any(c in loc for c in p["preferred_locations"]):
            score += p["preferred_location_points"]
        elif region == "United States" or "united states" in loc or re.search(r",\s*[A-Z]{2}\b", job["location"]):
            score += p["us_location_points"]
        try:
            if (today - date.fromisoformat(job["posted"])).days <= 1:
                score += p["recent_points"]
        except ValueError:
            pass
        return min(score, 10), reasons


# ---------- report ----------

def render(now, new, low, problems, footer):
    lines = ["## %s — %d new matches" % (now.strftime("%Y-%m-%d %H:%M IST"), len(new)), ""]
    if new:
        lines += ["### New matches"]
        for j in new:
            lines += [
                "- **%s** — %s (%s) · score %d/10 · %s · via %s" % (
                    j["title"], j["company"], j["location"], j["score"], j["skills_label"], j["source"]),
                "  %s%s" % (job_url(j),
                            " · posted %s" % j["posted_text"] if j.get("posted_text") else ""),
                "  Why it fits: %s" % (", ".join(j["reasons"]) or "title match"),
            ]
        lines.append("")
    if low:
        lines += ["### Below threshold"]
        for j in low:
            lines.append("- %s — %s (%s) · score %d/10 · %s · %s" % (
                j["title"], j["company"], j["location"], j["score"], j["skills_label"], job_url(j)))
        lines.append("")
    if problems:
        lines += ["### Problems"] + ["- " + p for p in problems] + [""]
    lines += ["<sub>%s</sub>" % footer, ""]
    return "\n".join(lines) + "\n"


def prepend_report(path, section):
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        text = "# Job matches\n\nNewest run first.\n"
    idx = text.find("\n## ")
    if idx == -1:
        text = text.rstrip("\n") + "\n\n" + section
    else:
        text = text[: idx + 1] + section + "\n" + text[idx + 1:]
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser()
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--dir", default=here, help="folder holding the data files")
    ap.add_argument("--companies", help="companies file (default: <dir>/companies.md)")
    ap.add_argument("--dry-run", action="store_true", help="print the report, write nothing")
    ap.add_argument("--max-requests", type=int, default=90)
    ap.add_argument("--delay", type=float, nargs=2, default=(4.0, 7.0), metavar=("MIN", "MAX"))
    ap.add_argument("--time-budget-min", type=float, default=7,
                    help="stop making LinkedIn requests after this many minutes")
    ap.add_argument("--feeds-budget-min", type=float, default=4,
                    help="time allowed for reading companies' careers-site feeds")
    ap.add_argument("--min-gap-hours", type=float, default=0,
                    help="exit without searching if the last real run was less than this long ago "
                         "(lets a backup schedule slot skip when the main slot already ran)")
    args = ap.parse_args()

    d = args.dir
    profile = load_json(os.path.join(d, "profile.json"), None)
    if profile is None:
        sys.exit("profile.json missing or invalid")
    manual_path = args.companies or os.path.join(d, "companies.md")
    auto_path = os.path.join(d, "companies_auto.md")
    auto_rows = read_companies(auto_path, include_inactive=True, auto=True)
    manual_names = {norm(c["name"]) for c in read_companies(manual_path, include_inactive=True)}
    auto_rows = [c for c in auto_rows if norm(c["name"]) not in manual_names]  # moved to companies.md
    companies = read_companies(manual_path) + [c for c in auto_rows if c["status"] == "active"]
    seen = load_json(os.path.join(d, "seen_jobs.json"), {})
    state = load_json(os.path.join(d, "state.json"), {})

    now = datetime.now(IST)
    today = now.date()
    out = os.environ.get("GITHUB_OUTPUT")

    # Backup schedule slot: if the main slot already ran recently, do nothing.
    if args.min_gap_hours and state.get("last_run_at"):
        gap_h = (now - datetime.fromisoformat(state["last_run_at"])).total_seconds() / 3600
        if gap_h < args.min_gap_hours:
            print("Last run was %.1f h ago (< %.1f h); nothing to do in this slot." % (gap_h, args.min_gap_hours))
            if out:
                with open(out, "a") as f:
                    f.write("skipped=true\n")
            return

    matcher = Matcher(profile)
    client = Client(args.max_requests, tuple(args.delay), int(args.time_budget_min * 60))
    problems, candidates = [], {}
    stop = None

    # Jobs found earlier whose LinkedIn description we couldn't read yet ("Estimated" on the site).
    # Kept in the retry queue as long as they're on the site (posted within max_posted_age_days), from
    # state.json and from jobs.json (so none are stranded), and read best-first further down.
    pending = {}
    queue_days = profile.get("max_posted_age_days", 15)
    site_pending = {jid: j for jid, j in load_json(os.path.join(d, "jobs.json"), {}).items()
                    if j.get("status") == "pending"}
    for jid, card in list(state.get("pending", {}).items()) + list(site_pending.items()):
        if jid in seen or jid in pending or not str(jid).isdigit():  # LinkedIn jobs only
            continue
        try:
            age = (now - datetime.fromisoformat(card["found_at"])).total_seconds()
        except (KeyError, ValueError):
            continue
        if age < queue_days * DAY_SECONDS and posted_age_days(card, today) <= queue_days:
            card.setdefault("posted", "")
            card.setdefault("source", "skill search")
            pending[jid] = card
    candidates.update(pending)

    # 0) Companies' own careers sites (complete lists, exact dates, not rate-limited like LinkedIn).
    # Each feed is read when it's >= 9 h since its last successful read (about 2-3 times a day), with a
    # look-back of 3-7 days; seen_jobs.json stops repeats. A company whose feed works this run (or
    # worked < 9 h ago) is left out of LinkedIn's company searches, freeing LinkedIn for skill searches.
    careers_jobs, feeds_ok, feed_notes = [], set(), []
    careers_last = state.get("careers_last", {})
    feed_http = careers.Http(time.time() + args.feeds_budget_min * 60, log)
    title_ok = lambda t: matcher.title_ok(t)[0]
    with_feed = sorted((c for c in companies if c["feed"]), key=lambda c: careers_last.get(c["name"], ""))
    for co in with_feed:
        prev = careers_last.get(co["name"])
        hours = (now - datetime.fromisoformat(prev)).total_seconds() / 3600 if prev else None
        if hours is not None and hours < 9:
            feeds_ok.add(co["name"])
            continue
        days = 3 if hours is None else int(min(7, max(3, hours / 24 + 1)))
        log("careers feed: %s (%s, last %d days)" % (co["name"], co["feed"], days))
        try:
            jobs = careers.fetch(feed_http, co["name"], co["feed"], days, title_ok,
                                 profile["search_keywords"] + co["keywords"])
        except careers.FeedError as e:
            problems.append("%s careers feed failed (%s); searched on LinkedIn instead." % (co["name"], e))
            continue
        for j in jobs:
            j.update(source="careers site", found_at=now.isoformat())
        careers_jobs.extend(jobs)
        careers_last[co["name"]] = now.isoformat()
        feeds_ok.add(co["name"])
        feed_notes.append("%s %d" % (co["name"], len(jobs)))
    state["careers_last"] = careers_last

    skill_searches = profile.get("skill_searches", [])
    if not companies and not skill_searches:
        problems.append("No active companies in companies.md and no skill_searches in profile.json.")

    # 1) search. Every (company or skill search, keyword, region) is one task. Each run takes the
    # ~1/4 of tasks that have waited longest since their last successful search (ties broken at
    # random), then runs them in random order. So every task comes round about every 4 runs
    # (4 x 5 h = 20 h, inside the 24 h posting window), and a task LinkedIn refused is first in
    # line next run, but not in the same position, so one company can't keep a run stuck.
    tasks = []
    for co in companies:
        if co["name"] in feeds_ok:
            continue  # covered by its own careers site
        for region, params in REGIONS:
            if co.get("auto") and region == "United States":
                continue  # auto-added companies: India + Remote only, to keep LinkedIn requests down
            for kw in profile["search_keywords"] + co["keywords"]:
                tasks.append((co, kw, region, params))
    for region, params in REGIONS:
        if region == "United States":
            continue  # skill searches: India + Remote only, to keep request volume down
        for kw in skill_searches:
            tasks.append((None, kw, region, params))

    def task_key(t):
        return "%s|%s|%s" % (t[0]["name"] if t[0] else "*skills*", t[1], t[2])

    last = state.get("last_searched", {})
    n = len(tasks)
    batch = -(-n // max(1, profile.get("rotation_runs", 4))) if n else 0  # ceil
    random.shuffle(tasks)                                    # random tie-break...
    tasks.sort(key=lambda t: last.get(task_key(t), ""))      # ...most overdue first (stable sort)
    todo = tasks[:batch]
    random.shuffle(todo)                                     # and a random order within the run
    done, skipped = [], []

    # LinkedIn's time budget starts now (not before the careers feeds), and searches may use at most
    # `search_time_share` of it, so the rest is left for reading descriptions (which is what scores jobs).
    client.deadline = time.time() + client.time_budget_s
    search_until = time.time() + client.time_budget_s * profile.get("search_time_share", 0.5)
    searches_cut = 0

    for t in todo:
        co, kw, region, params = t
        if time.time() > search_until:
            searches_cut = len(todo) - todo.index(t)  # these stay overdue and go first next run
            break
        label = co["name"] if co else "skill search '%s'" % kw
        # Look back to this slot's last successful search (+1 h overlap), never less than 24 h and
        # never more than 7 days: missed or refused runs are caught up instead of losing jobs.
        prev = last.get(task_key(t))
        since = (now - datetime.fromisoformat(prev)).total_seconds() + 3600 if prev else 0
        window = int(min(7 * DAY_SECONDS, max(DAY_SECONDS, since)))
        log("search: %s · '%s' · %s · last %.0f h" % (label, kw, region, window / 3600))
        q = {"keywords": kw if (co is None or co["id"]) else "%s %s" % (kw, co["name"]),
             "f_TPR": "r%d" % window, "sortBy": "DD", "start": "0"}  # newest first
        q.update(params)
        if co and co["id"]:
            q["f_C"] = co["id"]
        url = SEARCH_URL + "?" + urllib.parse.urlencode(q)
        try:
            cards = parse_cards(client.get(url))
        except Blocked:
            skipped.append("%s (%s)" % (label, region))  # stays overdue; tried again next run
            continue
        except GiveUp as e:
            stop = "Stopped searching: %s." % e
            break
        except Exception as e:  # network errors etc.
            problems.append("%s (%s, '%s'): %s" % (label, region, kw, e))
            continue
        done.append(t)
        last[task_key(t)] = now.isoformat()
        for c in cards:
            if co and not co["id"] and norm(co["name"]) not in norm(c["company"]):
                continue
            c["company"] = c["company"] or (co["name"] if co else "")
            c["region"] = region
            watched = co or any(norm(w["name"]) in norm(c["company"]) for w in companies)
            c["source"] = "watched company" if watched else "skill search"
            c["found_at"] = now.isoformat()
            candidates.setdefault(c["id"], c)
    searched = sorted({(t[0]["name"] if t[0] else "skill search") for t in done})
    if searches_cut:
        problems.append("%d searches left for next run so half of LinkedIn's time goes to reading descriptions." % searches_cut)
    if skipped:
        problems.append("LinkedIn refused %d searches (skipped, retried first next run): %s." % (
            len(skipped), ", ".join(skipped)))

    # 2) filter, fetch descriptions, score
    new, low = [], []
    postponed = {}
    dropped = []
    preferred = profile["preferred_locations"]
    seen_keys = {r["key"] for r in seen.values() if r.get("key")}

    def estimate(job):
        """Estimated score for a job whose description we couldn't read: the title + location score
        plus `estimate_bonus` (a description usually adds a couple of skills), capped at
        `estimate_cap` (7) — so an unread job can be Medium at most, never Strong."""
        rough, _ = matcher.score(dict(job), "", job["region"], today)
        return min(profile.get("estimate_cap", 7), rough + profile.get("estimate_bonus", 2))
    max_age = profile.get("max_posted_age_days", 15)

    def stale(job):
        """Posted more than `max_posted_age_days` ago (old or long-open listings): skip it."""
        return posted_age_days(job, today) > max_age

    def judge(job, text, excerpt, criteria):
        """Score one job whose description we have, and file it as strong / below / dropped."""
        record = {"first_seen": today.isoformat(), "company": job["company"], "title": job["title"],
                  "key": job_key(job)}
        exp = matcher.experience(job["title"], text)
        job["exp"] = exp["label"] if exp else ""
        senior = matcher.experience_mismatch(exp)
        listed = False
        if senior:
            record["dropped"] = senior
        else:
            job["score"], job["reasons"] = matcher.score(job, text, job["region"], today)
            record["score"] = job["score"]
            record["skill_ratio"] = round(job["skill_ratio"], 2)
            record["source"] = job["source"]
            job["excerpt"], job["criteria"] = excerpt, criteria
            # Tiers by score (every source): Strong 8-10 (and at least min_skills_strong of my core
            # skills), Medium 5-7, Below < 5. Every scored job is listed; the site shows the tier.
            n_skills = round(job["skill_ratio"] * len(matcher.skills))
            strong = (job["score"] >= profile.get("strong_min_score", 8) and
                      n_skills >= profile.get("min_skills_strong", 3))
            (new if strong else low).append(job)
            listed = True
        if not listed:
            dropped.append(job["id"])
        seen[job["id"]] = record
        seen_keys.add(record["key"])

    # 2a) careers-site jobs already come with their description: score them straight away.
    for job in careers_jobs:
        if job["id"] in seen or job_key(job) in seen_keys or stale(job):
            continue
        judge(job, job["description"], excerpt_of(job["description"]), {})

    # 2b) LinkedIn jobs: read each description (LinkedIn may refuse some; those wait for next run).
    def priority(job):
        # LinkedIn lets us read only some descriptions per run, so read the most promising first:
        # estimated score (title + location), +1 for a watched company, +1 for India / Remote /
        # a preferred city. Ties: newest posting first (sort below is stable).
        loc = job["location"].lower()
        bonus = (1 if job["source"] == "watched company" else 0) + \
                (1 if job["region"] in ("India", "Remote") or any(c in loc for c in preferred) else 0)
        return -(estimate(job) + bonus)

    ordered = sorted(candidates.values(), key=lambda j: j["posted"], reverse=True)  # newest first...
    ordered.sort(key=priority)  # ...within the same priority

    for job in ordered:
        if job["id"] in seen or stale(job):
            continue
        ok, _ = matcher.title_ok(job["title"])
        if not ok:
            continue
        if job_key(job) in seen_keys:
            continue  # same job already found (e.g. on the company's careers site)
        if stop:
            postponed[job["id"]] = job  # kept in state.json; read first next run
            continue
        try:
            raw = client.get(POSTING_URL.format(job["id"]))
        except Blocked:
            postponed[job["id"]] = job  # skip this one, carry on with the next job
            continue
        except GiveUp as e:
            stop = "Stopped reading job descriptions: %s." % e
            postponed[job["id"]] = job
            continue
        except Exception as e:
            problems.append("job %s description: %s (will retry next run)" % (job["id"], e))
            continue
        excerpt, criteria = extract_description(raw)
        judge(job, strip_tags(raw), excerpt, criteria)

    # Jobs whose description we couldn't read: shown on the site with an *estimated* score (title +
    # location, see estimate()), marked "Estimated", in the Medium or Below tier; read in a later run.
    unscored = []
    for job in postponed.values():
        est = estimate(job)
        job["score"], job["reasons"] = matcher.score(job, "", job["region"], today)
        job["score"] = est
        unscored.append(job)

    # 3) Grow the watch list: companies of strong matches that aren't watched yet.
    aw = profile.get("auto_watch", {})
    watch_notes = []
    every_name = [norm(c["name"]) for c in read_companies(manual_path, include_inactive=True) + auto_rows]

    def watched_name(company):
        n = norm(company)
        return next((w for w in every_name if w and (w in n or n in w)), None)

    last_match = state.get("company_last_match", {})
    for job in new:  # remember when each watched company last had a strong match
        w = watched_name(job["company"])
        if w:
            last_match[w] = today.isoformat()
    if aw.get("enabled"):
        exclude = re.compile(aw.get("exclude", "$^"), re.I)
        active_auto = sum(1 for c in auto_rows if c["status"] == "active")
        added_now = set()
        feed_http = careers.Http(time.time() + 120, log)  # own small budget for finding feeds
        # Weekly re-check of auto-added companies that had no careers feed (max 3 per run).
        detect_last = state.get("feed_detect_last", {})
        rechecked = 0
        for c in auto_rows:
            if c["status"] != "active" or c["feed"] or rechecked >= 3:
                continue
            prev = detect_last.get(c["name"])
            if prev and (today - date.fromisoformat(prev)).days < 7:
                continue
            rechecked += 1
            detect_last[c["name"]] = today.isoformat()
            try:
                c["feed"] = careers.detect_feed(feed_http, c["name"])
            except careers.FeedError:
                pass
            if c["feed"]:
                watch_notes.append("found careers feed for %s (%s)" % (c["name"], c["feed"]))
        state["feed_detect_last"] = detect_last
        for job in sorted(new, key=lambda j: -j["score"]):
            co_name = (job.get("company") or "").strip()
            cn = norm(co_name)
            if (not cn or len(cn) < 3 or watched_name(co_name) or cn in added_now or exclude.search(co_name)
                    or len(added_now) >= aw.get("max_new_per_run", 3) or active_auto >= aw.get("max_active", 40)):
                continue
            try:
                spec = careers.detect_feed(feed_http, co_name, job.get("company_slug", ""))
            except careers.FeedError:
                spec = ""  # out of feed time; LinkedIn for now
            auto_rows.append({"name": co_name, "id": "", "careers": "", "status": "active", "keywords": [],
                              "feed": spec, "added": today.isoformat(), "auto": True})
            detect_last[co_name] = today.isoformat()
            every_name.append(cn)
            added_now.add(cn)
            last_match[cn] = today.isoformat()
            active_auto += 1
            watch_notes.append("%s (%s)" % (co_name, spec or "LinkedIn, India + Remote"))
        # Pause auto-added companies that haven't had a strong match for a while.
        for c in auto_rows:
            if c["status"] != "active":
                continue
            since = last_match.get(norm(c["name"])) or c.get("added") or today.isoformat()
            try:
                idle = (today - date.fromisoformat(since)).days
            except ValueError:
                idle = 0
            if idle > aw.get("pause_after_days", 30):
                c["status"] = "paused"
                watch_notes.append("paused %s (no strong match in %d days)" % (c["name"], idle))
    state["company_last_match"] = last_match

    if stop:
        problems.append(stop)
    if postponed:
        problems.append("%d jobs still waiting for LinkedIn to send their description (shown on the website "
                        "with an Estimated score; read best-first on later runs)." % len(postponed))
    new.sort(key=lambda j: -j["score"])
    low.sort(key=lambda j: -j["score"])
    footer = "Searched %d of %d slots (%d picked this run): %s · LinkedIn requests: %d ok, %d refused" % (
        len(done), n, len(todo), ", ".join(searched) or "none", client.ok, client.blocked)
    if feed_notes:
        footer += " · Careers sites read (jobs in look-back): " + ", ".join(feed_notes)
    if watch_notes:
        footer += " · Watch list: " + "; ".join(
            ("added " + w) if not w.startswith(("paused", "found")) else w for w in watch_notes)
    if not args.dry_run:
        footer += " · " + notify_phone(new, today)
    report = render(now, new, low, problems, footer)

    if args.dry_run:
        print(report)
    else:
        save_json(os.path.join(d, "seen_jobs.json"), seen)
        state.pop("last_wide_search", None)
        state.pop("cursor", None)
        live = {task_key(t) for t in tasks}
        state["last_searched"] = {k: v for k, v in last.items() if k in live}
        state["pending"] = postponed
        state["last_run_at"] = now.isoformat()
        save_json(os.path.join(d, "state.json"), state)
        write_auto_companies(auto_path, auto_rows)  # always written, so the workflow's git add finds it
        prepend_report(os.path.join(d, "matches.md"), report)
        update_jobs_db(os.path.join(d, "jobs.json"), new, low, unscored, dropped, now,
                       profile.get("site_keep_days", 30), profile.get("max_posted_age_days", 15),
                       lambda t: matcher.title_ok(t)[0])
        print(report)

    if out:
        with open(out, "a") as f:
            f.write("new_matches=%d\nrun_time=%s\n" % (len(new), now.strftime("%Y-%m-%d %H:%M IST")))


if __name__ == "__main__":
    main()
