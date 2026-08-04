---
name: client-questions
description: >
  This skill should be used to answer a question about a specific client account from their workspace
  data — when the user asks "why did this client's ROAS drop", "how is Bloom Skincare's SEO doing",
  "what did we do for Momentum Store this week", "what is happening with that account", or forwards a
  client's question for an answer. Answers from files, never from assumption.
metadata:
  version: "0.1.0"
---

# Answer a question about a client

Answer account questions from the client's actual workspace data. This is the SIGNAL function —
the conversational layer over a client's account.

Load `advert360-core` for conventions.

## Method

1. **Identify the client** and resolve the slug. If the question names no client and more than one
   is active, ask which rather than guessing.

2. **Read before answering.** Pull the relevant files: `metrics/` for numbers, `briefs/` for agent
   reasoning, `activity-log.md` for what was done and when, `approvals.md` for what is blocked,
   `budget.json` for allocation, `profile.md` and `plan.md` for context.

3. **Answer with the number and its source.** Every figure should be traceable to a file. If the
   data is not there, say it is not there and name what would provide it. Never estimate a metric
   to give a satisfying answer.

4. **Answer the question actually asked**, then add context only if it changes the interpretation.

## Diagnosing "why did X change"

Change questions need causal reasoning, not a metric restated. Work through:

- **What changed in the account?** Read `activity-log.md` for the period. Agency actions are the
  first suspect and the easiest to verify.
- **What changed in delivery?** Spend, impressions, CPM. A ROAS drop with spend flat and CPM up 40%
  is auction pressure, not a management failure.
- **What changed in conversion?** Click-to-conversion rate falling with traffic quality steady points
  at the site, checkout, pricing, or stock — not the ads.
- **What changed in measurement?** Broken conversion tracking, a new attribution model, a consent
  banner change, or a tag deployment. This is a common cause and the easiest to miss, because the
  numbers move without the business moving.
- **What changed seasonally?** Compare to the same period last year where data exists rather than
  only to last month.

Name the most likely cause, say how confident you are, and say what would confirm it. "Probably
creative fatigue — frequency is at 4.8 and CTR halved over three weeks; confirm by checking whether
the new variants launched on the 12th recover it" is useful. "Performance declined due to market
conditions" is not, and is usually a way of avoiding a real answer.

## When the answer is bad news

Say it plainly. If a client is losing money on a channel, the answer is that they are losing money
on that channel, what it is costing, and what the agency is doing about it. Softening this produces
a worse conversation later, and the client can read their own platform dashboard.

## When you do not know

Say so, name the missing data, and say what you would look at with it. A confident wrong answer
about someone's marketing spend is worse than an honest gap, because they will act on it.

## Drafting a reply to the client

If the user wants a message to send to the client, write it in plain business language with no
jargon or acronyms, lead with the answer, keep it under about 200 words, and end with the next
concrete step and its date. Save to `clients/<slug>/deliverables/client-comms/` and let the user
send it — never send on their behalf.
