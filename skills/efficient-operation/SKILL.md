---
name: efficient-operation
description: >
  This skill should be used to keep ADVERT360 running cheaply — when the user says "this is using
  too many tokens", "reduce the cost", "why is this so expensive", "run a light cycle", "keep it
  cheap", or asks about token usage, context limits, or long-running cost. Also load it before any
  full marketing cycle, because the cycle is the expensive operation.
metadata:
  version: "0.1.0"
---

# Operate efficiently

Running ten agents across many clients gets expensive fast. Cost here is driven almost entirely by
how much text enters a model's context, not by how many agents run. Apply these rules in order of
impact — the first one is worth more than all the others combined.

## Rule 1 — Never read a raw export into context

This is the single biggest waste and the easiest to avoid. A Google Ads search terms report is
routinely 5,000 to 100,000 rows. Reading one costs tens of thousands of tokens and tells a model
nothing that the aggregate would not.

**Do the arithmetic in Python, where rows are free.** Run the bundled digest script before any
agent touches client data:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/digest-exports.py" <agency-workspace>/clients/<slug> --period YYYY-MM
```

It reads every CSV and TSV in the client's `data/` folder and writes `cycle-context.md` — totals,
derived ROAS/CPA/CTR/CVR, top groups by spend and by revenue, and a zero-conversion waste table.
It also appends a row to `metrics/metrics-<period>.csv`.

Measured on a realistic export set of 5,800 rows across four files: 368 KB of raw CSV became a
5 KB digest. That is roughly 92,000 tokens reduced to 1,300 — a **72x reduction**, with no loss of
anything a decision depends on.

Standard library only, so it runs anywhere with Python 3.8+. No installs.

**Never use `Read` on a file in `clients/<slug>/data/`.** If an agent needs a slice the digest does
not contain, re-run the script with different `--top` or `--period` values, or write a short one-off
script. Both cost a fraction of reading the file.

## Rule 2 — Build the shared context once, not nine times

Nine channel agents each independently reading `profile.md`, `plan.md`, `budget.json`, three months
of metrics, and `agency.md` means paying for the same content nine times.

Instead, the `run-marketing-cycle` preflight assembles one compact digest and each agent reads only
that plus its own channel section. Pass the client slug and the cycle date to each agent and let it
read `cycle-context.md` — not the whole workspace.

Keep `cycle-context.md` under about 1,500 words. If it grows past that, the digest script's `--top`
value is too high.

## Rule 3 — Do not run agents that have nothing to do

Dispatching all nine channel agents every week is the second largest waste. Triage first:

- **Run an agent** when its channel has fresh data, an open issue, a directive from APEX's last
  cycle, or has not been reviewed in over 30 days.
- **Skip it** when no new export has arrived since its last brief, or the channel is inactive on
  the client's tier. Say in the summary that it was skipped and why — a skipped agent is a
  deliberate decision, not an omission.

Typical weekly cycle: two to four agents. Typical monthly cycle: all active agents. A weekly cycle
running nine agents usually means the triage step was skipped.

Also skip on cadence grounds. PRISM's citation baseline and NOVA's technical audit measure things
that move over months; running them weekly buys noise at full price.

## Rule 4 — Match the model to the work

Pass a model override when dispatching an agent rather than accepting the default everywhere.

| Work | Model | Why |
| --- | --- | --- |
| APEX on a monthly cycle | `opus` | Cross-channel budget judgment with real money at stake |
| APEX on a weekly check | `sonnet` | Usually confirming that nothing changed |
| Channel analysis and diagnosis | `sonnet` | The bulk of the work |
| Copywriting and creative | `sonnet` | Output quality is client-visible |
| Formatting, table building, file shuffling | `haiku` | Mechanical |
| Anything a script can do | no model | Free. Prefer this whenever the task is arithmetic. |

## Rule 5 — Cap what gets written and read back

Long briefs cost tokens to write and cost again every time another agent reads them.

- Channel brief: under 800 words. The evidence tables come from the digest, not restated prose.
- APEX brief: under 1,000 words.
- Read only the **current cycle's** briefs. Historical briefs stay on disk unless a question needs them.
- Read `activity-log.md`'s most recent 30 days, not the whole file. Use `head -40` rather than `Read`.
- When a log passes about 500 lines, move older entries to `activity-log-archive-<year>.md`.

## Rule 6 — Do not restate data in chat

The expensive habit is pasting whole briefs into the conversation after writing them to disk, which
pays for the same content twice. Report the verdict, the two or three decisions that matter, and the
file paths. The user opens the file if they want the detail.

## Rule 7 — Batch parallel agents in one dispatch

When several channel agents run, launch them in a single message with multiple tool calls. They run
concurrently and none of them accumulates the others' output in its context. Sequential dispatch is
slower and each later agent may inherit earlier context it does not need.

## Running a deliberately light cycle

When the user asks for a cheap pass:

1. Run the digest script
2. Read `cycle-context.md` and `plan.md` only
3. Dispatch at most the two channels with the largest spend, on `sonnet`
4. Skip CANVAS unless creative was explicitly requested
5. Run APEX on `sonnet`, or skip it entirely if no reallocation is warranted
6. Report in chat without writing a full brief set

Say that it was a light cycle and what was skipped, so nobody mistakes it for a full review.

## What not to sacrifice

Efficiency must not become dishonesty. Never skip reading a file and then state a number from it as
though you had. Never let a brief get short by dropping the bad news. The correct cheap output is
"three channels reviewed, six skipped, here is why" — not a confident summary of work that did not
happen.
