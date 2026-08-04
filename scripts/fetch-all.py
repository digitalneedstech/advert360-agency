#!/usr/bin/env python3
"""Pull every configured platform for one client, then digest the result.

This replaces the manual export step. Everything downstream is unchanged - the
fetchers write the same CSV shapes that digest-exports.py already reads, so the
agents cannot tell whether a file arrived by API or by hand.

Usage:
    python3 fetch-all.py <workspace> <client-slug> [--period YYYY-MM]
                         [--only google_ads,meta_ads] [--no-digest]

Read-only by design. Nothing here writes to an ad platform - fetchers request
data and nothing else. Keep it that way; live changes belong behind the approval
gates in the client's approvals.md, not in a cron job.
"""
import sys, os, json, argparse, subprocess
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "fetch"))
from common import load_config, FetchError

SOURCES = {
    "google_ads":     ("google_ads",     "Google Ads campaigns + search terms"),
    "meta_ads":       ("meta_ads",       "Meta ad-level insights"),
    "ga4":            ("ga4",            "GA4 channels + landing pages"),
    "search_console": ("search_console", "Search Console queries"),
    "email_platform": ("email_platform", "Klaviyo or Mailchimp campaigns"),
}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("workspace"); ap.add_argument("slug")
    ap.add_argument("--period", default=None)
    ap.add_argument("--only", default=None, help="comma-separated subset of sources")
    ap.add_argument("--no-digest", action="store_true")
    a = ap.parse_args()

    if not a.period:
        from datetime import date
        a.period = date.today().strftime("%Y-%m")

    ws = os.path.abspath(a.workspace)
    client_dir = os.path.join(ws, "clients", a.slug)
    if not os.path.isdir(client_dir):
        print(f"ERROR: no client directory at {client_dir}", file=sys.stderr); sys.exit(1)

    try:
        cfg = load_config(ws)
    except FetchError as e:
        print(f"ERROR: {e}", file=sys.stderr); sys.exit(1)

    wanted = [s.strip() for s in a.only.split(",")] if a.only else list(SOURCES)
    results, failures = [], []

    print(f"Fetching {a.slug} for {a.period}\n")
    for key in wanted:
        if key not in SOURCES:
            print(f"  skip {key}: unknown source"); continue
        if key not in cfg:
            print(f"  skip {key}: not in credentials.json"); continue
        if cfg[key].get("enabled") is False:
            print(f"  skip {key}: disabled in config"); continue
        mod_name, label = SOURCES[key]
        print(f"{label}")
        try:
            mod = __import__(mod_name)
            results += mod.fetch(ws, client_dir, cfg, a.period, a.slug) or []
        except FetchError as e:
            print(f"  FAILED: {e}\n", file=sys.stderr); failures.append((key, str(e)))
        except Exception as e:
            print(f"  FAILED unexpectedly: {type(e).__name__}: {e}\n", file=sys.stderr)
            failures.append((key, f"{type(e).__name__}: {e}"))
        print()

    total = sum(r.get("rows", 0) for r in results)
    print(f"{len(results)} file(s), {total:,} rows total")

    if failures:
        print(f"\n{len(failures)} source(s) failed:")
        for k, e in failures:
            print(f"  - {k}: {e.splitlines()[0][:160]}")
        print("\nA partial fetch is still usable, but say which sources are missing "
              "before drawing conclusions from the data.")

    if results and not a.no_digest:
        print("\nDigesting...")
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "digest-exports.py")
        subprocess.run([sys.executable, script, client_dir, "--period", a.period], check=False)

    sys.exit(1 if failures and not results else 0)

if __name__ == "__main__":
    main()
