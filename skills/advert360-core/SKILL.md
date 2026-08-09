---
name: advert360-core
description: >
  This skill should be used whenever working with ADVERT360 client accounts, agent briefs, or the
  agency workspace — including when the user says "set up my agency workspace", "which agents run
  for this client", "where do I put the exports", asks about operating modes, spend caps, plan
  tiers, or when any of the ten ADVERT360 agents needs to know the file conventions and guardrails.
  Load this before running any marketing cycle.
metadata:
  version: "0.1.0"
---

# ADVERT360 operating conventions

Establish and maintain the shared state that all ten agents read from and write to. Every agent
depends on these conventions, so apply them exactly rather than improvising a layout.

## Workspace layout

The agency workspace is a folder on disk. Create it if it does not exist, at the location recorded
by the user (ask once, then record it in `agency.md`).

```
<agency-workspace>/
├── agency.md                    Agency profile, connector map, global defaults and caps
├── clients/
│   └── <client-slug>/
│       ├── profile.md           Business, goals, ICP, geography, competitors, brand voice
│       ├── plan.md              Tier, active agents, operating mode, spend caps
│       ├── budget.json          Monthly budget and per-channel allocation
│       ├── cycle-context.md     Generated digest of this cycle's exports. Read this, not data/
│       ├── activity-log.md      Append-only log, newest entry at top
│       ├── approvals.md         Open items awaiting human sign-off
│       ├── leads.csv            Qualified prospecting leads handed to this client
│       ├── data/                Raw platform exports, named <source>-<YYYY-MM>.csv
│       ├── metrics/             Monthly snapshots, metrics-<YYYY-MM>.csv
│       ├── briefs/              Agent output, <agent>-<YYYY-MM-DD>.md
│       ├── deliverables/        Drafts by type: seo/ email/ sms/ creative/ video/
│       └── reports/             Finished client reports
├── portfolio/
│   ├── roster.csv               All clients: slug, tier, fee, ROAS, churn risk, status
│   └── health-log.md            Cross-client incidents and platform issues
└── pipeline/                    Outbound prospecting. See run-prospecting-campaign.
    ├── pipeline-config.json     Global send caps, sender identity, kill switch state
    ├── suppression.csv          Global do-not-contact. Append-only.
    ├── send-log.csv             Append-only send ledger. Written only by send-gate.py.
    └── campaigns/<campaign-id>/ One folder per campaign
```

Use kebab-case slugs derived from the business name. `Momentum Store` becomes `momentum-store`.

There is no database. These files **are** the system of record. Read them before reasoning and
write to them after acting, or the next cycle starts blind.

## Plan tiers and active agents

Read the tier from `plan.md` and run only the agents it includes. Never produce recommendations
for a channel the client is not paying for.

| Tier    | Active agents                                          |
| ------- | ------------------------------------------------------ |
| FREE    | NOVA (limited: 5 keywords, 2 articles per month)       |
| STARTER | APEX, NOVA, plus one paid channel of the client's choice |
| GROWTH  | APEX, NOVA, PULSE, SPARK, ECHO, CANVAS                 |
| SCALE   | All twelve agents, including SCOUT and SIFT             |
| AGENCY  | All twelve, white-label, unlimited client slots         |

SCOUT and SIFT run outbound prospecting. For a **client-owned** campaign they require SCALE or
AGENCY, like any other channel the client is not otherwise paying for. For an **agency-owned**
campaign — the agency prospecting for its own new clients — tier does not apply, because the
agency is its own customer there.

## Operating modes

Set in `plan.md`. This is the single most important field in the workspace.

**`managed` (default).** Agents analyse, plan, draft, and write freely to the workspace. Four
actions always stop for human approval regardless of mode:

1. Any change pushed to a live external system — publishing content, editing a live campaign,
   sending email or SMS **to a client's own subscribers, customers, or contact list**
2. Any increase to total monthly spend above `monthly_budget` in `budget.json`
3. Shifting more than 20% of a single channel's allocation in one cycle
4. Pausing a channel entirely

