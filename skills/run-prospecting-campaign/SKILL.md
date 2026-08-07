---
name: run-prospecting-campaign
description: >
  This skill should be used to run outbound lead generation — when the user says "find me new
  clients", "build a prospect list", "run an outbound campaign", "cold email these prospects",
  "get leads from Apollo", "set up lead gen for Bloom Skincare", or asks how the prospecting
  pipeline, the send caps, the suppression list, or the kill switch work. Creates the campaign,
  sources from Apollo, stands up the intake form, and runs the metered send.
metadata:
  version: "0.1.0"
---

# Run a prospecting campaign

Outbound lead generation, from an ICP to a scored lead. This is the only part of ADVERT360 that
transmits anything to a stranger, so it is built differently from everything else here: the limits
are enforced by a script, not by these instructions.

Load `advert360-core` first. Read `references/campaign-schema.md` before touching any file under
`pipeline/`.

## Read this before running anything

**The caps in this pipeline are enforced by `scripts/pipeline/send-gate.py`, a PreToolUse hook
that runs on every MCP call.** Not by this skill. If the gate refuses a send, that refusal is
final — do not look for another route, do not edit the config to get past it, and do not report
the send as done. The gate's stderr says exactly what happened and what to do about it.

Three things you must never do, and would be blocked for attempting anyway:

- Delete `pipeline/HALT`. Somebody stopped this pipeline on purpose.
- Remove a row from `pipeline/suppression.csv`. An unsubscribe is permanent.
- Write to `pipeline/send-log.csv`. The gate is its only writer; that is what makes it a ledger
  rather than a number an agent can adjust.

## Run the scripts yourself — never hand the operator a terminal command

Every command in this skill is one **you** run with Bash. The operator asked for a campaign, not
for homework. Do not print a command and tell them to run it; run it, then tell them what happened.

Always go through the runner, never `python3 <script>` directly:

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/pipeline/run.sh" <script.py> [args...]
```

`run.sh` finds an interpreter that actually executes. Calling `python3` directly is a real bug on
Windows, where that name is often the Microsoft Store alias stub: it resolves on PATH, prints
"Python was not found", and exits non-zero without running anything. You would then report a
failure to an operator whose Python is installed and fine.

## Step 0 — preflight. Every time, before anything else.

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/pipeline/run.sh" check-setup.py <workspace>
```

Read-only, takes a second, and reports exactly what is missing or half-done. Run it at the start of
every prospecting request, including ones that only source leads. Setup drifts — a config gets
edited, a kill switch gets left on — and finding out mid-loop wastes the operator's Apollo credits.

**If it reports failures, resolve them before going further.** Translate the output into plain
language, and where you can act, act rather than delegating back:

| Reported | What you do |
| --- | --- |
| Pipeline not set up | Run `pipeline-init.py <workspace>` yourself. Do not ask them to. |
| Sender identity has placeholders | Ask for the three values in one message — sending address, postal address, unsubscribe URL — then write them into `pipeline-config.json` yourself. Explain that the last two are legally required and that the gate enforces them mechanically. |
| Suppression list empty but clients exist | Read `portfolio/roster.csv`, append every client domain with `reason=existing_client`, and say you did it. One line of prevention against an unrecoverable mistake. |
| No working Python, or uv missing | You cannot fix these. Give the exact fix from README steps 1 and 9a, and stop. |
| Kill switch engaged | Report it and ask. Never remove it yourself. |

Never set `enabled: true` to get past this check. That is the operator's decision and it belongs to
a moment when they are paying attention, not to the middle of a task.

If Apollo is not connected, say so plainly — "outbound needs an Apollo account connected; it is
OAuth, so there is no key to hunt for" — point at `connect-data-sources`, and stop. Do not half-run
a campaign.

## Decide the owner, then create the campaign

Every campaign belongs to `agency` or to one client slug, and the choice changes what the form
asks and where a qualified lead goes. Ask if it is not obvious; do not guess.

- **`agency`** — finding clients for the agency itself. The form is a discovery questionnaire and
  qualified responses feed `onboard-client`. Available regardless of tier.
- **`<client-slug>`** — finding leads for a client, against the ICP in their `profile.md`.
  Qualified responses land in `clients/<slug>/leads.csv` and populate the lead columns in their
  metrics snapshot. Requires SCALE or AGENCY tier — check `plan.md` before offering it.

Then create it yourself. **Propose the caps rather than defaulting to them, and start small on a
first campaign** — 50 total at 20 a day. The first run tests the machinery, not the market. Say so:
an operator who blasts 250 cold emails on day one and gets their domain flagged does not get a
second attempt.

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/pipeline/run.sh" pipeline-init.py <workspace> \
    --campaign <objective-slug> --owner agency|<client-slug> \
    --per-day 40 --total 250 --enrich 250
