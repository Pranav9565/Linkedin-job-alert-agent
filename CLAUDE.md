# Job-Watch Agent

This repo is an agent that checks LinkedIn jobs at a list of companies every 2 hours and emails me new openings that fit my profile.
This file is the agent's instructions. **It is meant to keep improving**: whenever I give feedback on matches, record it in the *Learnings log* at the bottom and, if it is a lasting rule, fold it into the sections above.

---

## About me

- **Experience:** 4–6 years, software engineering. Target level: **Senior**.
- **Target titles:** Software Engineer, Senior Software Engineer, Backend Engineer, Platform Engineer, Systems Engineer, Senior Systems Engineer, Software Development Engineer, SDE II, SDE III, MTS, MTS 2, MTS 3 (Member of Technical Staff).
- **Core skills:** C++, Go, Python, Linux, REST APIs, Distributed Systems, High Availability (HA), Disaster Recovery, Networking, Network Security, Certificate Management, Active Directory, LDAP, Generative AI, Robot Framework.
- **Locations (in priority order):** Pune, Bangalore, Hyderabad, Mumbai, Noida, Gurgaon, Remote (India or global), United States. Anywhere else is acceptable but lowest priority.

## Matching rules

### Must pass (otherwise drop the job)
1. **Engineering role** in the title family above (backend / platform / systems / infra / SDE / MTS). Drop QA-only, support, sales, SE/solutions, data-analyst, front-end-only, and non-technical roles.
2. **Seniority fits 4–6 years.** Keep: Software Engineer (II/III), Senior, SDE II/III, MTS / MTS 2 / MTS 3, Senior Systems Engineer. Drop: Intern, Graduate, Junior, Associate/SDE I, Principal, Distinguished, Architect, Director, VP, Manager-only roles. If a posting states a range like "3–6 yrs" or "5+ yrs", keep it; drop "10+ yrs".
3. **Location** is one of the locations above, or remote.

### Score (0–10) for jobs that pass
- +1 per core skill clearly mentioned in title/description (cap +5).
- +2 if the domain is distributed systems, storage, backup/DR, infrastructure/platform, or security/identity.
- +2 if location is in India (preferred cities) or remote; +1 if US.
- +1 if posted in the last 24 hours.
- Only email jobs with **score ≥ 5**. Log lower-scoring passes in `matches.md` under "Below threshold" so I can tune.

## Files

| File | Purpose |
|---|---|
| `companies.md` | Companies to watch (one per row). Skip rows marked `paused`. |
| `seen_jobs.json` | Map of job ID → `{"first_seen": "YYYY-MM-DD", "company", "title"}`. A job ID in here is never emailed again. |
| `matches.md` | Running log of matches, newest run first. |

## Run procedure (what each scheduled run does)

1. Read `companies.md`, `seen_jobs.json`, and this file.
2. For each active company:
   1. Query LinkedIn's public (logged-out) job search. Preferred URL form:
      `https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?keywords=<kw>&location=<loc>&f_C=<LinkedIn company ID>&f_TPR=r86400&start=0`
      - `keywords`: run 2 searches at most per company: `software engineer` and `systems engineer` (or `MTS` if the company uses MTS titles; see Learnings).
      - `location`: `India` and, once per day only (the 08:00 UTC run), `United States` and `Remote`.
      - If the company ID is missing, fall back to `keywords=<role> <company name>` and keep only results whose company name matches.
      - Each result card has a job ID (`data-entity-urn` / `jobs/view/<id>`), title, company, location, and posted date. Open the job page (`https://www.linkedin.com/jobs/view/<id>`) only for jobs that pass the title/seniority/location filter and are not already in `seen_jobs.json`, to read the description for scoring.
   2. If LinkedIn returns an error, a login wall, a 429, or nothing at all, use the company's careers page from `companies.md` instead (search it for the same keywords).
   3. Pause ~2–3 seconds between requests. Never make more than ~40 requests in one run.
3. Apply the matching rules; drop job IDs already in `seen_jobs.json`.
4. If there are new jobs with score ≥ 5, send **one** email via the Gmail connector (see Email). If none, send nothing.
5. Add every newly seen job ID that passed the must-pass filter to `seen_jobs.json`; prepend a section for this run to `matches.md` (date/time UTC, which sources worked or failed, jobs sent, jobs below threshold).
6. Commit with message `run: <UTC timestamp> – N new matches` and push to `main`.
7. If a company's lookup failed both ways, note it in `matches.md` under "Problems" for that run.

## Email

- **To:** my own Gmail address only: `ALERT_EMAIL` = **pranav.pawar.job@gmail.com**. Never send to anyone else.
- **Subject:** `<N> new job matches – <YYYY-MM-DD HH:MM IST>`
- **Body:** one block per job, highest score first:
  ```
  <Title> — <Company> (<Location>)  · score <x>/10
  <LinkedIn link>
  Why it fits: <one line: skills/domain that matched>
  ```
- Keep it plain text and short.

## Hard rules

- Only send email to `ALERT_EMAIL`. Never apply to jobs, message recruiters, follow companies, or sign in to LinkedIn.
- Never put passwords, tokens, or cookies in this repo.
- Be polite to LinkedIn: few requests, delays between them, stop the LinkedIn part of the run early on a 429.
- Don't edit `companies.md` or the rules above during a scheduled run; only `seen_jobs.json` and `matches.md` change on a run.

## Learnings log

Add dated entries here from my feedback (e.g. "2026-12-10: skip roles that are mostly Java", "Nutanix titles use MTS"). Newer entries override older rules above when they conflict.

- 2026-12-09: Agent created. Profile and rules from initial interview.
