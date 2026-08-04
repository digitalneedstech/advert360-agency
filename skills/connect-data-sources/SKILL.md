---
name: connect-data-sources
description: >
  This skill should be used when setting up or fixing data flow into the agency workspace — when the
  user says "connect my accounts", "which connectors do I need", "set up Semrush", "where do I put
  the Google Ads export", "the data isn't updating", or asks what the agents can and cannot access.
  Covers connector setup and the export workflow.
metadata:
  version: "0.1.0"
---

# Connect data sources

Get real data flowing to the agents, and be honest about what is and is not connectable.

Read `CONNECTORS.md` at the plugin root for the category list. Read `agency.md` for the current
connector map.

## State the reality first

Before configuring anything, tell the user plainly where things stand. This prevents the most
common disappointment with this plugin.

**Available as a live connector:** Semrush, bundled with this plugin. Connect it in connector
settings and NOVA and PRISM get live keyword, competitor, backlink, and organic research data
immediately.

**Not available as a connector:** Google Ads, Meta Ads, TikTok Ads, LinkedIn Ads, GA4, Search
Console, and the email and SMS platforms. No MCP server exists for these in the directory. This
means the paid-channel agents cannot read live platform data or push changes into a platform. They
work from exports and produce change instructions for a human to apply.

Do not imply otherwise, and do not let a user believe the plugin will manage live ad spend
autonomously. It plans, drafts, analyses, and reports. Execution in the ad platforms is human.

## Setting up Semrush

Direct the user to connect Semrush in their connector settings. Then verify it works by running a
small real query — a domain overview for one client's site — and showing the result. A connector
that appears connected but returns errors is worse than none, because the agents will treat gaps as
findings.

Record it in the `agency.md` connector map as `~~seo data -> Semrush (connected)`.

## Setting up the export workflow

For every category without a connector, establish a repeatable export routine. Configure it once
properly and it costs a few minutes per cycle.

1. **Set up scheduled exports in each platform.** Most ad platforms and analytics tools can email or
   drop a scheduled report. Weekly for paid channels, monthly for analytics and search console.
2. **Name files predictably.** `<source>-<YYYY-MM>.csv` in `clients/<slug>/data/`. For example
   `google-ads-2026-08.csv`, `meta-ads-2026-08.csv`, `search-console-2026-08.csv`,
   `klaviyo-flows-2026-08.csv`. The agents locate files by this pattern, so an inconsistent name
   means the agent reports missing data.
3. **Specify the required columns.** Tell the user which report to export, not just which platform:
   - Search ads: campaign performance **and** the search terms report. The search terms report is
     not optional — without it, waste is invisible and PULSE cannot do its primary job.
   - Social ads: ad-level performance with days-since-launch and frequency, or creative fatigue
     cannot be distinguished from auction pressure.
   - Analytics: sessions and conversions by channel, plus landing page performance.
   - Search console: queries with impressions, clicks, and average position.
   - Email: campaign and flow performance with revenue per recipient, plus list growth and bounces.
4. **Verify one file end to end.** Read an actual export and confirm the columns parse and the
   numbers are plausible before declaring setup complete.

## Bringing your own MCP server

If the agency already runs an internal API wrapper for the ad platforms, add it to `.mcp.json` at
the plugin root and map it in `agency.md`. The agents prefer a connector over file ingestion when
one is mapped for that category. Use `${ENV_VAR}` for credentials — never write a token into a file.

## Diagnosing stale data

When an agent reports missing or stale data, check in this order: does the file exist, is the
filename pattern right, is it in the correct client folder, does it cover the cycle period, and do
the expected columns exist. Four out of five times the cause is a filename or a wrong folder.

## Record the result

Update the connector map in `agency.md` and write the per-client data source table into each
`profile.md` under `## Data sources`, recording who provides each export and on what cadence.
Unowned exports stop arriving.
