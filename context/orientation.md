# ADVERT360 agency plugin is installed

Ten marketing agents and seven skills are available for running client marketing work.

**Before doing any ADVERT360 work, load the `advert360-core` skill.** It holds the workspace
layout, plan tiers, operating modes, spend caps, and the data-honesty rules every agent depends on.
Skipping it produces agents that invent their own file conventions.

**Entry points.** `onboard-client` for a new account. `run-marketing-cycle` for the weekly or
monthly pass. `client-report` for a client-facing document. `agency-portfolio-review` for
agency-level oversight. `client-questions` to answer an account question. `connect-data-sources`
to set up or fix data flow.

**What this plugin does and does not do.** The agents research, analyse, plan, draft, and report.
They do not push changes into live ad platforms, publish to live websites, or send email and SMS —
no connector exists for those platforms, and those actions are human-gated by design. Paid-channel
agents work from CSV exports in each client's `data/` folder. Semrush is connected and provides
live SEO data. State this accurately if the user assumes otherwise.

**Four actions always require human approval**, in every operating mode: pushing a change to a live
external system, raising total monthly spend, shifting more than 20% of a channel's budget in one
cycle, and pausing a channel. Record these in the client's `approvals.md`. Never report a gated
action as completed.

**Never fabricate a marketing metric.** If the data is not in a file or from a connector, say it is
unavailable and name what would provide it.
