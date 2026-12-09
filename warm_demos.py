"""Scheduled health checks for explicitly reviewed free portfolio deployments.

No credentials, paid model calls, simulations, artifact uploads, or cloud changes.
Azure checks only request reviewed homepages or health endpoints; Streamlit checks verify the loaded app.
"""
import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parent
EXPECTED_REPOSITORY = "eigenreza/portfolio-demo-checks"
AZURE_ATTEMPTS = 4
AZURE_REQUEST_TIMEOUT = 90
AZURE_STARTUP_BUDGET = 420
AZURE_RETRY_DELAYS = (15, 30, 45)
STREAMLIT_STARTUP_BUDGET = 480
AZURE_HOSTS = frozenset({
    "lakselus-risiko.azurewebsites.net", "nl-to-app-model.azurewebsites.net",
    "schema-constrained-extraction.azurewebsites.net", "coastcast-bergen.azurewebsites.net",
    "foretaksrisiko.azurewebsites.net", "agent-oversight-lab.azurewebsites.net",
    "norsk-lov-rag.azurewebsites.net", "bifurcation-ising-machines.azurewebsites.net",
    "maritime-satellite-pipeline.azurewebsites.net", "shipping-performance-analytics.azurewebsites.net",
    "late-data-lab.azurewebsites.net", "tender-benchmark-lab.azurewebsites.net",
    "marine-forecast-verification.azurewebsites.net", "shopfloor-mlops.azurewebsites.net",
})
HEALTH_ONLY_HOSTS = frozenset({
    "marine-forecast-verification.azurewebsites.net", "shopfloor-mlops.azurewebsites.net",
})
STREAMLIT_HOSTS = frozenset({
    "hydro-stochastic-scheduling-4cbxqucbjnzmsjdzeynepg.streamlit.app",
    "markov-switching-pursuit.streamlit.app", "calibrated-graph-forecasting.streamlit.app",
    "proactive-reactive-rl-routing-dmcswxot8epaarzazyvbgm.streamlit.app",
    "speech-enhancement-latency-lab.streamlit.app",
    "diffusion-sampler-numerics.streamlit.app",
})


