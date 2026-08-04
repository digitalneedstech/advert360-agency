"""Email platform -> CSV. Supports Klaviyo and Mailchimp.

ECHO needs revenue per recipient rather than open rate - Apple Mail Privacy
Protection has made opens unreliable since 2021, and it inflates rather than
degrades, so it reads as good news while meaning nothing.

Klaviyo requires a dated revision header; the API is versioned by date, so an old
revision string produces a 400 rather than a graceful fallback. Set it in config.
Docs: https://developers.klaviyo.com/en/reference/reporting_api_overview
      https://mailchimp.com/developer/marketing/api/reports/
"""
from common import request, need, scoped, period_bounds, write_csv, dig, FetchError

def _klaviyo(client_dir, ecfg, period, slug):
    key = ecfg.get("api_key")
    if not key:
        raise FetchError(f"No Klaviyo private API key for '{slug}'. Add it under "
                         f"email_platform.api_keys.{slug}. ESPs have no agency-parent concept, "
                         f"so every client needs its own key regardless of who owns the account.")
    revision = ecfg.get("revision", "2026-01-15")
    start, end = period_bounds(period)
    headers = {"Authorization": f"Klaviyo-API-Key {key}", "revision": revision,
               "Content-Type": "application/json"}
    print(f"  klaviyo: campaign values {start}..{end} (revision {revision})")

    body = {"data": {"type": "campaign-values-report", "attributes": {
        "timeframe": {"start": start + "T00:00:00", "end": end + "T23:59:59"},
        "conversion_metric_id": ecfg.get("conversion_metric_id"),
        "statistics": ["recipients", "delivered", "opens_unique", "clicks_unique",
                       "conversion_value", "conversions", "bounced", "unsubscribes"],
    }}}
    if not body["data"]["attributes"]["conversion_metric_id"]:
        raise FetchError(
            "Klaviyo needs email_platform.conversion_metric_id - the metric id for "
            "'Placed Order' (or your equivalent). Find it under Analytics > Metrics in Klaviyo; "
            "the reporting API will not infer it.")
    r = request("https://a.klaviyo.com/api/campaign-values-reports/",
                method="POST", headers=headers, body=body)

    results = dig(r, "data", "attributes", "results", default=[]) or []
    rows = []
    for item in results:
        g = item.get("groupings", {}) or {}
        s = item.get("statistics", {}) or {}
        recip = s.get("recipients", 0) or 0
        rows.append([
            g.get("campaign_id", g.get("send_channel", "")), s.get("recipients", 0),
            s.get("delivered", 0), s.get("opens_unique", 0), s.get("clicks_unique", 0),
            s.get("conversions", 0), round(float(s.get("conversion_value", 0) or 0), 2),
            round(float(s.get("conversion_value", 0) or 0) / recip, 4) if recip else 0,
            s.get("bounced", 0), s.get("unsubscribes", 0)])
    return [write_csv(client_dir, "klaviyo-campaigns",
        ["Campaign", "Recipients", "Delivered", "Unique opens", "Unique clicks",
         "Conversions", "Total revenue", "Revenue per recipient", "Bounced", "Unsubscribes"],
        rows, period)]

def _mailchimp(client_dir, ecfg, period, slug):
    key = ecfg.get("api_key")
    if not key or "-" not in key:
        raise FetchError("Mailchimp API key must include the datacentre suffix, e.g. abc123...-us14.")
    dc = key.rsplit("-", 1)[1]
    start, end = period_bounds(period)
    print(f"  mailchimp: campaign reports {start}..{end}")
    import base64
    auth = base64.b64encode(f"anystring:{key}".encode()).decode()
    r = request(f"https://{dc}.api.mailchimp.com/3.0/reports",
                headers={"Authorization": f"Basic {auth}"},
                params={"count": 500, "since_send_time": start + "T00:00:00+00:00",
                        "before_send_time": end + "T23:59:59+00:00"})
    rows = []
    for c in r.get("reports", []) or []:
        sent = c.get("emails_sent", 0) or 0
        rev = float(dig(c, "ecommerce", "total_revenue", default=0) or 0)
        rows.append([c.get("campaign_title") or c.get("subject_line", ""), sent,
                     dig(c, "opens", "unique_opens"), dig(c, "clicks", "unique_clicks"),
                     dig(c, "ecommerce", "total_orders"), round(rev, 2),
                     round(rev / sent, 4) if sent else 0,
                     dig(c, "bounces", "hard_bounces"), c.get("unsubscribed", 0)])
    return [write_csv(client_dir, "mailchimp-campaigns",
        ["Campaign", "Recipients", "Unique opens", "Unique clicks", "Orders",
         "Total revenue", "Revenue per recipient", "Hard bounces", "Unsubscribes"],
        rows, period)]

def fetch(workspace, client_dir, cfg, period, slug):
    ecfg = scoped(cfg, "email_platform", slug)
    provider = (ecfg.get("provider") or "").lower()
    if provider == "klaviyo":   return _klaviyo(client_dir, ecfg, period, slug)
    if provider == "mailchimp": return _mailchimp(client_dir, ecfg, period, slug)
    raise FetchError(f"email_platform.provider must be 'klaviyo' or 'mailchimp', got '{provider}'. "
                     f"For another ESP, copy this file as a template - the shape is the same.")
