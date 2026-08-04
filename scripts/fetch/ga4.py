"""GA4 -> CSV via the Analytics Data API runReport method.

Two reports: sessions and conversions by channel group (what APEX needs for blended
ROAS), and landing page performance (what CANVAS needs to diagnose conversion problems).

Requires: OAuth2 refresh token with analytics.readonly scope, and the numeric
property id - not the G-XXXX measurement id, which is a common and confusing mixup.
Docs: https://developers.google.com/analytics/devguides/reporting/data/v1
"""
from common import request, google_access_token, need, scoped, period_bounds, write_csv, FetchError

def _report(token, prop, body):
    return request(
        f"https://analyticsdata.googleapis.com/v1beta/properties/{prop}:runReport",
        method="POST", headers={"Authorization": f"Bearer {token}"}, body=body)

def _rows(resp):
    out = []
    for r in resp.get("rows", []) or []:
        dims = [d.get("value", "") for d in r.get("dimensionValues", [])]
        mets = [m.get("value", "0") for m in r.get("metricValues", [])]
        out.append(dims + mets)
    return out

def fetch(workspace, client_dir, cfg, period, slug):
    g = scoped(cfg, "ga4", slug)
    need(g, "client_id", "client_secret", "refresh_token", ctx="ga4")
    prop = str(g.get("property_id") or "")
    if not prop:
        raise FetchError(f"No GA4 property id for '{slug}'. Add it under ga4.properties.{slug}. "
                         f"Use the numeric property id, not the G-XXXXXXX measurement id.")
    start, end = period_bounds(period)
    token = google_access_token(g["client_id"], g["client_secret"], g["refresh_token"])
    rng = [{"startDate": start, "endDate": end}]
    out = []

    print(f"  ga4: channel performance {start}..{end}")
    r = _report(token, prop, {
        "dateRanges": rng,
        "dimensions": [{"name": "sessionDefaultChannelGroup"}],
        "metrics": [{"name": "sessions"}, {"name": "totalUsers"},
                    {"name": "conversions"}, {"name": "totalRevenue"}],
        "limit": 200})
    out.append(write_csv(client_dir, "analytics-channels",
        ["Channel", "Sessions", "Users", "Conversions", "Total revenue"], _rows(r), period))

    print(f"  ga4: landing pages {start}..{end}")
    r = _report(token, prop, {
        "dateRanges": rng,
        "dimensions": [{"name": "landingPagePlusQueryString"}],
        "metrics": [{"name": "sessions"}, {"name": "conversions"}, {"name": "totalRevenue"}],
        "orderBys": [{"metric": {"metricName": "sessions"}, "desc": True}],
        "limit": 500})
    out.append(write_csv(client_dir, "analytics-landing-pages",
        ["Landing page", "Sessions", "Conversions", "Total revenue"], _rows(r), period))
    return out
