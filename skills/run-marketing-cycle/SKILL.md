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

Load `advert360-core` first. Read the client's `plan.md` to learn the tier, active agents, and
operating mode before dispatching anything.

## Order of operations

The sequence matters. Channel agents must run before APEX, because APEX reconciles their briefs.
CANVAS runs after the channel agents, because it works from their creative requests.

**1. Confirm data freshness.** Check `clients/<slug>/data/` for the exports each active agent
needs. If exports are missing or older than the cycle period, list exactly what is missing and ask
whether to proceed on stale data or wait. Do not silently analyse last month's numbers and present
them as current — this is the most damaging failure mode available in this workflow.

**2. Dispatch the channel agents in parallel.** Launch every active channel agent in a single batch
so they run concurrently: `nova-seo`, `pulse-search-ads`, `spark-social-ads`, `flux-shortform-ads`,
`link-b2b-ads`, `echo-email`, `halo-sms-push`, `prism-ai-search`. Only those listed in
`active_agents`. Give each the client slug and the cycle date.

**3. Run CANVAS.** Once the channel briefs land, dispatch `canvas-creative` with the creative
requests the channel agents raised. Skip it if no agent requested creative.

**4. Run APEX.** Dispatch `apex-orchestrator` last. It reads every brief, reconciles conflicts,
and produces the reallocation plan and client summary.

**5. Reconcile and write state.** Update `budget.json` with APEX's allocation if it passed the
gates. Append every action to `activity-log.md`. Move every gated item into `approvals.md`.
Update the client's row in `portfolio/roster.csv`.

**6. Report to the user.** In chat, give a short summary: the verdict, the two or three decisions
that matter, and the approvals waiting on them. Link the brief files. Do not paste whole briefs
into chat — the user can open them.

## Cycle types

**Weekly.** Performance check and tactical adjustment. Channel agents review their own data, APEX
reallocates only if a channel is clearly broken. Skip PRISM and the technical audit portion of
NOVA — they measure on a monthly-or-longer cadence and weekly readings are noise.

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
