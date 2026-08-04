"""Google Ads -> CSV. Uses the REST interface, so no google-ads SDK needed.

Pulls two reports, because PULSE needs both and one without the other is half blind:
  campaign performance  - where the money went
  search terms          - where the money was wasted

Requires: developer token (approval needed - apply early), OAuth2 client, refresh token.
Docs: https://developers.google.com/google-ads/api/rest/design/overview
"""
import sys
from common import (request, google_access_token, need, scoped, period_bounds, write_csv, dig, FetchError)

CAMPAIGN_GAQL = """
SELECT campaign.name, campaign.status, campaign.advertising_channel_type,
       metrics.impressions, metrics.clicks, metrics.cost_micros,
       metrics.conversions, metrics.conversions_value
FROM campaign
WHERE segments.date BETWEEN '{start}' AND '{end}'
"""

SEARCH_TERMS_GAQL = """
SELECT search_term_view.search_term, campaign.name, ad_group.name,
       metrics.impressions, metrics.clicks, metrics.cost_micros,
       metrics.conversions, metrics.conversions_value
FROM search_term_view
WHERE segments.date BETWEEN '{start}' AND '{end}'
  AND metrics.impressions > 0
"""

def _stream(cfg, token, customer_id, gaql):
    ver = cfg.get("api_version", "v24")
    url = f"https://googleads.googleapis.com/{ver}/customers/{customer_id}/googleAds:searchStream"
    headers = {
        "Authorization": f"Bearer {token}",
        "developer-token": cfg["developer_token"],
    }
    if cfg.get("login_customer_id"):
        headers["login-customer-id"] = str(cfg["login_customer_id"]).replace("-", "")
    resp = request(url, method="POST", headers=headers, body={"query": gaql})
    # searchStream returns a JSON array of chunks, each with a results list.
    chunks = resp if isinstance(resp, list) else [resp]
    rows = []
    for c in chunks:
        rows.extend(c.get("results", []) or [])
    return rows

def fetch(workspace, client_dir, cfg, period, slug):
    gcfg = scoped(cfg, "google_ads", slug)
    need(gcfg, "developer_token", "client_id", "client_secret", "refresh_token", ctx="google_ads")
    customer_id = str(gcfg.get("customer_id") or "").replace("-", "")
    if not customer_id:
        raise FetchError(f"No Google Ads customer id for '{slug}'. Add it under "
                         f"google_ads.customers.{slug} (agency-managed, linked to your MCC) or "
                         f"google_ads.clients.{slug}.customer_id (client's own credentials).")
    start, end = period_bounds(period)
    token = google_access_token(gcfg["client_id"], gcfg["client_secret"], gcfg["refresh_token"])
    out = []

    print(f"  google ads: campaigns {start}..{end}")
    rows = _stream(gcfg, token, customer_id, CAMPAIGN_GAQL.format(start=start, end=end))
    out.append(write_csv(client_dir, "google-ads-campaigns", [
        "Campaign", "Status", "Channel", "Impr.", "Clicks", "Cost", "Conversions", "Conv. value"], [
        [dig(r, "campaign", "name", default=""), dig(r, "campaign", "status", default=""),
         dig(r, "campaign", "advertisingChannelType", default=""),
         dig(r, "metrics", "impressions"), dig(r, "metrics", "clicks"),
         round(float(dig(r, "metrics", "costMicros")) / 1e6, 2),
         dig(r, "metrics", "conversions"), round(float(dig(r, "metrics", "conversionsValue")), 2)]
        for r in rows], period))

    print(f"  google ads: search terms {start}..{end}")
    rows = _stream(gcfg, token, customer_id, SEARCH_TERMS_GAQL.format(start=start, end=end))
    out.append(write_csv(client_dir, "google-ads-search-terms", [
        "Search term", "Campaign", "Ad group", "Impr.", "Clicks", "Cost", "Conversions", "Conv. value"], [
        [dig(r, "searchTermView", "searchTerm", default=""), dig(r, "campaign", "name", default=""),
         dig(r, "adGroup", "name", default=""),
         dig(r, "metrics", "impressions"), dig(r, "metrics", "clicks"),
         round(float(dig(r, "metrics", "costMicros")) / 1e6, 2),
         dig(r, "metrics", "conversions"), round(float(dig(r, "metrics", "conversionsValue")), 2)]
        for r in rows], period))
    return out
