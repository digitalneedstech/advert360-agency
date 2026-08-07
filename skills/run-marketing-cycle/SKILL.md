---
name: run-marketing-cycle
description: >
  This skill should be used to run a marketing cycle for a client — when the user says "run the
  weekly cycle", "run the monthly cycle for Momentum Store", "what should we do for this client this
  week", "kick off the agents", or asks for a cross-channel plan. Dispatches the channel agents, then
  APEX, and produces the client-facing summary.
metadata:
  version: "0.1.0"
---

# Run a marketing cycle

Orchestrate the ten agents through one full pass for a client. This is the plugin's main workflow.

Load `advert360-core` and `efficient-operation` first. Read the client's `plan.md` to learn the
tier, active agents, and operating mode before dispatching anything.

A cycle is the most expensive operation in this plugin. Steps 1 and 2 below exist to keep it cheap;
do not skip them.

## Order of operations

The sequence matters. Channel agents must run before APEX, because APEX reconciles their briefs.
CANVAS runs after the channel agents, because it works from their creative requests.

**0. Harvest prospecting responses.** If the client owns any outbound campaign, do this before
anything else — a lead that sat unread for a week is the most expensive thing in this workflow.

Look for campaign folders under `pipeline/campaigns/` whose `campaign.json` has
`owner == <slug>` and status `sending` or `complete`. For each, poll the Forms API from
`last_response_pull.index` onward — never the whole form — and pipe the raw result in:

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/pipeline/run.sh" ingest-responses.py <workspace>/pipeline/campaigns/<id>
```

If it reports `new: 0`, say so in one line and move on. Otherwise dispatch `sift-lead-qualifier`
for that campaign, then refresh the digest and the lead metrics:

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/pipeline/run.sh" digest-pipeline.py \
    <workspace>/pipeline/campaigns/<id> --write-metrics <workspace>/clients/<slug> --period YYYY-MM
```

Skip this stage entirely for a client with no campaigns. Agency-owned campaigns are harvested by
`agency-portfolio-review`, not here.

**1. Preflight — check the data, then digest it.** Expect fresh CSVs to already be in
`clients/<slug>/data/`, put there by a scheduled fetch running on the operator's own machine. Do not
run `fetch-all.py` from this session: this shell is an isolated VM without the operator's environment
variables, so credential references cannot resolve, and platform tokens should not be reachable from a
session that keeps transcripts.

If data is stale and the operator has API access configured, tell them to run the fetch locally:

```bash
python3 <plugin>/scripts/fetch-all.py <workspace> <slug> --period YYYY-MM
```

Then list `clients/<slug>/data/` with `ls -la` to check what arrived and when — do not `Read`
any of it — then digest what is there:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/digest-exports.py" <workspace>/clients/<slug> --period YYYY-MM
```

If the fetch reports partial failure, name the missing sources in the cycle summary. Do not analyse
three of five channels and present it as a full review.

This produces `cycle-context.md` and a metrics snapshot in seconds and costs no context. If exports
are missing or older than the cycle period, list exactly what is missing and ask whether to proceed
on stale data or wait. Do not silently analyse last month's numbers and present them as current —
this is the most damaging failure mode available in this workflow.

**2. Triage — decide which agents actually run.** Read `cycle-context.md` and the previous cycle's
APEX brief. Then dispatch an agent only if at least one holds:

- a fresh export arrived for its channel since its last brief
- APEX gave it a directive last cycle
- its channel has an open issue or a flagged metric
- it has not been reviewed in over 30 days

Skip the rest and say so in the summary. A weekly cycle normally runs two to four agents; if you are
running nine, triage was skipped. On weekly cycles also skip PRISM's baseline and NOVA's technical
audit — they measure things that move over months.

**3. Dispatch the surviving channel agents in parallel.** Launch them in a single message with
multiple tool calls so they run concurrently: `nova-seo`, `pulse-search-ads`, `spark-social-ads`,
`flux-shortform-ads`, `link-b2b-ads`, `echo-email`, `halo-sms-push`, `prism-ai-search`. Only those
in `active_agents` that survived triage.

Give each one the client slug, the cycle date, and an instruction to read `cycle-context.md` rather
than the workspace at large. Use `sonnet` for channel analysis unless the client is high-value
enough to justify more.

**4. Run CANVAS.** Once the channel briefs land, dispatch `canvas-creative` with the creative
requests the channel agents raised. Skip it if no agent requested creative.

**5. Run APEX.** Dispatch `apex-orchestrator` last. It reads every brief, reconciles conflicts,
and produces the reallocation plan and client summary. Use `opus` on monthly cycles where budget
actually moves; `sonnet` on weekly checks that usually confirm nothing changed.

**6. Reconcile and write state.** Update `budget.json` with APEX's allocation if it passed the
gates. Append every action to `activity-log.md`. Move every gated item into `approvals.md`.
Update the client's row in `portfolio/roster.csv`. If stage 0 produced qualified leads, confirm
they landed in `clients/<slug>/leads.csv` and that the `leads`, `qualified_leads` and
`cost_per_qualified_lead` columns in this period's metrics snapshot were written.

**7. Report to the user.** In chat, give a short summary: the verdict, the two or three decisions
that matter, and the approvals waiting on them. Link the brief files. Do not paste whole briefs
into chat — the user can open them.

## Cycle types

**Weekly.** Performance check and tactical adjustment. Channel agents review their own data, APEX
reallocates only if a channel is clearly broken. Skip PRISM and the technical audit portion of
NOVA — they measure on a monthly-or-longer cadence and weekly readings are noise. Expect two to four
agents to run, not nine.

**Monthly.** Full pass including NOVA's technical audit, PRISM's citation baseline, budget
reallocation, and the client report. Run `client-report` afterwards.

## Conflict handling

Channel agents will contradict each other — PULSE wanting more budget while APEX sees better
efficiency in SPARK is normal and healthy. When it happens:

- State the disagreement explicitly in the cycle summary rather than smoothing it over
- Let APEX decide with stated reasoning
- Never average conflicting recommendations into a compromise neither agent proposed

## Gates

Four actions always stop for human approval, in both operating modes: pushing anything to a live
external system, raising total spend, shifting more than 20% of a channel's allocation, and pausing
a channel. In `review` mode every deliverable also waits.

When something hits a gate, write it to `approvals.md` and say clearly in chat that it is pending.
Never report a gated action as completed. If the user asks why something did not happen, point at
the gate rather than apologising vaguely.

## If there is no data

A cycle with no fresh data is still worth running, but the honest output is an instrumentation plan
rather than an optimisation plan. Say that directly: "There is not enough data to optimise. Here is
what to instrument this cycle." Producing confident-sounding recommendations from nothing is the
failure mode that ends client relationships.

## Cost discipline

- Never `Read` a file in `data/`. The digest script exists for this.
- Never `Read` `responses.csv`, `leads.csv` or `contacted.csv` either. SIFT reads the new response
  rows only; everyone else reads `campaign-context.md`.
- Each agent reads `cycle-context.md`, not the whole workspace. Nine agents reading the same five
  files is paying nine times for one thing.
- Read only the current cycle's briefs. History stays on disk.
- Report the verdict and the file paths in chat, not the brief contents. Pasting a brief you just
  wrote pays for it twice.
- If the user asks for a light cycle, follow the light-cycle procedure in `efficient-operation`.

See `efficient-operation` for the full rule set and the measured savings.
