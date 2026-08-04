---
name: client-report
description: >
  This skill should be used to produce a client-facing performance report — when the user says
  "generate the monthly report for this client", "send them their report", "build the performance
  deck", "weekly pulse for Bloom Skincare", or asks for something to show a client. Produces a PDF or
  spreadsheet from the client's briefs and metrics.
metadata:
  version: "0.1.0"
---

# Build a client report

Turn a cycle's briefs and metrics into a document the client will actually read.

Load `advert360-core` for conventions. Read the **current cycle's** briefs in
`clients/<slug>/briefs/`, `clients/<slug>/metrics/` for the trend, and the recent portion of
`activity-log.md` for what was done.

Do not read historical briefs, and never read raw exports from `data/` — the numbers you need are
already in `metrics/metrics-*.csv` and `cycle-context.md`. Building a report is mostly formatting;
dispatch it to `haiku` once the content is assembled.

For the output file itself, read the `pdf` skill for a PDF, `xlsx` for a spreadsheet, or `docx`
for an editable document. Ask which format the client expects if `profile.md` does not record it.

## What the client cares about

Business owners care about three things in this order: did I make money, what did you do, and what
happens next. Structure the report that way. Channel-level detail is supporting evidence, not the
headline.

## Structure

**1. The number.** Revenue attributed, spend, and blended ROAS for the period, with the change from
last period in both percentage and dollars. Percentages alone are meaningless to most owners — "ROAS
up 18%" lands far weaker than "up 18%, which is $4,200 more revenue on the same spend".

**2. Plain-language verdict.** Three to five sentences. What happened and why. Use APEX's
client-facing summary from its brief; it is written for this. No acronyms, no jargon, no channel
names the client has not learned.

**3. What we did.** Pull from `activity-log.md`. Group by channel, write in plain English, and pair
each action with its result or its review date. "Cut 14 wasteful search terms, recovering $340 a
month" — not "optimised negative keyword lists".

**4. Channel detail.** One short section per active channel: the two or three numbers that matter,
the trend, and one sentence of interpretation. Skip channels with nothing to report rather than
padding.

**5. What is next.** APEX's directives, translated into outcomes the client understands.

**6. What we need from you.** Anything blocked on the client, dated, with the cost of delay stated.
This section is why clients supply exports on time.

## Reporting rules

- **Report losses.** A channel that underperformed goes in the report with the diagnosis and the
  fix. Agencies that only report wins lose the account in month six when the client checks their
  own numbers.
- **State the attribution model** wherever you present attributed revenue. Read
  `advert360-core/references/metrics-definitions.md` for the caveats that must accompany each metric.
- **Never sum platform-reported ROAS across channels.** It double-counts. Use blended ROAS from
  analytics and say so.
- **Flag figures below the significance floor** — under 30 conversions or 14 days. A number
  presented without that caveat invites the client to act on noise.
- **Set the right time horizon.** SEO and AI search results belong on a 3–9 month trend line, not
  in a month-over-month comparison. Show them as trend charts.
- **No invented numbers.** If a metric is unavailable, the report says it is unavailable and why.
  Never interpolate to fill a table.

## Guarantee tracking

If `plan.md` records `guarantee: roas_20pct_90day`, include a section comparing current blended ROAS
against `guarantee_baseline` with days remaining until `guarantee_deadline`. Report it accurately
even when the agency is going to owe a free month. Getting caught fudging this is unrecoverable.

## Delivery

Save to `clients/<slug>/reports/<YYYY-MM>-performance.<ext>`. Present the file to the user. Never
send it to the client directly — delivery is a human action.
