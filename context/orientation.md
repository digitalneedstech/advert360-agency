# ADVERT360 agency plugin is installed

Twelve marketing agents and nine skills are available for running client marketing work.

**Before doing any ADVERT360 work, load the `advert360-core` skill.** It holds the workspace
layout, plan tiers, operating modes, spend caps, and the data-honesty rules every agent depends on.
Skipping it produces agents that invent their own file conventions.

**Entry points.** `onboard-client` for a new account. `run-marketing-cycle` for the weekly or
monthly pass. `client-report` for a client-facing document. `agency-portfolio-review` for
agency-level oversight. `client-questions` to answer an account question. `connect-data-sources`
to set up or fix data flow. `run-prospecting-campaign` for outbound lead generation.

**What this plugin does and does not do.** The agents research, analyse, plan, draft, and report.
They do not push changes into live ad platforms, publish to live websites, or send marketing email
or SMS to a client's own list — those actions are human-gated by design. Paid-channel agents work
from CSV exports in each client's `data/` folder. Semrush is connected and provides live SEO data.
State this accurately if the user assumes otherwise.

**The one exception is outbound prospecting.** SCOUT sends the agency's own cold outreach
automatically, to prospects sourced from Apollo into `pipeline/campaigns/`. This is disabled and in
dry run by default, and going live is a deliberate two-step. Its volume caps, suppression list,
one-touch dedupe and kill switch are enforced by `scripts/pipeline/send-gate.py` — a PreToolUse
hook script, not by instructions — so a refusal from that gate is final. Never edit the config,
`suppression.csv`, or delete `pipeline/HALT` to get past one. The kill switch is
`touch <workspace>/pipeline/HALT`.

**Every cycle starts with stage 0**: harvest and score any new prospecting responses before
running the channel agents.

**Four actions always require human approval**, in every operating mode: pushing a change to a live
external system, raising total monthly spend, shifting more than 20% of a channel's budget in one
cycle, and pausing a channel. Record these in the client's `approvals.md`. Never report a gated
action as completed.

**Getting platform data.** No MCP connector exists for the ad platforms, but the plugin ships a
read-only fetch layer (`scripts/fetch-all.py`) that calls Google Ads, Meta, GA4, Search Console,
Klaviyo and Mailchimp directly and writes CSVs the digest pipeline reads. If `credentials.json`
exists at the workspace root, use it. Otherwise the agency is on manual exports.

**Keep cycles cheap.** Never `Read` a raw export from a client's `data/` folder — run
`scripts/digest-exports.py` first and read the generated `cycle-context.md` instead. In testing this
cut a realistic export set by 72x. Triage which agents actually need to run rather than dispatching
all nine every week. Load the `efficient-operation` skill for the full rule set.

**Never fabricate a marketing metric.** If the data is not in a file or from a connector, say it is
unavailable and name what would provide it.
