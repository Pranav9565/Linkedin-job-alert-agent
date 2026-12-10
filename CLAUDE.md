# Job-Watch Agent

This repo checks LinkedIn every 5 hours for jobs **posted in the last 24 hours** that fit my profile, and records them in `matches.md` (I read it in the GitHub mobile app and get a notification for each commit). Five hours apart gives me time to check and apply between runs without seeing repeats.

**How it runs:** a GitHub Actions workflow (`.github/workflows/job-watch.yml`) runs `job_watch.py` on GitHub's servers every 5 hours (05:45, 10:45, 15:45, 20:45, 01:45 IST), then commits `matches.md`, `seen_jobs.json`, `state.json` and `jobs.json`, builds the site and deploys it. **Nothing depends on Claude or my laptop** — Claude is only for changing the agent. GitHub sometimes drops or delays scheduled runs, so each main slot has a **backup slot 90 min later** (07:15, 12:15, 17:15, 22:15, 03:15 IST); a scheduled run exits in seconds if a real run happened < 3 h ago (`--min-gap-hours 3`, `state.json` → `last_run_at`). Manual "Run workflow" always does a real run. **GitHub's own schedule turned out not to fire for this repo**, so the real trigger is a **Cloudflare Worker cron** (`worker.js`, `wrangler.jsonc` → `triggers.crons`, same 5 slots): it calls GitHub's workflow-dispatch API with `gate=true` (so it also respects the 3-hour rule). It needs a Worker secret `GITHUB_TOKEN` (fine-grained token, this repo only, Actions: Read and write). The GitHub `schedule:` stays as a backup.

**Why:** finding jobs that fit my profile by hand takes too much time. **Done means:** relevant new jobs show up on my private website, I click a title, land on LinkedIn, and apply.

**Website ("Job Radar"):** after each run the workflow builds `site/index.html` from `jobs.json` (`build_site.py`) and deploys it as a static-files **Cloudflare Worker** (`wrangler.jsonc`, `wrangler deploy`) at `https://job-radar-9565.pranav-pawar-job.workers.dev`. Cloudflare Access (Worker → Settings → Domains & Routes → workers.dev → Cloudflare Access) restricts it to my Gmail. The API token needs **Account → Workers Scripts → Edit**. The page has a gradient header (last update + next refresh in IST), summary tiles (strong matches, posted today, companies, applied), tabs (Strong / Below threshold / All), search and filters (company, location, posted within), and jobs **grouped by posting date ("Today", "Yesterday", "3 December"), newest posting first**. Each card: company badge, title linking to LinkedIn, score ring, "Posted 3 December", location, found-ago, skill-match bar and chips, expandable description, "Apply on LinkedIn", "Applied" / "Not interested" (saved in that browser only). Works in light/dark mode and on phones; opens from any device after the Cloudflare email-code login. Deploy is skipped until the `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` repo secrets exist.

**This file is meant to keep improving.** When I give feedback on matches (in a Claude session here), Claude should:
1. Turn the feedback into a rule change in `profile.json` (titles, exclusions, skills, scoring, threshold) or a code change in `job_watch.py`.
2. Update the human-readable rules below to match.
3. Add a dated entry to the *Learnings log*.
4. Commit. I push from my terminal (`git push`).

---

## About me

- **Experience:** ~6 years, software engineering. Target level: **Senior** (SDE II/III, MTS 2/3, Senior SWE). **Education:** NIT Warangal, B.Tech CSE.
- **Job search approach:** for each good match I ask 5–7 senior employees of that company for a referral (NIT Warangal alumni first), with a short LinkedIn note. I have LinkedIn Premium, so personalised notes aren't a constraint. The website's "Get a referral" panel prepares this; I send the invites myself (no LinkedIn automation — it risks my account).
- **Referral note** (in `profile.json` → `referral`; placeholders `{name}`, `{role}`, `{company}`, `{job_id}`, `{url}`): "Hi {name}, I'm an NIT Warangal CSE grad with 6 yrs in C++, Go & distributed systems. I saw the {role} role at {company} (job {job_id}) and would be grateful for a referral. Happy to share my resume. Thanks!" — kept under LinkedIn's 300-character invite limit.
- **Target titles:** Software Engineer, Senior Software Engineer, Backend Engineer, Platform Engineer, Systems Engineer, Senior Systems Engineer, Software Development Engineer, SDE II, SDE III, MTS, MTS 2, MTS 3 (Member of Technical Staff).
- **Core skills:** C++, Go, Python, Linux, REST APIs, Distributed Systems, High Availability (HA), Disaster Recovery, Networking, Network Security, Certificate Management, Active Directory, LDAP, Generative AI, Robot Framework.
- **From my resume** (bonus keywords, `profile.json` → `extra_keywords`; +1 each up to +2, not part of the 14-skill %): identity & access (RBAC/IAM/SSO/Smart Card), security hardening (STIG/CRB/FIPS/SSRF), object storage / AWS S3, backup & data protection (NetBackup), GTest/GMock/Pytest, NGINX, Swagger/OpenAPI, Jenkins CI, Shell, appliances/systems programming. Work history: Veritas/Cohesity NetBackup Flex Appliance (Oct 2022–now: AD/LDAP auth, cert-management & NAC REST APIs, DR/HA notification service, STIG hardening); Seagate CORTX object storage (2020–22: S3 multipart/copy-object, delayed delete); Keywordio (2020). Codechef Codex 19.0 global rank 117. The resume file itself (with contact details) is not stored in this repo.
- **Locations (in priority order):** Pune, Bangalore, Hyderabad, Mumbai, Noida, Gurgaon, Remote, United States. Anywhere else is acceptable but scores lower.