def check_public_repository():
    """Stop before network work if a workflow is copied or made private."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    repo = event.get("repository", {})
    if repo.get("private") is not False or repo.get("full_name") != EXPECTED_REPOSITORY:
        raise ValueError("Warm-up is allowed only in the reviewed public repository.")


def validate_url(url, allowed_hosts):
    parsed = urllib.parse.urlsplit(url)
    paths = ("/health",) if parsed.hostname in HEALTH_ONLY_HOSTS else ("", "/")
    if (parsed.scheme != "https" or parsed.hostname not in allowed_hosts
            or parsed.username or parsed.password or parsed.port not in (None, 443)
            or parsed.query or parsed.fragment or parsed.path not in paths):
        raise ValueError("Blocked destination outside the reviewed free URLs.")
    return parsed.hostname


def load_demos():
    demos = json.loads((ROOT / "demos.json").read_text(encoding="utf-8"))
    if set(demos) != {"azure", "streamlit"}:
        raise ValueError("Unexpected deployment group.")
    for group, hosts in (("azure", AZURE_HOSTS), ("streamlit", STREAMLIT_HOSTS)):
        found = [validate_url(app["url"], hosts) for app in demos[group]]
        if len(found) != len(hosts) or set(found) != hosts:
            raise ValueError("The reviewed free deployment inventory must match exactly.")
    return demos


def browser_host_allowed(host, app_host):
    # Only Community Cloud itself is needed to load the reviewed apps.
    # Fail closed for third-party APIs, including paid AI and Container Apps.
    return host in {app_host, "streamlit.io"} or host.endswith(".streamlit.io")


class SameHostRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never follow a free endpoint onto a paid service or an application API.
        validate_url(newurl, {urllib.parse.urlsplit(req.full_url).hostname})
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def azure_check(app):
    validate_url(app["url"], AZURE_HOSTS)
    start = time.monotonic()
    error = ""
    attempts = 0
    opener = urllib.request.build_opener(SameHostRedirects())
    for attempt in range(AZURE_ATTEMPTS):
        remaining = AZURE_STARTUP_BUDGET - (time.monotonic() - start)
        if remaining <= 0:
            break
        attempts += 1
        try:
            request = urllib.request.Request(app["url"], headers={
                "User-Agent": "PortfolioDemoHealthCheck/1.0",
                "Accept": "text/html",
            }, method="GET")
            with opener.open(request, timeout=min(AZURE_REQUEST_TIMEOUT, remaining)) as response:
                status = response.status
                response.read(1024)
            if status != 200:
                raise ValueError(f"HTTP {status}")
            return dict(app, ok=True, detail="HTTP 200; server reached, not a full UI test",
                        attempts=attempts, seconds=round(time.monotonic()-start, 1))
        except ValueError as exc:
            # Destination guards fail immediately. Retrying must never bypass them.
            error = str(exc)[:250]
            break
        except urllib.error.HTTPError as exc:
            error = f"HTTP {exc.code}"
            if exc.code not in (408, 429) and exc.code < 500:
                break
        except OSError as exc:
            error = str(exc)[:250]
        remaining = AZURE_STARTUP_BUDGET - (time.monotonic() - start)
        if attempt < AZURE_ATTEMPTS - 1 and remaining > 0:
            delay = min(AZURE_RETRY_DELAYS[attempt], remaining)
            print(f"{app['name']}: attempt {attempts} did not finish ({error}); "
                  f"waiting {delay:.0f}s before retry", flush=True)
            time.sleep(delay)
    return dict(app, ok=False, detail=error or "Startup time budget exhausted",
                attempts=attempts, seconds=round(time.monotonic()-start, 1))


async def streamlit_check(browser, app, semaphore):
    from playwright.async_api import Error as BrowserError, TimeoutError as BrowserTimeout
    async with semaphore:
        host = validate_url(app["url"], STREAMLIT_HOSTS)
        start = time.monotonic()
        context = await browser.new_context(viewport={"width":1280,"height":900}, accept_downloads=False, service_workers="block")
        page = await context.new_page()
        woken = False
        reloaded = False
        last_note = 0

        async def allow_cloud_only(route):
            dest = urllib.parse.urlsplit(route.request.url).hostname or ""
            if browser_host_allowed(dest, host):
                await route.continue_()
            else:
                await route.abort()

        async def allow_app_socket_only(socket):
            if urllib.parse.urlsplit(socket.url).hostname == host:
                socket.connect_to_server()
            else:
                await socket.close()

        await context.route("**/*", allow_cloud_only)
        await context.route_web_socket("**/*", allow_app_socket_only)
        try:
            try:
                await page.goto(app["url"], wait_until="domcontentloaded", timeout=45000)
            except BrowserTimeout:
                pass  # A cold app can finish starting after the navigation deadline.
            while time.monotonic() - start < STREAMLIT_STARTUP_BUDGET:
                elapsed = time.monotonic() - start
                for frame in page.frames:
                    # Community Cloud embeds the live app in a same-host iframe.
                    if urllib.parse.urlsplit(frame.url).hostname != host:
                        continue
                    try:
                        heading = frame.get_by_role("heading", name=app["heading"], exact=True)
                        ready = frame.get_by_text(app["ready_text"], exact=False).first
                        if await heading.is_visible() and await ready.is_visible():
                            return {"name":app["name"],"url":app["url"],"ok":True,"woken":woken,
                                    "detail":"App heading and readiness content visible", "seconds":round(elapsed,1)}
                        wake = frame.get_by_role("button", name="Yes, get this app back up!", exact=True)
                        if not woken and await wake.is_visible():
                            await wake.click(timeout=10000)
                            woken = True
                            print(f"Waking {app['name']}", flush=True)
                    except BrowserError:
                        continue  # A frame can be replaced during the wake-up redirect.
                if elapsed - last_note >= 60:
                    print(f"Waiting for {app['name']} ({int(elapsed)} seconds)", flush=True)
                    last_note = elapsed
                if elapsed >= 240 and not reloaded:
                    reloaded = True
                    try:
                        await page.reload(wait_until="domcontentloaded", timeout=30000)
                    except BrowserTimeout:
                        pass
                await asyncio.sleep(2)
            return {"name":app["name"],"url":app["url"],"ok":False,"woken":woken,
                    "detail":"App readiness content not visible within eight minutes", "seconds":round(time.monotonic()-start,1)}
        except BrowserError as exc:
            return {"name":app["name"],"url":app["url"],"ok":False,"woken":woken,
                    "detail":str(exc).splitlines()[0][:250],"seconds":round(time.monotonic()-start,1)}
        finally:
            await context.close()


async def streamlit_checks(apps):
    from playwright.async_api import async_playwright
    async with async_playwright() as runtime:
        browser = await runtime.chromium.launch(headless=True)
        try:
            semaphore = asyncio.Semaphore(2)
            return await asyncio.gather(*(streamlit_check(browser, app, semaphore) for app in apps))
        finally:
            await browser.close()


def report(group, results):
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    passed = sum(result['ok'] for result in results)
    outcome = f"{passed}/{len(results)} demos {'reachable' if group == 'azure' else 'ready'}"
    print(outcome, flush=True)
    print(json.dumps({"checked_at":stamp,"group":group,"results":results}, indent=2), flush=True)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        for result in results:
            if not result['ok']:
                message = f"{result['name']}: {result['detail']} after {result['seconds']}s. {outcome}."
                message = message.replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')
                print(f"::error title=Demo did not respond::{message}", flush=True)
    if summary_path := os.environ.get("GITHUB_STEP_SUMMARY"):
        lines = [f"## {group.title()} demo health check: {outcome}", "", f"Checked {stamp}", "",
                 "| Demo | Result | Details |", "|---|---|---|"]
        for result in results:
            detail = result['detail'].replace('|','/').replace('\n',' ')
            status = ('Reachable' if group == 'azure' else 'Ready') if result['ok'] else 'Needs attention'
            if 'attempts' in result:
                detail += f"; {result['attempts']} attempt(s), {result['seconds']}s"
            if result.get('woken'):
                detail = 'Woken from sleep. ' + detail
            lines.append(f"| [{result['name']}]({result['url']}) | {status} | {detail} |")
        lines += ["", "AFRA and the extra CoastCast Container App are excluded. No model prompts or simulations were submitted.",
                  "Results are stored only in standard workflow logs and this summary. No artifacts or caches are uploaded.", ""]
        with open(summary_path, 'a', encoding='utf-8') as handle:
            handle.write('\n'.join(lines))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--group", choices=("azure","streamlit"), required=True)
    args = parser.parse_args()
    check_public_repository()
    demos = load_demos()
    if args.group == 'azure':
        # Each site gets its own startup window; one slow site cannot hold up another.
        with ThreadPoolExecutor(max_workers=len(demos['azure'])) as pool:
            results = list(pool.map(azure_check, demos['azure']))
    else:
        results = asyncio.run(streamlit_checks(demos['streamlit']))
    report(args.group, results)
    return 0 if all(r['ok'] for r in results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