**`review`.** Everything above, plus every deliverable and every channel change waits for
approval before it is treated as decided. Use this for new clients and for the first two cycles
of any account.

When an action hits a gate, append it to `clients/<slug>/approvals.md` with the action, the
reason, the expected impact, and the reversal path. Never route around a gate. Never describe a
gated action as done.

**The one carve-out: outbound prospecting.** The agency's own cold outreach sends automatically,
because it is metered by a deterministic gate script rather than by human review of each message.
This does not loosen gate 1. Sending to a *client's* list is still gated in every mode; only cold
prospects sourced into `pipeline/campaigns/` may be contacted this way, only through the
`google-workspace` MCP server, and only within caps that a script — not an agent — enforces. See
`run-prospecting-campaign`.

## budget.json

```json
{
  "monthly_budget": 8000,
  "currency": "USD",
  "hard_cap": 8000,
  "allocation": {
    "PULSE": 0.30, "SPARK": 0.25, "NOVA": 0.10,
    "FLUX": 0.10, "ECHO": 0.03, "HALO": 0.02,
    "PRISM": 0.05, "CANVAS": 0.05, "LINK": 0.10
  },
  "updated": "2026-08-04",
  "updated_by": "APEX"
}
```

Allocations are fractions and must sum to 1.0 across active channels. Validate this on every
write — an allocation that sums to 1.14 silently overspends the client by 14%.

## Data handling — read the digest, never the raw export

Raw platform exports are large. A search terms report is routinely tens of thousands of rows, and
reading one into context costs tens of thousands of tokens to learn what the aggregate already says.

If the agency has API access configured, pull fresh data first — this writes the exports and digests
them in one step:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/fetch-all.py" <workspace> <slug> --period YYYY-MM
```

Otherwise, with exports already in `data/`, generate the digest directly:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/digest-exports.py" <workspace>/clients/<slug> --period YYYY-MM
```

This writes `clients/<slug>/cycle-context.md` — totals, derived ROAS, CPA, CTR and CVR, top groups
by spend and revenue, and a zero-conversion waste table — plus a row in `metrics/metrics-<period>.csv`.
It reduced a realistic 5,800-row export set by 72x in testing.

**Never use `Read` on anything in `clients/<slug>/data/`.** If the digest lacks a slice you need,
re-run the script with different `--top` or `--period` values, or write a short script. Both cost a
fraction of reading the file, and scripts cost no context at all.

Load the `efficient-operation` skill before running a cycle for the full set of cost rules.

## Data honesty rules

These apply to every agent without exception.

- Never state a metric that was not read from a file or a connector. If the data is missing, name
  the missing file and what it would take to get it.
- Never fabricate a statistic, citation, testimonial, review, or competitor number.
- Label estimates as estimates and assumptions as assumptions, every time.
- When a sample is too small to support a conclusion, say the sample is too small. "Hold constant
  and instrument this" is a valid and often correct output.
- Report bad results plainly. An agency that only reports wins is one that gets fired in month six.

## Connector map

Read the connector map from `agency.md` to learn which category resolves to which server. When a
category has no connector, fall back to reading exports from `clients/<slug>/data/`. See
`CONNECTORS.md` at the plugin root for the category list and setup.

Semrush ships connected and serves `~~seo data` for NOVA and PRISM. The ad platforms have no
connector available and run on exported data — say this to the user rather than implying live
platform control.

## Reference material

- `references/client-workspace-schema.md` — full field-level schema for every state file
- `../run-prospecting-campaign/references/campaign-schema.md` — the same, for `pipeline/`
- `references/metrics-definitions.md` — exact definition of every metric, and the attribution
  caveats to state when reporting them
- `../../scripts/digest-exports.py` — the export digest script. Standard library only.
- `../../scripts/fetch-all.py` and `../../scripts/fetch/README.md` — direct API connectivity for
  Google Ads, Meta, GA4, Search Console, Klaviyo and Mailchimp. Read-only.
