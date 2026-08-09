# Client workspace schema

Field-level definitions for every state file. Write these exactly — agents read them by field name.

## agency.md

```markdown
# <Agency name>

- Workspace root: <absolute path>
- Default operating mode: managed
- Default currency: USD
- Reporting cadence: weekly briefs, monthly client report
- Client slots in use: 5

## Connector map
- ~~seo data      -> Semrush (connected)
- ~~search ads    -> file ingest
- ~~social ads    -> file ingest
- ~~web analytics -> file ingest
- ~~search console -> file ingest
- ~~email platform -> file ingest
- ~~sms platform  -> file ingest
- ~~cms           -> file ingest
- ~~billing       -> file ingest
- ~~chat          -> not configured

## Global caps
- No single-cycle channel reallocation above 20% without approval
- No total spend increase without approval
- All live publishing and sending requires approval
```

## clients/<slug>/profile.md

```markdown
# <Business name>

- slug: momentum-store
- industry: E-commerce | Local Services | SaaS | Healthcare | Legal | Real Estate | Restaurant | Other
- primary_goal: online_sales | leads | foot_traffic | brand_awareness
- target_geography: <city, state, or country>
- website: <url>
- average_order_value: <number, or unknown>
- average_contract_value: <number, for B2B, or n/a>
- sales_cycle_days: <number, for B2B, or n/a>
- monthly_budget: 8000

## Competitors
1. <name> — <url>
2. <name> — <url>
3. <name> — <url>

## Brand voice
<Two to four sentences. If undefined, write "UNDEFINED — flag to client" so agents
know not to guess.>

## What they sell
<Plain description of products or services and who buys them.>

## Known constraints
<Regulatory limits, claim restrictions, seasonality, inventory constraints,
approval requirements.>

## Account ownership
<One line per platform: who owns the account, and how we access it.
This drives credential resolution and, more importantly, what the client
keeps if they leave.>

| Platform       | Owner  | Access route                          | Portable on exit |
| -------------- | ------ | ------------------------------------- | ---------------- |
| Google Ads     | client | linked to our MCC 123-456-7890        | yes              |
| Meta Ads       | agency | our Business Manager, we created it   | NO - see below   |
| GA4            | client | our login granted Viewer              | yes              |
| Search Console | client | our login granted Full user           | yes              |
| Klaviyo        | client | API key issued to us                  | yes              |

## Data portability note
<Required whenever any row above says the agency owns the account.
Example: "We own the Meta ad account. If this client leaves, their pixel
history, custom audiences, and learning phase data stay with us unless we
transfer the account. Raise transfer terms at contract renewal.">
```

Record ownership at onboarding, not at offboarding. An agency-owned ad account is a
real commercial asset and a real point of friction on exit — clients who discover at
termination that they cannot take their conversion history with them do not stay quiet
about it. Where the client owns the account and grants access, say so; it is a selling
point worth making explicit.

`primary_goal` determines which efficiency metric APEX optimises. `online_sales` uses ROAS;
everything else uses cost per qualified lead or cost per action. Never mix the two.

## clients/<slug>/plan.md

```markdown
# Plan — <Business name>

- tier: FREE | STARTER | GROWTH | SCALE | AGENCY
- monthly_fee: 179
- operating_mode: managed | review
- active_agents: [APEX, NOVA, PULSE, SPARK, ECHO, CANVAS]
- started: 2026-03-14
- status: active | paused | cancelled
- guarantee: none | roas_20pct_90day
- guarantee_baseline: 2.8
- guarantee_deadline: 2026-06-14

## Approval overrides
<Any client-specific gate that is stricter than the plugin default.
Example: "All email copy requires legal review before sending.">
```

## clients/<slug>/budget.json

See `SKILL.md`. Allocation fractions must sum to 1.0 across active channels. `hard_cap` is the
number no allocation total may exceed; it may be lower than `monthly_budget` if the client is
ramping.

