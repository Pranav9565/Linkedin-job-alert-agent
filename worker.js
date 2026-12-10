// Cloudflare Worker for Job Radar.
// - fetch: serves the static site (site/, built by build_site.py) — unchanged behaviour.
// - scheduled: every 5 hours (cron in wrangler.jsonc) asks GitHub to start the job-search workflow,
//   because GitHub's own `schedule:` trigger doesn't fire reliably for this repo.
//   Needs a Worker secret GITHUB_TOKEN: a fine-grained token for this repo only, with
//   "Actions: Read and write". The run passes gate=true, so it does nothing if a run happened
//   in the last 3 hours (no double runs if GitHub's schedule also fires).

const REPO = "Pranav9565/Linkedin-job-alert-agent";
const WORKFLOW = "job-watch.yml";

export default {
  async fetch(request, env) {
    return env.ASSETS.fetch(request);
  },

  async scheduled(event, env, ctx) {
    if (!env.GITHUB_TOKEN) {
      console.log("GITHUB_TOKEN secret is not set; not starting the job search.");
      return;
    }
    const res = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${WORKFLOW}/dispatches`, {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${env.GITHUB_TOKEN}`,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "job-radar-timer",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ ref: "main", inputs: { gate: "true" } }),
    });
    // 204 = started. Anything else is logged (Workers & Pages → job-radar-9565 → Logs).
    console.log(`GitHub workflow dispatch for cron ${event.cron}: HTTP ${res.status}` +
                (res.ok ? "" : " " + (await res.text()).slice(0, 300)));
  },
};
