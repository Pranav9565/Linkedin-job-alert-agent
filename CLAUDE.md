# Job-Watch Agent

This repo checks LinkedIn jobs at a list of companies every 2 hours and records new openings that fit my profile in `matches.md` (I read it in the GitHub mobile app and get a notification for each commit).

**How it runs:** a GitHub Actions workflow (`.github/workflows/job-watch.yml`) runs `job_watch.py` on GitHub's servers every 2 hours, then commits `matches.md`, `seen_jobs.json` and `state.json`. No Claude account link, email, or token is involved. My Mac doesn't need to be on.

**This file is meant to keep improving.** When I give feedback on matches (in a Claude session here), Claude should:
1. Turn the feedback into a rule change in `profile.json` (titles, exclusions, skills, scoring, threshold) or a code change in `job_watch.py`.
2. Update the human-readable rules below to match.
3. Add a dated entry to the *Learnings log*.
4. Commit. I push from my terminal (`git push`).

---

## About me

- **Experience:** 4–6 years, software engineering. Target level: **Senior**.
- **Target titles:** Software Engineer, Senior Software Engineer, Backend Engineer, Platform Engineer, Systems Engineer, Senior Systems Engineer, Software Development Engineer, SDE II, SDE III, MTS, MTS 2, MTS 3 (Member of Technical Staff).
- **Core skills:** C++, Go, Python, Linux, REST APIs, Distributed Systems, High Availability (HA), Disaster Recovery, Networking, Network Security, Certificate Management, Active Directory, LDAP, Generative AI, Robot Framework.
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
- **Watched-company jobs:** score ≥ `min_score` (5) goes under **New matches**; lower scores go under **Below threshold** so I can tune.
- **Skill-search jobs (any company):** listed only if the description mentions at least `skill_match_ratio` (40%) of my 14 skills, i.e. 6+. Others are recorded in `seen_jobs.json` silently.
- Every listed job shows `skills x/14 (y%)` and whether it came "via watched company" or "via skill search".

## Searches

Two kinds, watched companies first so they get the request budget first:
1. **Watched companies** (`companies.md`): keywords from `profile.json` → `search_keywords` (`software engineer`, `systems engineer`) plus that company's extra keywords column. Region **India** every run; **United States** and **Remote (worldwide)** once per day (tracked in `state.json`).
2. **Skill searches** (`profile.json` → `skill_searches`, e.g. "software engineer C++ Linux", "backend engineer golang"): LinkedIn-wide, no company filter. **India** every run, **Remote** once per day, no US.

Descriptions are read in priority order: watched companies → preferred cities/remote → rest of India → elsewhere, newest first within each group.
- Uses LinkedIn's public guest endpoints (`/jobs-guest/jobs/api/seeMoreJobPostings/search` with `f_C=<company ID>`, past 24h; past week on the very first run) and `/jobs-guest/jobs/api/jobPosting/<id>` for descriptions.
- With no LinkedIn ID, it searches `<keyword> <company name>` and keeps only cards whose company name matches.
- Polite: 2–4 s random delay, max 60 requests per run (keeps runs at ~3–4 min, inside GitHub's free 2,000 min/month), stops on HTTP 429/999 and records it under Problems.
- **Not implemented yet:** fallback to company careers pages. Each careers site is different; if a company is often blocked or missing, we add a per-company scraper.

## Files

| File | Purpose |
|---|---|
| `companies.md` | Companies to watch. Columns: Company, LinkedIn ID, Careers page, Status (`paused` skips), Extra keywords. |
| `profile.json` | Machine-readable matching rules. Tune here. |
| `job_watch.py` | The checker (Python 3.9+, standard library only). `--dry-run` prints the report without writing. |
| `seen_jobs.json` | Job ID → first seen date, title, company, score or drop reason. Seen jobs are never reported again. |
| `state.json` | Date of the last daily US/Remote search. |
| `matches.md` | Report per run, newest first. |
| `.github/workflows/job-watch.yml` | The 2-hour schedule. Manual run: GitHub → Actions → "LinkedIn job watch" → Run workflow. |

## Hard rules

- No email or messages anywhere; output is this repo only. Never apply to jobs, message recruiters, follow companies, or sign in to LinkedIn.
- Never put passwords, tokens, or cookies in this repo, in this file, or in Claude's memory, even if I paste one in chat.
- Keep LinkedIn traffic low (delays, request cap, stop when blocked).
- Scheduled runs only change `seen_jobs.json`, `state.json` and `matches.md`.

## Learnings log

Newer entries override older rules above when they conflict.

- 2026-12-09: Agent created. Profile and rules from initial interview.
- 2026-12-09: Gmail connector not allowed on the work Claude account; alerts go to `matches.md` only.
- 2026-12-09: Connecting a personal GitHub to the work Claude account isn't allowed either, so Claude cloud schedules are out. Switched to a GitHub Actions + Python script.
- 2026-12-09: First test (Nutanix, Rubrik by name): parsing works. LinkedIn 429s show up after ~20 requests, so jobs whose description couldn't be fetched are postponed (not marked seen) rather than scored on title only. Level 5+ titles (MTS 5, Engineer V) excluded; level 4 kept as borderline.
- 2026-12-09: Watching Fortinet and SonicWall. Added LinkedIn-wide skill searches with a 40% skill-match rule (my idea: don't rely only on a company list). First test: strong Fortinet/SonicWall security roles scored 8–9/10 but matched only 4–5 of 14 skills (29–36%), so 40% may be too strict for skill-search jobs; revisit after a few days of results.
