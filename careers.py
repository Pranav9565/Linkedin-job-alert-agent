"""Readers for companies' own careers-site job feeds (public, no login, not rate-limited like LinkedIn).

Each reader returns jobs shaped like LinkedIn cards plus a description:
  {"id", "title", "company", "location", "region", "posted" (YYYY-MM-DD), "url", "description"}
Only India / United States / Remote jobs are returned, posted within `days` days.

Feed spec strings (the "Careers feed" column of companies.md):
  workday <tenant> <wdN> <site>   e.g. "workday nvidia 5 NVIDIAExternalCareerSite"
  greenhouse <board token>        e.g. "greenhouse rubrik"
  amazon                          amazon.jobs
"""
import html
import json
import random
import re
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
COUNTRY_NAMES = {"India": "India", "United States of America": "United States", "United States": "United States"}
INDIA_CITIES = ("bengaluru", "bangalore", "pune", "hyderabad", "mumbai", "noida", "gurgaon", "gurugram",
                "chennai", "delhi", "kolkata", "ahmedabad", "india")
US_STATES = ("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY "
             "NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC").split()


class FeedError(Exception):
    pass


class Http:
    """Small polite JSON client for careers feeds, with a shared time budget."""

    def __init__(self, deadline, log):
        self.deadline = deadline
        self.log = log
        self.count = 0

    def json(self, url, body=None):
        if time.time() > self.deadline:
            raise FeedError("careers-feed time budget used up")
        if self.count:
            time.sleep(random.uniform(0.3, 0.8))
        self.count += 1
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode()
        req = urllib.request.Request(url, data=data, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            raise FeedError("HTTP %d from %s" % (e.code, urllib.parse.urlparse(url).netloc))
        except (urllib.error.URLError, ValueError, TimeoutError) as e:
            raise FeedError("%s from %s" % (str(e)[:80], urllib.parse.urlparse(url).netloc))


def text_of(fragment):
    s = html.unescape(fragment or "")  # Greenhouse double-escapes its HTML
    s = re.sub(r"<(script|style)\b.*?</\1>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>|</p>|</li>|</h\d>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return "\n".join(" ".join(line.split()) for line in s.splitlines() if line.strip())


def region_of(location):
    """India / United States / Remote, or None for anywhere else."""
    loc = location or ""
    low = loc.lower()
    if any(c in low for c in INDIA_CITIES):
        return "India"
    if "remote" in low and not re.search(r"\b(uk|united kingdom|germany|france|canada|japan|europe|emea|apac)\b", low):
        return "Remote"
    if ("united states" in low or re.search(r"\b(usa|us)\b", low) or
            any(re.search(r"(,|\b)\s*%s\b" % s, loc) for s in US_STATES)):
        return "United States"
    return None


# ---------- Workday ----------

def _workday_days(posted_on):
    s = (posted_on or "").lower()
    if "today" in s:
        return 0
    if "yesterday" in s:
        return 1
    m = re.search(r"(\d+)\+?\s*days", s)
    if m:
        return int(m.group(1)) + (1 if "+" in s else 0)
    return 999


def workday(http, company, tenant, wd, site, keywords, days, title_ok, max_pages=12):
    base = "https://%s.wd%s.myworkdayjobs.com/wday/cxs/%s/%s" % (tenant, wd, tenant, site)
    first = http.json(base + "/jobs", {"appliedFacets": {}, "limit": 1, "offset": 0, "searchText": keywords[0]})
    # Country filter: Workday nests it, e.g. locationMainGroup -> locationHierarchy1 -> "India".
    facet_param, ids = None, []
    for f in first.get("facets", []):
        for v in f.get("values", []):
            for s in v.get("values", []) or []:
                if s.get("descriptor") in COUNTRY_NAMES and v.get("facetParameter"):
                    facet_param = v["facetParameter"]
                    ids.append(s["id"])
            if v.get("descriptor") in COUNTRY_NAMES and f.get("facetParameter") and "id" in v:
                facet_param = facet_param or f["facetParameter"]
                ids.append(v["id"])
    applied = {facet_param: sorted(set(ids))} if facet_param and ids else {}

    found = {}
    for kw in keywords:
        total = None  # Workday reports the total only on the first page
        for page in range(max_pages):
            res = http.json(base + "/jobs", {"appliedFacets": applied, "limit": 20, "offset": page * 20, "searchText": kw})
            if total is None:
                total = res.get("total", 0)
            posts = res.get("jobPostings", [])
            for p in posts:
                if _workday_days(p.get("postedOn")) > days or not title_ok(p.get("title", "")):
                    continue
                found.setdefault(p["externalPath"], p)
            if len(posts) < 20 or (page + 1) * 20 >= total:
                break

    jobs = []
    for path, p in found.items():
        info = http.json(base + path).get("jobPostingInfo", {})
        locs = [info.get("location", "")] + list(info.get("additionalLocations") or [])
        country = COUNTRY_NAMES.get((info.get("country") or {}).get("descriptor", ""))
        region = country or region_of(" ".join(locs))
        if region is None:
            continue
        jobs.append({
            "id": "wd-%s-%s" % (tenant, info.get("jobReqId") or path.rsplit("_", 1)[-1]),
            "title": info.get("title") or p.get("title", ""),
            "company": company,
            "location": "; ".join(l for l in locs if l) or p.get("locationsText", ""),
            "region": region,
            "posted": info.get("startDate") or (date.today() - timedelta(days=_workday_days(p.get("postedOn")))).isoformat(),
            "url": info.get("externalUrl") or ("https://%s.wd%s.myworkdayjobs.com/%s%s" % (tenant, wd, site, path)),
            "description": text_of(info.get("jobDescription", "")),
        })
    return jobs


# ---------- Greenhouse ----------

def greenhouse(http, company, token, days, title_ok):
    res = http.json("https://boards-api.greenhouse.io/v1/boards/%s/jobs?content=true" % urllib.parse.quote(token))
    cutoff = datetime.now().astimezone() - timedelta(days=days)
    jobs = []
    for j in res.get("jobs", []):
        published = j.get("first_published") or j.get("updated_at") or ""
        try:
            when = datetime.fromisoformat(published)
        except ValueError:
            continue
        if when < cutoff or not title_ok(j.get("title", "")):
            continue
        loc = (j.get("location") or {}).get("name", "")
        region = region_of(loc)
        if region is None:
            continue
        jobs.append({
            "id": "gh-%s-%s" % (token, j["id"]),
            "title": j.get("title", ""),
            "company": company,
            "location": loc,
            "region": region,
            "posted": when.date().isoformat(),
            "url": j.get("absolute_url", ""),
            "description": text_of(j.get("content", "")),
        })
    return jobs


# ---------- Amazon ----------

def amazon(http, company, keywords, days, title_ok, max_pages=5):
    cutoff = date.today() - timedelta(days=days)
    jobs, seen = [], set()
    for country, region in (("IND", "India"), ("USA", "United States")):
        for kw in keywords:
            for page in range(max_pages):
                q = urllib.parse.urlencode([("base_query", kw), ("normalized_country_code[]", country),
                                            ("offset", page * 100), ("result_limit", 100), ("sort", "recent")])
                res = http.json("https://www.amazon.jobs/en/search.json?" + q)
                older = False
                for j in res.get("jobs", []):
                    try:
                        posted = datetime.strptime(" ".join(j.get("posted_date", "").split()), "%B %d, %Y").date()
                    except ValueError:
                        continue
                    if posted < cutoff:
                        older = True
                        continue
                    jid = j.get("id_icims") or j.get("id")
                    if jid in seen or not title_ok(j.get("title", "")):
                        continue
                    seen.add(jid)
                    desc = "\n".join(text_of(j.get(k, "")) for k in
                                     ("description", "basic_qualifications", "preferred_qualifications"))
                    jobs.append({
                        "id": "amzn-%s" % jid,
                        "title": j.get("title", ""),
                        "company": company,
                        "location": j.get("location", ""),
                        "region": region,
                        "posted": posted.isoformat(),
                        "url": "https://www.amazon.jobs" + j.get("job_path", ""),
                        "description": desc,
                    })
                if older or len(res.get("jobs", [])) < 100:
                    break  # results are newest first, so everything after is older
    return jobs


def fetch(http, company, spec, days, title_ok, keywords):
    """Run the reader named by a companies.md feed spec."""
    parts = spec.split()
    kind = parts[0].lower() if parts else ""
    if kind == "workday" and len(parts) == 4:
        return workday(http, company, parts[1], parts[2], parts[3], keywords, days, title_ok)
    if kind == "greenhouse" and len(parts) == 2:
        return greenhouse(http, company, parts[1], days, title_ok)
    if kind == "amazon":
        return amazon(http, company, keywords, days, title_ok)
    raise FeedError("unknown careers feed spec %r" % spec)