## Matching rules (implemented in `profile.json` + `job_watch.py`)

### Must pass (otherwise the job is ignored)
1. **Title** matches the target family (`title_include`) and none of `title_exclude`: no intern/junior/associate/SDE I, no level 5+ (MTS 5, Engineer 5/V), no principal/staff/architect/lead/manager/director, no QA/SDET, front-end/mobile, sales/solutions/support, hardware/verification.
2. **Not too senior:** if the description asks for more than `max_min_years` (8) years of experience, drop it.

### Score (0–10)
- +1 per core skill found in the title/description (cap +5).
- +2 if the domain is distributed systems, storage, backup/DR, infrastructure/platform, security/identity, cloud.
- +2 if the location is a preferred city or remote; +1 if US.
- +1 if posted in the last day.
- **Watched-company jobs:** score ≥ `min_score` (5) **and** at least `min_skills_strong` (3) of my skills goes under **New matches**; otherwise **Below threshold** so I can tune.
- **Skill-search jobs (any company):** strong match if the description mentions at least `skill_match_ratio` (40%) of my 14 skills, i.e. 6+, **or** it scores ≥ `strong_score` (7) with ≥ `strong_score_min_skills` (4) skills; "below threshold" at `skill_below_ratio` (25%–40%); anything lower is recorded in `seen_jobs.json` silently.
- Every listed job shows `skills x/14 (y%)` and whether it came "via watched company" or "via skill search".

## Searches

