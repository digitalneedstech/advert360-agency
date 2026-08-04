"""Google Search Console -> CSV via the Search Analytics query method.

Pulls query-level impressions, clicks, and average position. NOVA reads it for
ranking movement; PRISM reads it for the zero-click signal - rising impressions
with falling clicks is answer engines absorbing the traffic.

Requires: OAuth2 refresh token with webmasters.readonly scope, and the site URL
exactly as it appears in Search Console (sc-domain:example.com for domain properties).
Docs: https://developers.google.com/webmaster-tools/v1/searchanalytics/query
"""
import urllib.parse
from common import request, google_access_token, need, scoped, period_bounds, write_csv, FetchError

def fetch(workspace, client_dir, cfg, period, slug):
    s = scoped(cfg, "search_console", slug)
    need(s, "client_id", "client_secret", "refresh_token", ctx="search_console")
    site = s.get("site_url")
    if not site:
        raise FetchError(f"No Search Console site for '{slug}'. Add it under search_console.sites.{slug}. "
                         f"Use the exact property string, e.g. sc-domain:example.com or https://example.com/")
    start, end = period_bounds(period)
    token = google_access_token(s["client_id"], s["client_secret"], s["refresh_token"])
    url = ("https://searchconsole.googleapis.com/webmasters/v3/sites/"
           + urllib.parse.quote(site, safe="") + "/searchAnalytics/query")

    print(f"  search console: queries {start}..{end}")
    rows, offset = [], 0
    while offset < 25000:
        r = request(url, method="POST", headers={"Authorization": f"Bearer {token}"},
                    body={"startDate": start, "endDate": end, "dimensions": ["query"],
                          "rowLimit": 5000, "startRow": offset})
        batch = r.get("rows", []) or []
        rows.extend(batch)
        if len(batch) < 5000: break
        offset += 5000

    return [write_csv(client_dir, "search-console",
        ["Query", "Clicks", "Impressions", "Average position"],
        [[(r.get("keys") or [""])[0], r.get("clicks", 0), r.get("impressions", 0),
          round(r.get("position", 0), 1)] for r in rows], period)]
