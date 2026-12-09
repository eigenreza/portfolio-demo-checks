# Portfolio demo warm-up

Scheduled visits to 20 of my portfolio demos, using their existing free hosting.
These run in GitHub's cloud even when my laptop is off. An independent free
cron-job.org backup also visits the fourteen Azure homepages or health endpoints.

## Schedule

| Group | Frequency | What happens |
|---|---|---|
| Fourteen Azure F1 deployments | Requested every 10 minutes, at minutes 07, 17, 27, 37, 47 and 57 | Small GET request to each reviewed homepage or health endpoint; up to four attempts within a seven-minute startup window |
| Independent Azure backup on cron-job.org | Each site every 10 minutes | One reviewed GET per site, with the service's 30-second timeout |
| Six Streamlit Community Cloud apps | 05:17, 11:17, 17:17 and 23:17, Europe/Oslo | Browser opens each app, clicks its wake-up button if present, and allows up to eight minutes for the app's heading and readiness text |

These are requested start times, not guaranteed execution times. On 16-17 November
2026, the run history showed large gaps despite an enabled ten-minute schedule.
The updated schedules avoid the top of the hour, but this does not remove GitHub's
scheduler limitations. The independent cron-job.org backup was enabled on
17 November 2026. All eight jobs completed their first scheduled visit
successfully between 04:41 and 04:48 Europe/Oslo. This verifies the first cycle,
not a guarantee of future uninterrupted service. GitHub retains the longer
startup checks and the four Streamlit browser checks. On 18 November, a fresh
review of all 23 repositories found four free Azure demos missing from the
schedules: Maritime Satellite Pipeline, Shipping Performance Analytics,
Late Data Lab and Tender Benchmark Lab. These are now included in both the
GitHub inventory and the independent backup. AFRA remains manual and is
excluded from both systems.

On 7 December 2026, all 25 GitHub repositories were inventoried (23 public,
two private). Marine Forecast Verification and Shopfloor MLOps were added to
both Azure schedules, using only their `/health` endpoints. Their public
GitHub Pages frontends are static and do not need waking. Speech Enhancement
Latency Lab was added to the Streamlit browser schedule; its initial page
reads bundled results, without model API calls or audio uploads.
All fourteen Azure deployments were rechecked against live F1 Free plans.
AFRA and the extra CoastCast Container App still use Consumption billing;
neither was visited because a zero-cost wake-up could not be guaranteed.
The new cron-job.org jobs are 9026942 (Marine) and 9026944 (Shopfloor), enabled
every ten minutes in Europe/Oslo, with response storage off.

On 9 December 2026, a review of all 27 repositories found two new demos.
Diffusion Sampler Numerics was added to the Streamlit schedule. Its initial
view computes a small local numerical example on Community Cloud; no paid
model service is used, and the check does not press Play or change parameters.
Cobot Skill Learning is a static GitHub Pages site with browser-side models
and simulation, so it does not need a server wake-up schedule. All fourteen
Azure deployments remain on F1 Free plans. AFRA and the older CoastCast
Container App remain excluded because Consumption billing is still enabled.

Azure requests have a 90-second timeout and retry after 15, 30 and 45 seconds,
with the last request shortened to fit the seven-minute window. All fourteen sites
start checking together. Persistent errors still fail the workflow and name the
affected demos in its annotations and summary; successful sites remain listed.
Blocked redirects and permanent HTTP errors are not retried.

The complete list is in [demos.json](demos.json). The Ising project has several
pages but is one website, so its homepage is enough for this light check.
Azure results show that the server responded, not that every interactive feature
was tested. The Streamlit checks open apps without changing parameters, sending
model prompts or clicking simulation controls.

## Cost boundaries

Rechecked on 9 December 2026:

- All fourteen Azure deployments were verified live on **F1 Free** plans. This automation makes no
  Azure configuration changes and has no Azure credentials.
- The six Streamlit apps use **Community Cloud**.
- GitHub jobs use **standard `ubuntu-24.04` runners in this public repository**.
  GitHub makes standard hosted runner usage free for public repositories.
- No larger runners, artifact uploads, Actions caches, paid services or model
  calls are configured. Temporary browser downloads are discarded with the runner.
- cron-job.org is a free service. Its fourteen backup jobs request only the reviewed
  public Azure homepages or health endpoints, using GET with no authentication, headers or request
  body. Response-body storage is off. No GitHub or Azure credentials are shared.
- Both jobs are guarded against execution in a private or different repository.
- Only the exact reviewed demo hosts and paths are accepted. The two new API
  hosts allow only `/health`, not question, scoring or agent endpoints. Azure
  redirects cannot cross hosts. Browser traffic is restricted to the selected
  app and Streamlit's own domains; WebSockets stay on the selected app host.
- **AFRA and the extra CoastCast Azure Container App are excluded.** These use
  consumption billing. A manual visit to AFRA can still incur Azure charges.
- Adding or moving a demo, changing a hosting tier, using a larger runner or
  changing repository visibility requires a fresh cost review.

This covers the scheduled checks. It is not a promise that every other resource
in an Azure account, or every interaction by a real visitor, is free.

## Check results, run now or stop

Open [Actions](https://github.com/eigenreza/portfolio-demo-checks/actions), select
a workflow and read its latest run summary. Use **Run workflow** for an extra run.
Use its three-dot menu and **Disable workflow** to stop that schedule. The two
schedules can be disabled independently. No deployment credentials are needed.

Manage the independent backup in the [cron-job.org console](https://console.cron-job.org/jobs).
Each of the fourteen jobs is enabled and uses the Europe/Oslo time zone. Select
**History** to inspect executions, or **Edit**, turn **Enable job** off, and save
to stop a job. Notifications for individual failures and recoveries are off;
the default notification if a job is disabled after repeated failures is on.
The service may disable a job after too many failures, so check that notice.
Its 30-second timeout can still expire during a cold start; the patient GitHub
checks remain useful. The backup excludes AFRA and paid Container Apps.
The six Streamlit apps use the GitHub browser checks only.

GitHub can delay or occasionally drop scheduled jobs, particularly at the start
of an hour. Free Azure plans also have CPU limits and no uptime guarantee.
Warm-up reduces idle starts; it cannot guarantee continuous availability.

**GitHub automatically disables schedules in public repositories after 60 days
without repository activity.** Check Actions periodically and re-enable a disabled
workflow if needed. This repository does not manufacture commits to bypass that rule.

## Development

`python -m unittest discover -s tests -v` checks the destination and repository
guards, workflow cost boundaries, retry recovery and timeout limits without
making network requests or waiting. The Azure checker uses only the Python
standard library. The Streamlit checker uses the pinned Playwright release in
`requirements.txt` and Chromium. There are no required secrets.

## Platform documentation

- [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)
- [GitHub scheduled workflows, time zones and inactivity](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)
- [Azure App Service idle unloading](https://learn.microsoft.com/en-us/azure/app-service/configure-common)
- [Azure App Service free hosting](https://azure.microsoft.com/en-us/pricing/details/app-service/linux/)
- [Streamlit app hibernation](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app#app-hibernation)
- [cron-job.org free service and execution limits](https://cron-job.org/en/faq/)