**Look-back window (catch-up):** each search asks for jobs posted since that slot's last successful search + 1 h overlap, at least 24 h and at most 7 days (`f_TPR=r<seconds>`, newest first). Normally that's ~24 h; after missed or refused runs it widens automatically so missed jobs are still found. Three sources:
0. **Companies' own careers sites** (`careers.py`, `Careers feed` column in `companies.md`): Workday (NVIDIA, Salesforce, Adobe, Marvell), Greenhouse (Rubrik, Pure Storage) and amazon.jobs (Amazon). Every opening, exact posting date, full description, direct apply link, no rate limit. India / US / Remote only. Each feed is read when ≥ 9 h since its last successful read (~2–3×/day) with a 3–7 day look-back, inside a 4-minute budget (`--feeds-budget-min`). Companies with a working feed are **not** searched on LinkedIn (frees LinkedIn's limited requests for skill searches); if a feed fails, that company goes back to LinkedIn for that run. Jobs show as "Careers site" with "Apply on careers site". Same opening found on LinkedIn too → shown once (key: company + title + first city). Not yet on a feed: Dell, NetApp, Autodesk (Workday site names not found), Microsoft (API blocked by the office network's TLS inspection when tested — try from GitHub), Google, JPMorgan (Oracle), others — they stay on LinkedIn.
1. **Watched companies** (`companies.md`, 22 companies): `search_keywords` (`software engineer`) plus the company's extra keywords, in **India**, **United States** and **Remote (worldwide)**.
2. **Skill searches** (`profile.json` → `skill_searches`: "C++ engineer", "senior C++ engineer", "senior software engineer", "hiring C++ engineer", "hiring senior software engineer" (these also catch recruitment-consultancy posts like "Hiring for C++ Engineer | 5-8 yrs"), "C++ developer", "software engineer C++ Linux", "golang developer", "backend engineer golang", "software engineer distributed systems", "systems engineer network security", "software engineer python REST API", "software engineer storage backup disaster recovery"): LinkedIn-wide, no company filter, **India** and **Remote**. A job found this way at a watched company is labelled "watched company".

**Rotation (random, skip-on-block):** each (company or skill search, keyword, region) is one slot, 98 in total. Each run picks the ¼ of slots (`rotation_runs` = 4) that have waited longest since their last *successful* search (`state.json` → `last_searched`, ties broken at random) and runs them in **random order**. If LinkedIn refuses a search (429/999), that slot is skipped, the script cools off 8–15 s and **keeps going** with the next one — refusals never end a run; the skipped slot stays most-overdue, so it's first in line next run, at a different position (and its look-back window covers the gap). A run stops making requests only when its **8-minute search time** (`--time-budget-min`) or 90-request cap is used up. Every slot comes round about every 20 h. The report footer shows which companies were covered and how many requests were ok vs refused.

**Pending jobs:** if LinkedIn refuses a job's description, the job is saved in `state.json` → `pending` and read first next run (dropped from the queue after 3 days). Meanwhile it's shown on the website under **"Not yet scored"** with a title + location score; when a later run reads it, it moves to Strong/Below, or disappears if it turns out not to fit.

Descriptions are read in priority order: pending → watched companies → preferred cities/remote → rest of India → elsewhere, newest first within each group.

**Known gap:** each search reads only LinkedIn's first page (10 results). Very large companies (Amazon, Microsoft, Google) can post more than 10 matching jobs in a day per region; if they seem under-covered, add a LinkedIn ID or a narrower extra keyword for them.
- Uses LinkedIn's public guest endpoints (`/jobs-guest/jobs/api/seeMoreJobPostings/search`, with `f_C=<company ID>` when known) and `/jobs-guest/jobs/api/jobPosting/<id>` for descriptions.
- With no LinkedIn ID, it searches `<keyword> <company name>` and keeps only cards whose company name matches.
- Pacing: 4–7 s random delay between LinkedIn requests; 7 min LinkedIn time + up to 4 min careers feeds per run. GitHub minutes budget (private repo, 2,000 free/month): ~5 real runs/day × ~10 min avg (feeds only run on ~half the runs) ≈ 1,500 + ~5 backup checks/day × 1 min ≈ 150. Don't add more schedule slots or raise the time budget without redoing this sum.
- **Not implemented yet:** fallback to company careers pages. Each careers site is different; if a company is often blocked or missing, we add a per-company scraper.

## Growing the watch list (automatic)

After scoring, each run adds the company of a **strong match** to `companies_auto.md` if it isn't already watched (name match either way, e.g. "Amazon Web Services (AWS)" counts as Amazon), isn't a recruiter / consultancy (`auto_watch.exclude` pattern, e.g. Talentgigs, Innova ESI, Dexian) and isn't marked `never`. Limits: `max_new_per_run` (3) new companies per run, `max_active` (40) active auto companies. For each new company it tries a careers feed — Greenhouse (board name must match the company), Lever or Ashby (board token must equal the company name / LinkedIn slug) — and re-checks companies without a feed weekly. With a feed it's read from its careers site; without one it's searched on LinkedIn in **India + Remote only**. A company with no strong match for `pause_after_days` (30) days is set to `paused`. The report footer lists additions / pauses ("Watch list: …").

## Files

| File | Purpose |
|---|---|
| `companies.md` | Companies to watch. Columns: Company, LinkedIn ID, Careers page, Status (`paused` skips), Extra keywords. |
| `profile.json` | Machine-readable matching rules. Tune here. |
| `job_watch.py` | The checker (Python 3.9+, standard library only). `--dry-run` prints the report without writing. |
| `seen_jobs.json` | Job ID → first seen date, title, company, score or drop reason. Seen jobs are never reported again. |
| `state.json` | Rotation cursor and pending jobs (see Searches). |
| `matches.md` | Report per run, newest first. |
| `jobs.json` | Every listed job (link, details, description excerpt, LinkedIn criteria), posted within `max_posted_age_days` (15) and found within `site_keep_days` (30). Feeds the website. |
| `build_site.py` | Builds `site/index.html` (self-contained page, data embedded). `site/` is a build output, not committed. |
| `wrangler.jsonc` | Cloudflare Worker config: name, `site/` as static assets, workers.dev on, cron triggers. |
| `worker.js` | The Worker: serves the site, and on each cron asks GitHub to start the job search. |
| `.github/workflows/deploy-site.yml` | "Deploy website only": rebuilds the site from `jobs.json` and deploys it, no LinkedIn search (manual). |
| `.github/workflows/job-watch.yml` | The 5-hour schedule. Manual run: GitHub → Actions → "LinkedIn job watch" → Run workflow. |

## Hard rules

- No email or messages anywhere; output is this repo only. Never apply to jobs, message recruiters, follow companies, or sign in to LinkedIn.
- Never put passwords, tokens, or cookies in this repo, in this file, or in Claude's memory, even if I paste one in chat.
- Keep LinkedIn traffic low (delays, request cap, stop when blocked).
- Scheduled runs only change `seen_jobs.json`, `state.json`, `matches.md`, `jobs.json` and `companies_auto.md` — never `companies.md`, `profile.json` or code.

## Learnings log

Newer entries override older rules above when they conflict.

- 2026-12-09: Agent created. Profile and rules from initial interview.
- 2026-12-09: Gmail connector not allowed on the work Claude account; alerts go to `matches.md` only.
- 2026-12-09: Connecting a personal GitHub to the work Claude account isn't allowed either, so Claude cloud schedules are out. Switched to a GitHub Actions + Python script.
- 2026-12-09: First test (Nutanix, Rubrik by name): parsing works. LinkedIn 429s show up after ~20 requests, so jobs whose description couldn't be fetched are postponed (not marked seen) rather than scored on title only. Level 5+ titles (MTS 5, Engineer V) excluded; level 4 kept as borderline.
- 2026-12-09: Watching Fortinet and SonicWall. Added LinkedIn-wide skill searches with a 40% skill-match rule (my idea: don't rely only on a company list). First test: strong Fortinet/SonicWall security roles scored 8–9/10 but matched only 4–5 of 14 skills (29–36%), so 40% may be too strict for skill-search jobs; revisit after a few days of results.
- 2026-12-09: Watching 22 companies (Nutanix, Rubrik, NetApp, Commvault, Pure Storage, NVIDIA, Maersk, JPMorgan, Autodesk, EPAM Systems, SentinelOne, Salesforce, Amazon, Microsoft, Adobe, Fortinet, SonicWall, Dell, DDN, Marvell, FlexTrade, Google). I only want jobs posted in the last 24 h, checked every 5 h (not 2 h) so I can apply between runs without repeats. Added the search rotation and pending queue to stay under LinkedIn's limits; per-company keyword cut to "software engineer" only. Wrote "Marvel" → assumed Marvell Technology.
- 2026-12-09: First GitHub Actions runs hit LinkedIn's rate limit (GitHub runners share datacenter IPs, which LinkedIn throttles harder than home connections). Slowed to 5–9 s between requests, cap 45 requests/run, 60–90 s cool-off + one retry on 429, workflow timeout 25 min. If it still happens often, next steps: fewer regions per company (drop US), or fewer skill searches.
- 2026-12-09: Added the private job website (Cloudflare Pages + Access, only my Gmail). Cards show summary + expandable excerpt; both strong and below-threshold jobs; kept 30 days. Skill-search jobs at 25–40% skill match now go to "below threshold" instead of being hidden.
- 2026-12-09: Website redesigned (premium look, dates as "3 December", grouped by posting date, newest first). Searches now run in random order and a refused search is skipped instead of ending the run; stop only after 3 refusals in a row. Added "C++ developer", "golang developer" and storage/DR skill searches. Excluded "Engr I"/"Developer 1" entry-level titles. Open question: the 23:13 run was refused on its very first request from GitHub, so if reports keep showing "0 ok", switch the data source (company careers APIs) or where it runs.
- 2026-12-09: First run with skip-on-block from GitHub: ~28 of 38 LinkedIn requests worked; 429s come back instantly and interleave with successes. Cut the cool-off from 30–45 s to 10–20 s (the run took ~11 min, mostly cool-offs).
- 2026-12-09: First real results (11 matches, mostly Microsoft). Tuning: watched-company strong matches now also need ≥ `min_skills_strong` (3) of my skills (a Dell "IT" role scored 6 with 1 skill); excluded US security-clearance roles (CTJ, Poly/polygraph, clearance, TS/SCI, Secret) — assumed I can't hold a US clearance; revert if wrong.
- 2026-12-10: `wrangler pages project create` failed with Cloudflare error 8000000 on my new account, and the dashboard now steers to Workers. Switched the site to a static-assets Worker (`wrangler.jsonc`, wrangler 4.20.0), URL on my `pranav-pawar-job.workers.dev` subdomain.
- 2026-12-10: 07:56 run: only 15 of 30 LinkedIn requests worked, so 54 title-matching jobs were stuck unread and the site showed just 12. Now unread jobs appear on the site as "Not yet scored"; runs tolerate 5 refusals in a row (was 3); skill-search jobs also count as strong at score ≥ 7 with ≥ 4 skills (Hitachi Vantara C++ in Pune was 10/10 but hidden as 36% < 40%). Backfilled jobs.json once by hand with these rules.
- 2026-12-10: Made it independent of missed schedules: backup schedule slot 90 min after each main slot (skips if a run happened < 3 h ago); each search's look-back widens to cover the time since its last successful search (24 h min, 7 days max), so missed runs don't lose jobs. LinkedIn 429s no longer end a run (only the 8-min search time / 90-request cap do). Added "C++ engineer", "senior C++ engineer", "senior software engineer", "hiring C++ engineer", "hiring senior software engineer" skill searches, and title patterns like "C++ Engineer" / "Engineer - C++ / Linux" (recruiter posts included). Pending queue kept 3 days.
- 2026-12-10: Experience updated to ~6 years; NIT Warangal CSE. Read my resume: added its technologies as bonus `extra_keywords` (identity/access, STIG/FIPS hardening, S3/object storage, backup, GTest/Pytest, NGINX, Swagger, Jenkins, Shell, appliances) and 2 skill searches (identity access management, object storage S3). Added the website's **"Get a referral"** panel per job: (1) LinkedIn People searches for the company (NIT Warangal alumni first, senior engineers in the job's city, engineering managers) using the company page slug from search results, (2) my connection note pre-filled (≤ 300 chars, name box, copy) + a follow-up message for after they accept, (3) a tracker of who I asked with status (sent/accepted/replied/referred/no response) and a follow-up reminder after 5 days; "Referrals asked" tile; export/import of the tracker to move it between devices. Deliberately no LinkedIn automation (ToS / account risk); I send each invite myself. I have LinkedIn Premium.
- 2026-12-10: Referral plan is **10 people per job**: NIT Warangal alumni (up to 7), senior engineers to make 7, plus 3 recruiters / hiring managers. Added a "Recruiters & hiring managers" People search and a recruiter version of the note (asks to be considered rather than referred). I asked for the website to fetch names and send invites itself; not built, because the site can't see LinkedIn's logged-in People results and sending from a server would need my LinkedIn session (ban + leak risk). Fetching names and filling invites can instead be done in a Claude session with Claude in Chrome (my own logged-in browser), ~10 people per job, with me approving each send.
- 2026-12-10: Decided to keep strong matches from outside India/Remote (US, UK, Singapore…) under Strong, not demote them; location only affects the score.
- 2026-12-10: Added careers-site feeds (`careers.py`): Workday (NVIDIA, Salesforce, Adobe, Marvell), Greenhouse (Rubrik, Pure Storage), amazon.jobs. First test: 71 jobs from feeds in a 3-day look-back (Amazon 46, NVIDIA 13, Salesforce 11, Pure Storage 1), e.g. Pure Storage MTS – Portworx (Bangalore) 10/10. Feed companies dropped from LinkedIn company searches. LinkedIn time budget 8 → 7 min to make room.
- 2026-12-10: Freshness rule for every source: only jobs **posted within `max_posted_age_days` (15)** are scored, kept in `jobs.json` and shown on the site (also enforced in `build_site.py`, so "Deploy website only" never shows stale ones). Careers sites keep long-open listings for months; those never appear. Site filter gained "Posted in last 15 days".
- 2026-12-10: Watch list now grows by itself (`companies_auto.md`) from strong matches, with careers-feed detection (Greenhouse / Lever / Ashby readers added to careers.py) and guardrails (no recruiters, 3/run, 40 active, auto-pause after 30 idle days). Seeded from existing strong matches: Datadog (Greenhouse), Cloudflare (Greenhouse), Hitachi Vantara, ICE, Tardis Group (LinkedIn) — Tardis Group may be a recruiter; set `never` if so.
- 2026-12-10: 11:20 run (first with feeds from GitHub): 13 new matches, 12 from careers sites (Pure Storage MTS Portworx Bangalore, Salesforce SMTS Hyderabad, Amazon SDE II Bengaluru…). NVIDIA, Adobe and Marvell Workday feeds got HTTP 429 from GitHub (fell back to LinkedIn as designed). Fix: Workday requests paced 1.2–2.2 s apart, and on 429/503 the reader waits 12–22 s and retries up to twice.
- 2026-12-10: Confirmed GitHub never ran a scheduled run for this repo (all results came from manual runs). Added a Cloudflare Worker cron (`worker.js`) that starts the workflow via the GitHub API every 5 hours with gate=true; needs the `GITHUB_TOKEN` Worker secret.
