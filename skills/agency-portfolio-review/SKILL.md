---
name: agency-portfolio-review
description: >
  This skill should be used for agency-level oversight across all clients — when the user says
  "portfolio review", "how is the agency doing", "which clients are at risk", "show me MRR", "which
  accounts need attention", "agent health", or asks about churn. Produces the operator dashboard
  view across the whole roster.
metadata:
  version: "0.1.0"
---

# Agency portfolio review

Give the agency operator a truthful picture of the book of business and where attention is needed.

Load `advert360-core` for conventions. Read `portfolio/roster.csv` first — for most questions it
answers them alone. Only open a client's `plan.md`, latest `metrics/metrics-*.csv`, `approvals.md`,
and the head of `activity-log.md` when that client is flagged and needs detail.

Across twenty clients, reading every file in every workspace is the most expensive thing this plugin
can do and it is almost never necessary. Compute what you can from `roster.csv` with a script, then
drill into the three or four accounts that matter. Never read raw exports from any client's `data/`.

## Stage 0 — harvest the agency's own prospecting responses

Do this first. `run-marketing-cycle` is per-client, so agency-owned campaigns have no cycle to hang
this on — if it does not happen here, nobody ever reads the agency's own inbound leads.

For each campaign folder under `pipeline/campaigns/` with `owner: "agency"` and status `sending`
or `complete`, poll the Forms API from `last_response_pull.index` onward and pipe the result in:

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/pipeline/run.sh" ingest-responses.py <workspace>/pipeline/campaigns/<id>
sh "${CLAUDE_PLUGIN_ROOT}/scripts/pipeline/run.sh" digest-pipeline.py <workspace>/pipeline/campaigns/<id>
```

Dispatch `sift-lead-qualifier` only if there are new rows. Qualified responses route to
`onboard-client` — these are the agency's own prospective clients, so a missed one is a missed
client.

## Pipeline health

Read each campaign's `campaign-context.md` — never the CSVs. Report:

- Sends this period against the remaining cap headroom
- Response rate and qualified count, **with the sample size stated**
- Cost per qualified lead, or "not calculated" when `cost_model.monthly_prospecting_cost` is unset
- Suppression list growth, and any spike in unsubscribes or bounces
- Any campaign stalled on a repeated `blocked_*` status, naming the status

A campaign sitting in dry run is not a running campaign. Say so explicitly rather than reporting
its simulated volume as pipeline.

## Revenue

Compute from `roster.csv` and `plan.md`, not from memory:

- Recurring revenue: sum of `monthly_fee` across clients with `status: active`
- Breakdown by tier, with client count per tier
- New clients this period, and churned clients with their reason
- Net change in recurring revenue
- Revenue concentration: what fraction sits in the largest client. Above about 20% in one account
  is a structural risk worth naming even when nobody asked.

Do not project growth from a small sample. With fewer than roughly twenty clients, month-over-month
growth rate is noise. Say that rather than extrapolating a trend line the operator will plan against.

## Churn risk

For every active client compute the score from
`advert360-core/references/metrics-definitions.md`, then — this is the part that matters — state
the specific observable reason. A score of 74 is not actionable. "ESP disconnected 12 days ago,
email revenue at zero, no client contact in 16 days" is.

Sort by risk multiplied by monthly fee, so the operator sees where the actual revenue exposure is
rather than just the highest score.

For each at-risk client give: the reason, the recommended intervention, and who should do it. Be
specific — "GM calls the owner this week to walk through the ROAS decline and the recovery plan",
not "improve communication".

## Agent health

For each of the ten agents across all clients report: how many clients it runs for, when it last
produced a brief, and whether any client's brief for that agent is overdue against the expected
cadence. An agent that has not produced a brief for a client in three weeks is the leading
indicator of an account quietly going unmanaged.

Do not report uptime percentages or latency. These agents are not services with SLAs, and inventing
those numbers would be fabrication.

## Open approvals

Aggregate every pending item from every client's `approvals.md`, sorted oldest first with age in
days. Anything over 7 days old is flagged — a stalled approval means work is complete and value is
sitting undelivered, which is worse than work not started.

## Delivery gaps

Flag any client where:

- No cycle has run in over 14 days
- Required exports are missing or stale
- A guarantee deadline falls within 30 days and current performance is below baseline
- Spend is materially under allocation, which means the client is paying for budget that is not
  being deployed

## Output

Present in chat as a compact summary: revenue line, the three clients needing attention this week
with the specific reason, aged approvals, and delivery gaps. Lead with the problems.

Write the full detail to `portfolio/review-<YYYY-MM-DD>.md` and append material incidents to
`portfolio/health-log.md`.

Offer to build this as a live artifact the operator can reopen, since portfolio state changes daily.

## Honesty

This report exists to catch problems early. Lead with what is broken, not with the revenue number.
An operator review that opens with good news and buries a churning flagship client has failed at
its only job.