```

The script prints JSON including the derived `campaign_id`. Read the id from that output rather
than constructing it yourself, then write the `objective` into `campaign.json`.

## Lifecycle

`draft → sourced → enriched → form_ready → copy_approved → sending → complete`, with `paused` and
`halted` available at any point. Update `status` in `campaign.json` as each stage lands, so a
resumed session knows where it is.

**1. Draft.** Write the `objective` — one sentence describing what a successful response looks
like. For a client-owned campaign, read their `profile.md` and derive the Apollo query from their
stated ICP, then write the derived query back into `icp.apollo_query` so it stays auditable.

**2. Source.** Dispatch `scout-prospecting` as a subagent. Apollo search is free of email credits,
so this stage costs nothing but tokens — and SCOUT is told how to keep those low. Expect back a
count, not a list.

**3. Enrich.** Search results carry no email addresses; revealing them spends the operator's
Apollo credits. Filter on the free fields first — title, seniority, headcount, geography — and
drop anything already on the suppression list or in `portfolio/roster.csv`. Then enrich only the
survivors, and **say how many you are about to enrich and that it costs credits** before doing it.
The gate caps this at `caps.max_enrichments_per_campaign`.

**4. Form.** SCOUT creates the campaign's Google Form per `references/form-template.md` and records
the ids in `campaign.json`. Responses come from the Forms API; there is no Sheet in this pipeline.

**5. Copy.** SCOUT drafts `outreach.md` per `references/outreach-template.md`, in the brand voice
from the owning profile. **A human should read this before the campaign leaves dry run.** It is
the one artefact here that a stranger will judge the agency on.

**6. Send.** Set `status: sending`. Leave `dry_run: true` and run the full loop first — every
attempt returns `blocked_dry_run`, `contacted.csv` fills correctly, and `send-log.csv` stays
empty. Read the result. Only then go live.

**Going live is a deliberate two-step**, and neither half should be done to unblock a task:

```
pipeline-config.json   "enabled": true
campaign.json          "dry_run": false
```

**7. Harvest.** Responses are picked up by stage 0 of `run-marketing-cycle` (client-owned) or
`agency-portfolio-review` (agency-owned) and scored by `sift-lead-qualifier`. You do not poll
for them here.

## The kill switch

```bash
touch <workspace>/pipeline/HALT
```

Every send stops immediately, mid-loop, whatever any config says. It is the first thing the gate
checks. Remove the file only when the operator says to — and only the operator should remove it.

## What the gate will refuse, and what to do

| Refusal | What it means | What to do |
| --- | --- | --- |
| kill switch engaged | `pipeline/HALT` exists | Ask the operator. Do not delete it. |
| sending is disabled | `enabled` is not `true` | This is the default. Enabling it is the operator's decision. |
| no recipient found | The address could not be parsed from the call | Send one recipient per call, in a field the gate can read. |
| N recipients at once | Batch send attempted | Send individually so each is checked separately. |
| on the suppression list | Unsubscribed, bounced, or a client | Skip the lead. Record `blocked_suppressed`. |
| domain blocked / not allowlisted | `domain-policy.csv` | Skip, or ask the operator to add a rule. |
| already contacted | This person is in the ledger | Skip. One touch per person, across all campaigns, forever. |
| could not be attributed | No campaign matched | The form URL must carry the `campaign_id`, or the lead must be in a `leads.csv`. |
| missing unsubscribe / postal address | Footer incomplete | Use the footer block from `outreach-template.md`. |
| campaign is in dry run | Working as intended | Record `dry_run` in `contacted.csv` and continue the loop. |
| daily / total cap reached | Working as intended | Resume tomorrow, or mark the campaign `complete`. |
| enrichment cap reached | Credit limit | Work with the leads you have, or raise the cap deliberately. |

Record every refusal in `contacted.csv` with its own `send_status` and the gate's text in
`gate_reason`. A campaign that stalls should be diagnosable from the digest without anyone reading
a log.

## Cost discipline

An MCP payload lands in your context before any script can see it — you cannot digest it away
afterwards. So:

- Never `Read` `leads.csv`, `contacted.csv` or `responses.csv`. Run
  `scripts/pipeline/digest-pipeline.py` and read `campaign-context.md`.
- Dispatch SCOUT as a subagent so the Apollo payload dies with its context.
- Page Apollo small and write each page straight to disk without restating the rows.
- Poll responses from the watermark, never the whole form.

See `efficient-operation` Rule 8.

## Honesty

The same data rules apply here as everywhere else in ADVERT360, and they bite harder because the
output goes to a stranger rather than to a client who can correct you. Never invent a detail about
a prospect's business to make an email feel personal. Never report a send as delivered when the
gate refused it. Never describe a campaign as running when it is in dry run — say "dry run, 240
would have sent", every time.

## Reference

- `references/campaign-schema.md` — every file, field and column under `pipeline/`
- `references/outreach-template.md` — the email, the merge fields, the mandatory footer
- `references/form-template.md` — the question set and the fixed response columns
- `../../scripts/pipeline/README.md` — the four scripts and what each is for
