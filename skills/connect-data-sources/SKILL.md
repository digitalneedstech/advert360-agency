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

**No MCP connector exists** for Google Ads, Meta Ads, TikTok Ads, LinkedIn Ads, GA4, Search Console,
or the email and SMS platforms. `.mcp.json` only accepts servers that speak the MCP protocol, so a
REST endpoint cannot be added there directly.

**But API access does not require MCP.** The plugin ships a fetch layer that calls these APIs
directly and writes CSVs into `clients/<slug>/data/`, where the digest pipeline picks them up
unchanged:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/fetch-all.py" <workspace> <client-slug> --period YYYY-MM
```

Supports Google Ads (campaigns and search terms), Meta ad-level insights, GA4 channels and landing
pages, Search Console queries, and Klaviyo or Mailchimp. Standard library only, no installs. It
digests automatically when done.

**Tell the user to run the fetch on their own machine, not here.** This session's shell is an
isolated VM: it does not inherit their environment variables, so `${ENV_VAR}` references cannot
resolve, and platform credentials should not be reachable from a session that keeps transcripts. The
correct pattern is a scheduled task on their machine that drops fresh CSVs into the workspace, after
which this plugin reads only the digest.

Credentials belong **outside** the workspace, at a path given by `$ADVERT360_CREDENTIALS`, with every
secret written as `${ENV_VAR}` rather than a literal. Never offer to write a token into a file in the
workspace, and never ask the user to paste a token into the conversation. If they paste one anyway,
tell them plainly to rotate it — it is now in a transcript.

**Point them at the wizard rather than hand-editing config.** `python3 scripts/fetch/setup.py` run
on their own machine collects the tokens without echoing them, stores each in the OS credential store
(macOS Keychain, Windows DPAPI, Linux libsecret), writes a config file containing only account ids and
secret names, locks permissions, and prints the scheduling command for their OS.

**If the user is not technical, recommend skipping the fetch layer entirely.** Manual platform
exports into `clients/<slug>/data/` cost ten minutes a month, need no credentials at all, and lose no
functionality — every agent and skill works identically. This is Tier 0 in `scripts/fetch/STORAGE.md`
and it is a legitimate choice, not a downgrade. Do not push someone into credential management they
did not ask for.

Storage options are in `scripts/fetch/STORAGE.md`; setup detail and troubleshooting in
`scripts/fetch/README.md`. The long pole is credentials, not code — Google Ads needs an approved developer token and Meta
needs app review, both of which take days to weeks. Tell them to start those applications first.

**Even with API access, execution stays human.** The fetch layer is read-only by design. The agents
analyse, plan, and draft; pushing a change to a live campaign remains gated behind the client's
`approvals.md`. Do not let a user believe the plugin manages live ad spend autonomously.

## Setting up Semrush

Direct the user to connect Semrush in their connector settings. Then verify it works by running a
small real query — a domain overview for one client's site — and showing the result. A connector
that appears connected but returns errors is worse than none, because the agents will treat gaps as
findings.

Record it in the `agency.md` connector map as `~~seo data -> Semrush (connected)`.

## Two ways to get platform data

**Automated (preferred).** Use the fetch layer above. Configure `credentials.json` once, then a
scheduled job keeps every client's data current with no manual step. Start here if the agency has
API access or is willing to apply for it.

**Manual exports (fallback).** Works today with zero credentials. Use it while API approvals are
pending, for platforms the fetch layer does not cover yet (TikTok, LinkedIn, SMS), or for a client
whose accounts you do not administer.

## Setting up the manual export workflow

For every category without a connector or a fetcher, establish a repeatable export routine.
Configure it once properly and it costs a few minutes per cycle.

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

Only worth doing if agents need to query live mid-analysis rather than working from a periodic pull.
The fetch layer covers scheduled bulk data; an MCP server adds interactive follow-up queries at the
cost of per-platform protocol code.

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

## Outbound connectors — Apollo and Google

Only needed for the prospecting pipeline. Skip entirely if the agency does not run outbound.

**Apollo** needs no credential. The official server at `https://mcp.apollo.io/mcp` uses OAuth, so
the operator authorises with their own account in the browser and every credit consumed bills to
their plan. Verify with a small people search — search is free of email credits, revealing an
address is not.

**Google Workspace** is the hard one, and it is the step where non-technical operators give up.
It needs `uv` installed and an OAuth client from the operator's own Google Cloud project, because
Google requires that for any app that sends mail on their behalf. README steps 9a–9f walk it
through click by click, with a troubleshooting table for the five errors people actually hit.

**Walk them through it one instruction at a time.** Do not paste all six sub-steps at once. Ask
them to confirm each before moving on, tell them what they should be seeing on screen, and decode
the error rather than restating the step. The two failures that account for most of them:

- *"Access blocked: … has not completed verification"* — they are not a test user on their own
  app. README 9d step 5.
- Mail sends from the wrong address — they were signed into the wrong Google account at 9b. The
  account they create the project under is the account that sends.

Then check the whole thing in one shot:

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/pipeline/run.sh" check-setup.py <workspace>
```

It is read-only and reports prerequisites, unfilled config placeholders, suppression coverage, and
whether anything can currently send. Read its output back to the operator rather than making them
interpret it. It cannot verify Google sign-in — that proves itself on first use.

Leave `enabled: false` until a dry-run campaign has been reviewed end to end. Never set it to true
to unblock a task.
