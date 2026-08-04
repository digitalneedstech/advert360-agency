"""Meta (Facebook/Instagram) Ads -> CSV via the Graph API Insights endpoint.

Pulls ad-level insights. SPARK needs frequency and days-live to tell creative
fatigue apart from auction pressure, so both are included - a spend-and-ROAS
export alone cannot support that diagnosis.

Requires: system user access token with ads_read. App review + business
verification needed for production.
Docs: https://developers.facebook.com/documentation/ads-commerce/marketing-api/insights
"""
from common import request, need, scoped, period_bounds, write_csv, dig, FetchError

FIELDS = ("ad_name,adset_name,campaign_name,impressions,reach,frequency,clicks,"
          "inline_link_clicks,spend,actions,action_values,date_start,date_stop")

def _action(actions, *wanted):
    """Meta returns conversions as a list of {action_type, value}. Pull the ones that mean a sale."""
    total = 0.0
    for a in actions or []:
        if a.get("action_type") in wanted:
            try: total += float(a.get("value", 0))
            except (TypeError, ValueError): pass
    return total

PURCHASE = ("purchase", "omni_purchase", "offsite_conversion.fb_pixel_purchase")
LEAD = ("lead", "onsite_conversion.lead_grouped", "offsite_conversion.fb_pixel_lead")

def fetch(workspace, client_dir, cfg, period, slug):
    mcfg = scoped(cfg, "meta_ads", slug)
    need(mcfg, "access_token", ctx="meta_ads")
    act = str(mcfg.get("account_id") or "")
    if not act:
        raise FetchError(f"No Meta ad account id for '{slug}'. Add it under "
                         f"meta_ads.accounts.{slug} (shared into your Business Manager) or "
                         f"meta_ads.clients.{slug} with that client's own token and account id.")
    if not act.startswith("act_"):
        act = "act_" + act.lstrip("act_")
    ver = mcfg.get("api_version", "v25.0")
    start, end = period_bounds(period)
    print(f"  meta ads: ad-level insights {start}..{end}")

    url = f"https://graph.facebook.com/{ver}/{act}/insights"
    params = {
        "level": "ad", "fields": FIELDS,
        "time_range": f'{{"since":"{start}","until":"{end}"}}',
        "limit": 500, "access_token": mcfg["access_token"],
    }
    rows, page, pages = [], request(url, params=params), 0
    while True:
        rows.extend(page.get("data", []) or [])
        nxt = dig(page, "paging", "next", default=None)
        pages += 1
        if not nxt or pages >= 40: break
        page = request(nxt)

    out_rows = []
    for r in rows:
        purch = _action(r.get("actions"), *PURCHASE)
        leads = _action(r.get("actions"), *LEAD)
        value = _action(r.get("action_values"), *PURCHASE)
        out_rows.append([
            r.get("ad_name", ""), r.get("adset_name", ""), r.get("campaign_name", ""),
            dig(r, "impressions"), dig(r, "reach"), dig(r, "frequency"),
            dig(r, "inline_link_clicks") or dig(r, "clicks"),
            dig(r, "spend"), purch or leads, round(value, 2),
            r.get("date_start", ""), r.get("date_stop", ""),
        ])
    return [write_csv(client_dir, "meta-ads", [
        "Ad name", "Ad set name", "Campaign name", "Impressions", "Reach", "Frequency",
        "Link clicks", "Amount spent (USD)", "Purchases", "Purchase value",
        "Date start", "Date stop"], out_rows, period)]
