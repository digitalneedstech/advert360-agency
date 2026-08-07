# ADVERT360 — Agency Plugin

Run a digital marketing agency with ten specialist AI agents. APEX orchestrates strategy and
budget; nine channel agents handle SEO, paid search, paid social, short-form video, B2B social,
email, SMS, AI search, and creative. Built for agency operators managing multiple client accounts.

## What this plugin actually does

Read this section before installing. It sets correct expectations.

**It does:** research, audit, diagnose, plan, draft, reallocate budget on paper, and report.
Every agent produces a written brief backed by data, with specific executable instructions.

**It does not:** push changes into live ad platforms, publish to live websites, or send marketing
email and SMS **to a client's own list**. Data flows **in** automatically via the bundled fetch
layer; changes flow **out** only through human approval. That is a deliberate design choice, not
just a technical limit — autonomous unsupervised changes to live ad spend is not something worth
shipping to other agencies.

**It does send its own cold outreach.** The outbound prospecting pipeline sources leads from
Apollo and emails them a link to an intake form, automatically. This is the one thing here that
reaches a stranger, so it is the one thing whose limits are enforced by a script rather than by
instructions — see [Outbound lead generation](#outbound-lead-generation). It ships **disabled and
in dry run**, and turning it on is a deliberate two-step.

**Data access:** Semrush and Apollo are live MCP connectors. Gmail and Google Forms come from a
Google Workspace MCP server you run yourself. Google Ads, Meta, GA4, Search Console, Klaviyo and
Mailchimp are covered by read-only fetch scripts that call their APIs directly. TikTok, LinkedIn,
and SMS platforms are manual export for now.

## Components

**12 agents** (`agents/`)

| Agent | Channel | Responsibility |
| --- | --- | --- |
| `apex-orchestrator` | Cross-channel | Strategy, budget reallocation, conflict resolution. The only agent that moves money. |
| `nova-seo` | Organic search | Keyword research, content planning and drafting, technical audits |
| `pulse-search-ads` | Paid search | Structure, waste elimination, bid strategy, shopping, PMax |
| `spark-social-ads` | Meta | Audience architecture, creative fatigue diagnosis, scaling |
| `flux-shortform-ads` | TikTok / Reels | Channel fit assessment, hook writing, shot-by-shot scripts |
| `link-b2b-ads` | LinkedIn | B2B funnel economics, account targeting, long-cycle measurement |
| `echo-email` | Email | Lifecycle flows, segmentation, deliverability, copy |
| `halo-sms-push` | SMS / push | Compliance, behavioural triggers, frequency discipline |
| `prism-ai-search` | GEO / AEO | AI citation baseline, entity consistency, source gap analysis |
| `canvas-creative` | Creative | Ad copy, creative concepts, landing page structure and copy |
| `scout-prospecting` | Outbound | Apollo sourcing, intake form, outreach copy, the metered send. The only agent that contacts strangers. |
| `sift-lead-qualifier` | Outbound | Scores form responses on ICP fit, budget, timing and authority; routes the qualified ones |

**9 skills** (`skills/`)

- `advert360-core` — workspace conventions, tiers, operating modes, metric definitions. Load first.
- `onboard-client` — five-step intake, workspace creation, first-90-days plan
- `run-marketing-cycle` — dispatches the agents, runs APEX, writes state. The main workflow.
- `client-report` — monthly or weekly client-facing report as PDF, XLSX, or DOCX
- `agency-portfolio-review` — recurring revenue, churn risk, agent health, aged approvals
- `client-questions` — answers account questions from workspace data
- `connect-data-sources` — connector setup and the export workflow
- `efficient-operation` — token and cost discipline. Load before any cycle.
- `run-prospecting-campaign` — outbound lead generation, the send caps, and the kill switch

**4 hooks** (`hooks/hooks.json`)

- `PreToolUse` on `Bash|WebFetch` — blocks any action that would push a change to a live marketing
  system, routing it to human approval instead
- `PreToolUse` on `mcp__.*` — runs `send-gate.py`, the deterministic outbound send gate
- `PreToolUse` on the Google Workspace tools — a second, intent-only check that the recipients are
  cold prospects and not a client's own list
- `SessionStart` — loads plugin orientation so Claude knows the conventions and constraints

**Scripts** (`scripts/`)

- `digest-exports.py` — reduces raw CSV/TSV exports to a compact digest plus a metrics snapshot.
  Measured 72x context reduction on a 5,800-row export set.
- `fetch-all.py` + `fetch/` — read-only API clients for Google Ads (campaigns + search terms), Meta
  (ad-level insights with frequency), GA4 (channels + landing pages), Search Console (queries), and
  Klaviyo or Mailchimp. Writes CSVs the digest pipeline already reads, then digests them.
- `pipeline/` — the outbound pipeline: `send-gate.py` (enforcement), `pipeline-init.py`
  (scaffolding), `digest-pipeline.py` (campaign digest + lead metrics), `ingest-responses.py`
  (watermarked form-response ingest), and `test-send-gate.py` (22 gate acceptance cases).

Both are standard library only. No `pip install`, no vendor SDKs.

## API connectivity

`.mcp.json` only accepts servers speaking the MCP protocol, so a REST endpoint cannot be added there.
The fetch layer solves the same problem with far fewer moving parts:

```bash
python3 scripts/fetch-all.py <workspace> momentum-store --period 2026-08
```

**Keep credentials outside the workspace and run the fetch on your own machine.** Anything in the
workspace folder is readable by whatever has access to it — cloud sync, colleagues, a connected AI
assistant. Account ids there are fine; tokens are not.

```bash
mkdir -p ~/.advert360
cp scripts/fetch/credentials.example.json ~/.advert360/credentials.json
chmod 600 ~/.advert360/credentials.json
export ADVERT360_CREDENTIALS=~/.advert360/credentials.json
```

Write every secret as `${ENV_VAR}` so the file itself holds nothing sensitive. The script audits this
on each run and warns about literal tokens, workspace placement, ungitignored git repos, and loose
file permissions.

Run the fetch as a scheduled task on your machine; let Claude run the *cycle* afterwards against the
CSVs it produced. Claude never sees a credential that way.
Per-client account ids are keyed by client slug, so one config serves the whole roster.

Fastest path — run the wizard once and it handles the config file, the OS credential store, file
permissions, and the scheduling command for your machine:

```bash
python3 scripts/fetch/setup.py
```

**Where to keep credentials: `scripts/fetch/STORAGE.md`.** Four tiers; pick one and stop reading.
Tier 0 is "no credentials at all, use manual exports" — a legitimate choice that costs nothing and
loses no functionality. Tier 2 (OS keychain, via the wizard) suits most agencies.

Setup detail and troubleshooting: `scripts/fetch/README.md`.

**Start the credential applications before writing any code.** Google Ads needs an approved developer
token and Meta needs app review plus business verification — days to weeks each, and they are the long
pole on this integration. The code is ready and waiting.

API versions are configurable. Current defaults are Google Ads `v24`, Meta `v25.0`, Klaviyo revision
`2026-01-15`; both Google and Meta ship majors regularly and sunset old ones, so expect to bump these.

Want agents querying live mid-analysis instead of working from a periodic pull? That needs a real MCP
server. The fetch layer is the cheaper 90% — add the server later if the interactive case justifies it.

**3 MCP servers** (`.mcp.json`)

| Server | Purpose | Auth |
| --- | --- | --- |
| `Semrush` | SEO and competitor data | connector settings |
| `apollo` | Prospect sourcing and contact enrichment | OAuth in your own Apollo account — **no API key to store** |
| `google-workspace` | Gmail send, Google Forms create and read | your own Google OAuth client |

The plugin ships **connectors, never credentials or credits**. Apollo credits bill to your own
plan. `google-workspace` runs [`taylorwilsdon/google_workspace_mcp`](https://github.com/taylorwilsdon/google_workspace_mcp)
via `uvx`, so `uv` must be installed for the outbound pipeline — it is the only server that
covers Gmail send, Forms creation and Forms responses together. Google's own Gmail MCP server
creates drafts but cannot send, and there is no official Forms server at all.

**The server key `google-workspace` is load-bearing.** The second outbound guardrail's matcher is
keyed to it. Renaming it does not break sending; it removes a safety layer, silently.

## Outbound lead generation

The one part of this plugin that transmits to a stranger.

```
Apollo search (free) → filter → enrich within a credit cap → Google Form created per campaign
    → cold email, one recipient per call, through the send gate
    → responses polled from the Forms API → SIFT scores them
    → qualified: agency → onboard-client, client → clients/<slug>/leads.csv + lead metrics
```

State lives in `<workspace>/pipeline/`. Every campaign has an `owner`: `agency` (prospecting for
your own new clients) or a client slug (prospecting for theirs).

### The caps are enforced by a script, not by instructions

This is the design decision that matters. Everywhere else in this plugin a rule is a sentence in a
skill, which is fine when the worst case is a bad recommendation in a markdown file. Cold email
leaves the building and cannot be recalled.

A model can lose an instruction to context truncation, be argued out of it, or be steered by text
sitting inside a lead record it was asked to process. So every limit lives in
`scripts/pipeline/send-gate.py`, a `PreToolUse` command hook that exits non-zero — the one
mechanism a model cannot talk past, because the harness discards the call before the tool runs.

Enforced deterministically: the kill switch, the master enable, per-campaign daily and total send
caps, an agency-wide daily cap, the suppression list, domain allow/block policy, one-touch-per-lead
dedupe across every campaign forever, the presence of an unsubscribe link and a postal address in
the body, the dry-run flag, and the Apollo enrichment cap. `send-log.csv` is the ledger and the
gate is its only writer, so no agent can inflate its own allowance.

**The honest ceiling:** anyone who edits `hooks/hooks.json` disables the gate. No plugin can
prevent that. What this prevents is the realistic threat — a confused, over-eager, or
prompt-injected model.

### Turning it on

Ships `enabled: false` and `dry_run: true`. Install it, walk away, and it sends exactly zero email.
Going live takes two deliberate edits, and there is a dry-run pass in between — see
[Setup Part B](#setup--part-b-outbound-lead-generation-new-in-07) and
[Runbook B](#runbook-b-your-first-outbound-campaign).

**Kill switch:** `touch <workspace>/pipeline/HALT`. Stops every send immediately, mid-loop,
whatever any config says.

### Before you send to anyone

Cold outreach is regulated and the rules differ by jurisdiction. CAN-SPAM (US) requires accurate
headers, a working opt-out and a physical address — the gate enforces the last two mechanically.
GDPR and PECR (UK/EU) are stricter and largely turn on legitimate interest and B2B context. This
plugin gives you the mechanism, not legal advice or compliance. Check what applies to the people
you are contacting.

## Cost control

Running ten agents across many clients could get expensive. Three mechanisms keep it from doing so.

**Exports never enter context.** A Google Ads search terms report is routinely 5,000 to 100,000 rows.
Reading one costs tens of thousands of tokens and reveals nothing the aggregate does not. Instead:

```bash
python3 scripts/digest-exports.py <workspace>/clients/<slug> --period 2026-08
```

The script does the arithmetic in Python, where rows are free, and writes `cycle-context.md` with
totals, derived ROAS/CPA/CTR/CVR, top groups by spend and revenue, and a zero-conversion waste table.
On a test set of 5,800 rows across four files it turned 368 KB of CSV into a 5 KB digest — roughly
92,000 tokens down to 1,300. It handles the usual export mess: preamble rows before the header,
`$1,234.56` formatting, tab-delimited files, and the different column names Google, Meta, TikTok,
LinkedIn, and the ESPs all use.

**Agents are triaged, not all dispatched.** A weekly cycle runs the two to four agents with fresh
data or an open issue, not all nine. Monthly cycles run the full set. Skipped agents are named in the
summary so nothing goes quietly unmanaged.

**Shared context is built once.** The cycle preflight generates one digest that every agent reads,
rather than nine agents each independently reading the same five workspace files.

Ask for "a light cycle" any time you want the cheapest useful pass.

## Upgrading from 0.6.x — does anything change?

**No. If you ignore outbound entirely, nothing about your existing workflow changes.**

Everything added in 0.7.0 is inert until you deliberately switch it on:

| Concern | Reality |
| --- | --- |
| Do my existing cycles behave differently? | No. Stage 0 of `run-marketing-cycle` looks for prospecting campaigns owned by that client, finds none, and skips in one line. |
| Will it email anyone? | No. `enabled: false` and `dry_run: true` ship as defaults, and there is no `pipeline/` folder at all until you create one. |
| Does the new hook slow down or break Semrush? | No. The gate exits in milliseconds on any tool that is not a send or an enrichment, and it is verified to let Semrush calls through even when Python is missing entirely. |
| Do I need Apollo, Google OAuth, or `uv`? | Only for outbound. The unconfigured servers simply do not connect; the ten original agents never reference them. |
| Did the ten existing agents change? | Only `echo-email`, which gained a paragraph telling it *not* to use the prospecting sender for client campaigns. No channel logic was touched. |
| Are the approval gates weaker? | No. All four still apply. Sending to a client's own list is gated exactly as before — the carve-out covers only cold prospects in `pipeline/campaigns/`. |

The one genuinely new requirement is that **a working Python interpreter must be on PATH**, which
this plugin already needed for `digest-exports.py`. See the note in step 1 below.

## Setup — Part A: the core agency (unchanged from 0.6)

Skip to Part B if you already have this working.

### 1. Pick a workspace folder

Choose a folder on your computer for agency data and connect it in Cowork, or point Claude Code at
it. Everything the agents read and write lives here. It is plain markdown, JSON, and CSV — readable
and version-controllable.

**Check Python first.** Everything in `scripts/` needs Python 3.8+:

```bash
python3 --version || python --version
```

If `python3` prints *"Python was not found; run without arguments to install from the Microsoft
Store"*, that is the Windows Store alias stub, not Python. Use `python` in the commands throughout
this README, or disable the alias under **Settings → Apps → Advanced app settings → App execution
aliases**. The send gate detects and works around this automatically; the manual script commands
below do not.

### 2. Create `agency.md`

Ask Claude to set up the agency workspace, or create it by hand. See
`skills/advert360-core/references/client-workspace-schema.md` for the full template. Minimum:

```markdown
# Your Agency Name

- Workspace root: /path/to/agency-workspace
- Default operating mode: managed
- Default currency: USD

## Connector map
- ~~seo data      -> Semrush (connected)
- ~~search ads    -> file ingest
- ~~social ads    -> file ingest
- ~~web analytics -> file ingest
```

### 3. Connect Semrush

Open connector settings and connect Semrush. It is referenced in this plugin's `.mcp.json` and
needs your own Semrush account. Verify it by asking for a domain overview on any site.

### 4. Get platform data flowing

**With API access:** copy `scripts/fetch/credentials.example.json` to `<workspace>/credentials.json`,
fill in what you have, and run `scripts/fetch-all.py`. See `scripts/fetch/README.md`.

**Without it, or for TikTok/LinkedIn/SMS:** configure a scheduled export in each platform and drop the
files into `clients/<slug>/data/` as `<source>-<YYYY-MM>.csv`. Weekly for paid channels, monthly for
analytics. The naming pattern matters — the agents locate files by it, and a misnamed file reads as
missing data.

Either way, run the `connect-data-sources` skill and it will walk you through it.

### 5. Onboard your first client

Ask Claude to onboard a new client. The `onboard-client` skill runs the intake and builds the
workspace.

### 6. Optional — add your own connectors

If your agency runs an internal API wrapper for the ad platforms, add it to `.mcp.json`:

```json
{
  "mcpServers": {
    "Semrush": { "type": "http", "url": "https://mcp.semrush.com/claude/v1/mcp" },
    "our-ads-api": {
      "type": "http",
      "url": "https://internal.youragency.com/mcp",
      "headers": { "Authorization": "Bearer ${ADS_API_TOKEN}" }
    }
  }
}
```

Set `ADS_API_TOKEN` in your environment — never write a credential into a file. Then map it in
`agency.md` and the agents will prefer it over file ingestion for that category.

### 7. Optional — schedule the fetch and the cycles

Ask Claude to fetch data and run the weekly cycle every Monday morning, and the portfolio review every
Friday. This creates scheduled tasks in Cowork. Scheduling is per-user and cannot ship inside a plugin.
`scripts/fetch/README.md` also has a cron example that loops the whole roster.

**Part A is now complete.** The plugin works fully at this point. Everything below is optional.

## Setup — Part B: outbound lead generation (new in 0.7)

Roughly 30 minutes, most of it waiting on Google's OAuth consent screen. Do it once per machine.

### 8. Connect Apollo

Nothing to configure — the official server at `https://mcp.apollo.io/mcp` is already in `.mcp.json`
and uses OAuth, so there is **no API key to store**. Enable it and authorise in the browser with
your own Apollo account.

Credits bill to your plan. Searching is free of email credits; revealing an email address is not.
Verify with: *"search Apollo for 5 marketing directors at UK SaaS companies."*

### 9. Install `uv` and set up Google

Gmail-send and Forms-create come from a community server that runs via `uvx`:

```bash
# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
# Windows
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Then create an OAuth client in your own Google Cloud project:

1. [console.cloud.google.com](https://console.cloud.google.com) → new project.
2. **APIs & Services → Library** → enable **Gmail API** and **Google Forms API**.
3. **OAuth consent screen** → External → add yourself as a test user.
4. **Credentials → Create credentials → OAuth client ID → Desktop app.**
5. Copy the client ID and secret.

Claude Code prompts for both when you enable the plugin and stores them in secure storage, not in
`settings.json`. Scopes needed: `gmail.send`, `forms.body`, `forms.responses.readonly`.

> Keep the server key named exactly `google-workspace`. The second outbound guardrail matches on
> it. Renaming it does not break sending — it silently removes a safety layer.

### 10. Scaffold the pipeline

```bash
python3 <plugin>/scripts/pipeline/pipeline-init.py <workspace>
```

Creates `<workspace>/pipeline/` with sending **disabled**. Now open
`pipeline/pipeline-config.json` and replace the three `TODO` values under `sender_identity`:

```json
"sender_identity": {
  "from_name": "Your Agency",
  "from_address": "growth@youragency.com",
  "physical_address": "Your Agency Ltd, 12 Example Street, Manchester M1 1AA",
  "unsubscribe_url_base": "https://youragency.com/unsubscribe/"
}
```

The last two are **legally required** in cold commercial email and the gate refuses any message
whose body does not contain both strings verbatim. If you host no unsubscribe page, use
`mailto:unsubscribe@youragency.com` and add replies to `suppression.csv` yourself.

### 11. Suppress your existing clients — do this before anything else

```bash
# one line per client domain, plus your own
printf 'bloomskincare.com,domain,existing_client,manual,%s,setup\n' "$(date +%F)" \
  >> <workspace>/pipeline/suppression.csv
```

Cold-emailing your own client is the one mistake here you cannot apologise your way out of.
`onboard-client` adds new clients automatically from now on; existing ones need this once.

### 12. Verify the safety gate actually fires

Do not skip this. A gate that has stopped working looks exactly like a well-behaved agent.

```bash
python3 <plugin>/scripts/pipeline/test-send-gate.py     # expect 22/22 passed
```

Then the live check — with the kill switch on, ask Claude to send a prospecting email and confirm
it is **refused before the tool runs**, not merely declined politely:

```bash
touch <workspace>/pipeline/HALT
# ask Claude to send something; you should see the gate's kill-switch message
rm <workspace>/pipeline/HALT
```

## Running it — step by step

### Runbook A: the weekly cycle (unchanged)

1. Fetch or drop in fresh data → `clients/<slug>/data/`
2. *"Run the weekly cycle for momentum-store"*
3. Read the summary in chat; open the linked briefs if you want detail
4. Action anything sitting in `clients/<slug>/approvals.md`

### Runbook B: your first outbound campaign

Do this once in dry run before you ever send for real.

**1. Create the campaign.**

```bash
python3 <plugin>/scripts/pipeline/pipeline-init.py <workspace> \
    --campaign saas-founders --owner agency \
    --per-day 20 --total 50 --enrich 50
```

Start small — 50 leads, 20 a day. You are testing the machine, not running a campaign.

`--owner agency` finds clients for *you*. `--owner bloom-skincare` finds leads for *them*.

**2. Source the list.** *"Source leads for the saas-founders campaign."* SCOUT queries Apollo and
writes `leads.csv`. Free — no email credits yet. Expect a count back, not a list.

**3. Enrich.** *"Enrich the qualified survivors."* SCOUT filters on free fields, drops anything
suppressed, tells you how many it is about to enrich, then reveals work emails only. **This spends
your Apollo credits.**

**4. Create the form.** *"Create the intake form for this campaign."* Nine questions, fixed schema,
ids recorded into `campaign.json`.

**5. Write the copy.** *"Draft the outreach email."* Then **read it yourself.** This is the one
artefact a stranger will judge your agency on, and it is the step most worth your ten minutes.

**6. Dry run the whole thing.** *"Start sending."* Every attempt returns `blocked_dry_run` and
nothing is transmitted. Check the result:

```bash
python3 <plugin>/scripts/pipeline/digest-pipeline.py \
    <workspace>/pipeline/campaigns/2026-08-agency-saas-founders
```

Read `campaign-context.md`. Merge fields all resolved? Footer present? Counts sensible?

**7. Go live — two deliberate edits.** Neither should ever be made to unblock a task:

```
pipeline/pipeline-config.json    "enabled": true
pipeline/campaigns/<id>/campaign.json    "dry_run": false
```

Send to **one address you own first**. Confirm it arrives, looks right, and that a second attempt
to the same person is refused by the dedupe rule. Then let the loop run.

**8. Harvest.** Responses arrive automatically at stage 0 of the next cycle
(`run-marketing-cycle` for client campaigns, `agency-portfolio-review` for agency ones). SIFT
scores them; qualified agency leads route to `onboard-client`, qualified client leads to
`clients/<slug>/leads.csv`.

**Stop everything, instantly, at any point:**

```bash
touch <workspace>/pipeline/HALT
```

## How to actually get value from this

- **Run agency-owned campaigns first.** You are your own lowest-risk client. If the copy is weak
  or the ICP is wrong, you find out on your own pipeline rather than a paying account's.
- **Trust the disqualified count.** If SIFT disqualifies nine of ten responses, the targeting is
  wrong — that is the finding, and it is worth more than ten weak leads. Fix the Apollo query, not
  the scoring thresholds.
- **Small and slow beats big and fast.** 20 a day from a warm domain outperforms 200 a day from a
  burned one. The caps exist because deliverability is the whole game.
- **Let `cost_per_qualified_lead` do the arguing.** Set `cost_model.monthly_prospecting_cost` and
  outbound becomes directly comparable with paid channels in the same metrics file APEX already
  reads. For a lead-gen client that is the number that decides budget.
- **Sell outbound as a tier upgrade.** SCOUT and SIFT sit at SCALE and AGENCY. A GROWTH client
  whose CPL is climbing has a concrete reason to move up.
- **Read `campaign-context.md`, never the CSVs.** Same discipline as the export digest, same
  reason.

## Usage

Trigger by asking in plain language:

- "Onboard a new client, Bloom Skincare" → `onboard-client`
- "Run the weekly cycle for momentum-store" → `run-marketing-cycle`
- "Why did Maple Legal's ROAS drop?" → `client-questions`
- "Build the monthly report for RushFit" → `client-report`
- "How is the agency doing? Which clients are at risk?" → `agency-portfolio-review`
- "Connect my accounts" → `connect-data-sources`
- "Find me new clients — SaaS founders in the UK" → `run-prospecting-campaign`
- "Which of this week's form responses are worth calling?" → `sift-lead-qualifier`
- "Audit Bloom's Google Ads account" → `pulse-search-ads` agent directly

## Operating modes and gates

Set `operating_mode` in each client's `plan.md`.

- **`managed`** — agents analyse, plan, draft, and write freely to the workspace
- **`review`** — every deliverable also waits for approval. Use it for the first two cycles of any
  new client.

Four actions require approval in both modes: pushing to a live external system, raising total
monthly spend, shifting more than 20% of a channel's allocation in one cycle, and pausing a channel.
These land in `clients/<slug>/approvals.md`.

## Customisation

This plugin uses `~~category` placeholders so it works with whatever stack an agency runs. See
`CONNECTORS.md` for the category list and how to map your own tools.

To adapt the plugin for a specific agency — different tiers, different caps, different approval
rules — edit `skills/advert360-core/SKILL.md` for conventions and the relevant `agents/*.md` file for
channel logic. The agents are plain markdown; changing a threshold means editing a sentence.

## Known limitations

- No writes to any ad platform. Reads are automated; changes stay human-approved by design.
- TikTok Ads, LinkedIn Ads, and SMS platforms have no fetcher yet — manual export. `fetch/` files are
  short and are meant to be copied as templates.
- Attribution is only as good as the client's analytics. The agents report attribution caveats
  rather than papering over them.
- SEO and AI search work needs 3–9 months to show results. The agents say this rather than promising
  faster.
- GEO/AEO practice is genuinely young. PRISM distinguishes evidence from inference instead of
  presenting speculation as tactics.
- Portfolio metrics are unreliable below roughly twenty clients. The review says so rather than
  extrapolating.
- **The send gate can be disabled by editing `hooks/hooks.json`.** No plugin can prevent its owner
  from doing that. The gate defends against a confused or prompt-injected model, not a determined
  human.
- **Outbound depends on a community MCP server.** Gmail send and Forms creation come from
  `taylorwilsdon/google_workspace_mcp`, not from Google. If it changes or stalls, the fallback is
  building one form by hand in the Forms UI and pasting the ids into `campaign.json`. Requires
  `uv` — the "no installs" rule holds for the `scripts/` layer, not for that server.
- **Apollo credits are consumed on enrichment**, on the operator's own plan. Search is free of
  email credits; revealing an address is not. Whether Apollo's free tier grants API/MCP access at
  all is not stated in their docs — verify against your own account before planning around it.
- **Unsubscribe needs somewhere to point.** The gate requires an opt-out string in every body, but
  the plugin hosts nothing. Either point `unsubscribe_url_base` at a page you run, or use a
  `mailto:` opt-out and add replies to `suppression.csv` yourself.
- The prospecting pipeline has been verified against synthetic data end to end. It has **not** yet
  been run against live Apollo and Gmail — do the dry-run pass on a small campaign first.

## Version

0.7.0 — added the outbound lead-generation pipeline: SCOUT sources prospects from Apollo and runs
metered cold outreach, SIFT scores the form responses, and qualified leads route into
`onboard-client` or the client's lead metrics. Send caps, suppression, dedupe and the kill switch
are enforced by `send-gate.py`, a PreToolUse hook script, rather than by agent instructions.
Disabled and in dry run by default.

0.6.0 — added an interactive setup wizard, OS credential store support (macOS Keychain, Windows
DPAPI, Linux libsecret), and `STORAGE.md` with tiered guidance for shipping to other agencies.

0.5.0 — credentials now live outside the workspace via `$ADVERT360_CREDENTIALS`, with a per-run
security audit for literal tokens, git exposure, and file permissions. Documented that the fetch runs
on the operator's machine, not in an assistant sandbox.

0.4.0 — per-client credential overrides so agency-managed and client-owned platform accounts both
work in one config; account ownership and data portability recorded at onboarding.

0.3.0 — added the read-only fetch layer for Google Ads, Meta, GA4, Search Console, Klaviyo and
Mailchimp, with per-client credential mapping and automatic digest handoff.

0.2.0 — added the export digest pipeline, agent triage, model tiering, and the `efficient-operation`
skill. Built for internal agency testing before wider distribution.

0.1.0 — first release.
