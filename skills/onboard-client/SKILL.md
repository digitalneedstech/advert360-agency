---
name: onboard-client
description: >
  This skill should be used when adding a new client to the agency — when the user says "onboard
  a new client", "set up an account for this business", "add Bloom Skincare to the roster", "new
  client intake", or asks what information is needed to start a client. Runs the five-step intake and
  creates the full client workspace.
metadata:
  version: "0.1.0"
---

# Onboard a client

Run a five-step intake, then create the client workspace and produce a first-90-days plan.

Load `advert360-core` first for the workspace conventions. Do not invent a folder layout.

## Onboarding from a qualified prospecting response

If this client came from an agency-owned outbound campaign, SIFT has already collected part of
Step 1. Read their row in the campaign's `responses.csv` and `scored.csv` first.

The form supplies `company`, `website`, `primary_goal`, `budget_band`, `timeline`,
`current_channels` and `decision_role`. `primary_goal` uses the same four values as `profile.md`,
so it drops straight in.

**Confirm these rather than assuming them, and confirm them rather than re-asking.** "You
mentioned leads as the main goal and roughly $5–15k a month — still right?" respects the two
minutes they already gave you and catches the case where a form was filled in by someone junior.
Then ask only for what the form does not cover: competitors, geography, AOV or ACV, and brand
voice.

Everything else below applies unchanged.

## Step 1 — Business profile

Gather, asking in one batch rather than one question at a time:

- Business name and website
- Industry
- Primary goal: online sales, leads, foot traffic, or brand awareness
- Monthly ad budget and the agency fee tier
- Top three competitors with URLs
- Target geography
- Average order value, or average contract value and sales cycle length for B2B
- Brand voice — ask for two or three examples of copy they like from their own material

Do not proceed on guesses for `primary_goal` or `target_geography`. Every downstream agent branches
on those two fields, and getting them wrong invalidates the whole first cycle. If the client is
unsure about brand voice, record `UNDEFINED — flag to client` rather than inventing one.

## Step 2 — Data sources

For each category the client's tier uses, establish how data will arrive. Read `CONNECTORS.md` and
`agency.md` for what is available.

Be direct about the current reality. Semrush is a live connector. Google Ads, Meta, GA4, Search
Console, and Klaviyo or Mailchimp are pulled by the read-only fetch layer once `credentials.json` is
configured — check whether it exists at the workspace root and whether this client's ids are mapped.
TikTok, LinkedIn, and SMS platforms are manual export.

Nothing pushes changes to a live platform in either case. Say this plainly during onboarding — a
client who discovers in month two that execution is human will feel misled.

For each source record: category, how it arrives (connector, API fetch, or manual export), who
provides it, and on what cadence. Write the result into `profile.md` under `## Data sources`.

**Then establish who owns each platform account.** Ask explicitly for every platform, and do not
assume — this determines both how credentials resolve and what the client keeps if they leave.

- **Client owns it, grants the agency access.** The normal and cleaner arrangement. Google Ads
  accounts get linked to the agency MCC; Meta ad accounts get shared into the agency Business
  Manager; GA4 and Search Console grant the agency's login a role. Credentials resolve from the
  agency defaults in `credentials.json` and only the account id varies.
- **Agency owns it.** Common when the agency created the account for a client with no prior
  presence. Works identically for fetching, but the client cannot take conversion history, pixel
  data, custom audiences, or algorithmic learning with them on exit unless the account is
  transferred.
- **Client owns it and will not link to the agency's manager account.** Happens with enterprise
  clients and with agencies-of-record arrangements. Needs that client's own credentials under
  `credentials.json` → `<source>.clients.<slug>`, which override the agency defaults key by key.

Write the result into `profile.md` under `## Account ownership` using the table in
`advert360-core/references/client-workspace-schema.md`. Where the agency owns anything, add the
data portability note — and raise it with the client now rather than at termination. A client who
learns at exit that their conversion history is not theirs will say so publicly.

## Step 3 — Budget allocation

Propose a starting allocation. Do not use a fixed template — reason from the client's situation:

- E-commerce with existing search demand: weight paid search and shopping heaviest
- E-commerce in a new or visual category: weight paid social heaviest
- Local services: weight paid search and local SEO, minimal paid social
- B2B with contract value above roughly $15,000: weight B2B social and search, long payback window
- Any client with an email list over about 2,000 and no lifecycle flows: fund ECHO first, it is
  almost always the cheapest revenue available

Always reserve 5–10% for NOVA and PRISM even when the client wants everything in paid. Say why:
paid spend stops working the day it stops, organic compounds. If the client refuses, record the
decision in `profile.md` rather than arguing twice.

Write `budget.json`. Validate the fractions sum to 1.0.

## Step 4 — Operating mode

Recommend `review` mode for the first two cycles regardless of what the client asks for, then
`managed`. Explain the reason: the first cycles are where the agency learns the client's judgement
and the client learns to trust the output. Skipping review mode is how accounts get damaged in
week one.

Record the mode and any client-specific approval overrides in `plan.md`.

## Step 5 — Create the workspace and the first plan

Create the full directory structure and write `profile.md`, `plan.md`, `budget.json`, an empty
`activity-log.md`, and an empty `approvals.md`. Add a row to `portfolio/roster.csv`.

**Then append the client's domain to `pipeline/suppression.csv`** with
`entry_type=domain`, `reason=existing_client`, if the outbound pipeline exists in this workspace.
One line, and it is the only thing preventing a future prospecting campaign from cold-emailing
your own client. That mistake is not recoverable by apologising.

Then produce `clients/<slug>/briefs/onboarding-plan-<YYYY-MM-DD>.md` covering:

- **What we know and what we are missing** — be explicit about the gaps, they are the first
  cycle's real work
- **First 30 days** — audits and instrumentation, per agent. The first month is measurement, not
  optimisation. Say so; clients who expect week-one results need recalibrating now, not later.
- **Days 30–90** — what optimisation begins once baselines exist
- **What the client must supply** — dated list, each item with what breaks without it
- **Honest expectation setting** — paid channels can show movement in 2–4 weeks; SEO and AI search
  take 3–9 months. Never soften this.

Finally, launch the audit pass: run each active channel agent once against whatever data exists so
the client's first brief set is populated. Where an agent has no data, its brief should say exactly
what it needs.