## clients/<slug>/metrics/metrics-<YYYY-MM>.csv

One row per month. Columns, in order:

```
month,blended_roas,attributed_revenue,ad_spend,organic_sessions,organic_conversions,
email_revenue,sms_revenue,leads,qualified_leads,cost_per_qualified_lead,
ai_citation_share,churn_risk_score
```

Leave a cell empty when the number is genuinely unavailable. Never write a zero to mean unknown —
zero is a measurement and will corrupt every trend calculation downstream.

**The three lead columns are populated by SIFT**, from the client's outbound prospecting
campaigns, via `digest-pipeline.py --write-metrics`:

- `leads` — form responses received this month for campaigns owned by this client.
- `qualified_leads` — of those, the ones SIFT scored `qualified`. Once the client starts marking
  leads `accepted` or `rejected` in `leads.csv`, prefer their verdict over SIFT's: the client's
  judgement of a lead is the only one that predicts revenue.
- `cost_per_qualified_lead` — `pipeline-config.json.cost_model.monthly_prospecting_cost` divided
  by `qualified_leads`. **Leave this empty when `monthly_prospecting_cost` is `null`.** Apollo
  credits, mailbox and tooling all cost money; a campaign that reports a cost of zero is claiming
  free leads, which is the single most misleading number this pipeline could produce.

Writers must **upsert by header**, not append blind: read the existing header, add any missing
columns, and rewrite the row for that period. `digest-exports.py` currently writes a narrower
header than the one above, so a blind append would produce two incompatible row shapes in one
file.

## clients/<slug>/leads.csv

Qualified prospecting leads handed to this client. Written by SIFT; the `status` column is
maintained by whoever is working the leads.

```
lead_id,campaign_id,received_at,company,contact_name,email,title,website,
budget_band,timeline,score_total,verdict,status,handoff_at,notes
```

`status` ∈ `new | delivered_to_client | accepted | rejected | won | lost`.

`accepted` and `rejected` record the **client's** verdict, not the agency's score. That
distinction is what keeps `qualified_leads` honest over a few months: a scoring model that the
client keeps rejecting is a scoring model that is wrong, and this column is how you find out.

Full field definitions for the campaign side live in
`../../run-prospecting-campaign/references/campaign-schema.md`.

## clients/<slug>/activity-log.md

Append-only, newest first. One line per action.

```
2026-08-04 | APEX  | Shifted $400 from FLUX to PULSE Shopping | +18% blended ROAS expected by 2026-08-25
2026-08-04 | PULSE | Added 14 campaign-level negatives in Non-Brand | $340/mo waste recovered
2026-08-02 | NOVA  | Published 2 articles in running-shoes cluster | ranking check due 2026-09-01
```

Never rewrite or delete history. This log is what makes month-six reporting credible.

## clients/<slug>/approvals.md

```markdown
# Open approvals — <Business name>

## 2026-08-04 — Raise monthly budget from $8,000 to $11,000
- Requested by: APEX
- Reason: PULSE Shopping is converting at 4.2x ROAS and is budget-limited 71% of the day
- Expected impact: approximately $12,600 additional attributed revenue per month
- Risk: efficiency typically declines 10–15% when scaling this fast
- Reversal: revert allocation, takes effect same day
- Status: PENDING

## 2026-07-28 — Send winback campaign to 4,200 lapsed subscribers
- Requested by: ECHO
- Status: APPROVED 2026-07-29 by GM — sent 2026-07-30
```

Move resolved items to the bottom with the decision, decider, and date. Never delete them.

## portfolio/roster.csv

```
slug,business_name,tier,monthly_fee,status,started,last_review,blended_roas,
roas_trend,churn_risk,churn_reason,open_approvals
```

`churn_risk` is `low | medium | high`. `churn_reason` must be a specific observed fact, not a
score restated — "ESP disconnected 12 days, email revenue at zero" rather than "engagement down".
