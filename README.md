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

> **You only need a terminal for step 9a.** Steps 10–12 are things Claude does for you — the
> commands are shown so you know what is happening, not because you have to type them. Just say
> *"set up the outbound pipeline"* and it runs them, reads the output, and fixes what it can.
>
> Steps 8 and 9 are the exception: those need **you** signed into Apollo and Google as yourself.
> No tool can do that part on your behalf.

### 8. Connect Apollo

Nothing to configure — the official server at `https://mcp.apollo.io/mcp` is already in `.mcp.json`
and uses OAuth, so there is **no API key to store**. Enable it and authorise in the browser with
your own Apollo account.

Credits bill to your plan. Searching is free of email credits; revealing an email address is not.
Verify with: *"search Apollo for 5 marketing directors at UK SaaS companies."*

### 9. Install `uv` and set up Google

> **This is the hardest step in the whole plugin, and you only do it once.** Budget 20 minutes.
> Nothing here is dangerous, nothing costs money, and nothing can go permanently wrong — if you
> get lost you can delete the Google project and start again.
>
> **The easy option: let Claude walk you through it.** Paste this into Claude Code:
>
> *"Walk me through step 9 of the ADVERT360 README one instruction at a time. I'm not technical.
> Wait for me to say done before each next step, and tell me exactly what I should be seeing on
> screen."*
>
> It can't click for you — Google requires you to be signed in as yourself — but it will keep you
> on track and decode the error messages, which is where most people give up.

#### 9a. Install `uv` (2 minutes)

`uv` is a small tool that runs the Google connector. You need a **terminal**:

- **Windows:** press `Win`, type `powershell`, press Enter.
- **Mac:** press `Cmd + Space`, type `terminal`, press Enter.

Copy the line for your system, paste it in, press Enter, wait for it to finish:

```powershell
# Windows (PowerShell)
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
```

```bash
# Mac / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Now close the terminal and open a new one** — this matters, the new tool isn't visible in the
old window. Check it worked:

```
uv --version
```

A version number like `uv 0.5.11` means you're done. `command not found` means restart your
computer and try that check again.

#### 9b. Create a Google project (5 minutes)

You are creating a private app that only you will ever use. This is how Google requires *any*
program to get permission to send mail on your behalf — there is no way around it.

1. Go to **[console.cloud.google.com](https://console.cloud.google.com)** and sign in with the
   Google account **you want the emails to be sent from**. Getting this wrong is the single most
   common mistake — if you want mail from `growth@youragency.com`, sign in as that account.
2. If it's your first time, accept the terms. You may be offered a free trial with billing —
   **you do not need it. Skip it.** Nothing here costs money.
3. At the very top, click the **project dropdown** (it says "Select a project"), then
   **New Project**.
4. Name it `advert360-outbound`. Leave everything else. Click **Create**, wait ~10 seconds.
5. Click the project dropdown again and **select the project you just made.** If you skip this
   you'll spend the next five minutes configuring the wrong project.

#### 9c. Turn on the two APIs (3 minutes)

"Enabling an API" just means telling Google which of its services your app may use.

1. In the search bar at the top, type **`Gmail API`** and click the result.
2. Click the blue **Enable** button. Wait for it.
3. Search **`Google Forms API`**, click it, click **Enable**.

That's both. If a button says **Manage** instead of **Enable**, it's already on — move on.

#### 9d. Fill in the consent screen (5 minutes)

This is the "App X wants access to your Google account" page you'll see later. You're writing it
for yourself.

1. Left menu → **APIs & Services** → **OAuth consent screen**.
2. Choose **External**, click **Create**. (**Internal** only exists if you pay for Google
   Workspace; either is fine, and Internal skips the test-user step below.)
3. Fill only the required fields — app name `ADVERT360`, and your own email for both the support
   email and the developer contact. Ignore everything else. **Save and Continue.**
4. On the **Scopes** screen, change nothing. **Save and Continue.**
5. On **Test users**, click **+ Add Users**, type **your own email address**, press Enter, click
   **Add**. **Save and Continue.**

> **Do not skip step 5.** If you do, Google shows *"Access blocked: ADVERT360 has not completed
> the verification process"* when you try to connect, and it looks like everything is broken.
> It isn't — you just aren't on your own guest list.

You do **not** need to "Publish" the app or submit it for verification. It's a private tool.

#### 9e. Create the credentials (3 minutes)

1. Left menu → **APIs & Services** → **Credentials**.
2. **+ Create Credentials** (top) → **OAuth client ID**.
3. **Application type: Desktop app.** Name it `advert360`. Click **Create**.
4. A box pops up with **Client ID** and **Client secret**. Copy both somewhere safe for the next
   sixty seconds — a scratch note is fine, you'll paste them immediately.

The Client ID looks like `1234567890-abcdefg.apps.googleusercontent.com`.
The secret looks like `GOCSPX-AbC123...`.

**Treat the secret like a password.** Don't paste it into a chat message, a document, or a git
repository.

#### 9f. Give them to Claude Code

When you enable the plugin, Claude Code prompts you for `GOOGLE_OAUTH_CLIENT_ID` and
`GOOGLE_OAUTH_CLIENT_SECRET`. Paste each one in. They go into Claude Code's **secure storage** —
not into `settings.json`, and not into this repo. The input is masked.

The first time SCOUT actually uses Google, a browser window opens asking you to approve access.
Approve it once. If you see the "unverified app" warning, click **Advanced → Go to ADVERT360
(unsafe)** — that wording is Google's blanket warning for any app it hasn't formally reviewed,
which includes every private tool anybody builds for themselves.

#### When it goes wrong

| What you see | What it means | Fix |
| --- | --- | --- |
| *"Access blocked: … has not completed verification"* | You aren't a test user on your own app | 9d step 5 — add your email under Test users |
| *"Error 400: redirect_uri_mismatch"* | You picked the wrong application type | 9e — delete the credential, create a new one as **Desktop app** |
| *"Gmail API has not been used in project…"* | API not enabled, or you enabled it in a different project | 9c — check the project dropdown says `advert360-outbound` |
| *"This app is blocked"* on a work account | Your IT admin restricts third-party apps | Use a personal Google account, or ask IT to allowlist it |
| `uvx: command not found` | Terminal was open before `uv` installed | Close the terminal, open a new one |
| Mail sends from the wrong address | Signed into Google as the wrong account in 9b | Sign out, redo 9b as the sending account |

> Keep the server key named exactly `google-workspace`. The second outbound guardrail matches on
> it. Renaming it does not break sending — it silently removes a safety layer.

### 10–12. The rest: just ask

> **Say:** *"Set up the outbound pipeline."*

Claude runs the remaining setup, reads the results, and fixes what it can. You do not need a
terminal for any of it. Concretely it will:

**Scaffold the pipeline** — creates `<workspace>/pipeline/` with sending **disabled**.

**Ask you for three values** and write them in itself:

| It asks for | Example |
| --- | --- |
| The address you send from | `growth@youragency.com` |
| Your real postal address | `Your Agency Ltd, 12 Example Street, Manchester M1 1AA` |
| An unsubscribe link | `https://youragency.com/unsubscribe/` |

The last two are **legally required** in cold commercial email, and the gate refuses any message
whose body does not contain both strings verbatim. No unsubscribe page? Use
`mailto:unsubscribe@youragency.com` and add replies to the suppression list as they come in.

**Suppress your existing clients** — it reads `portfolio/roster.csv` and adds every client domain
to the do-not-contact list. Cold-emailing your own client is the one mistake here you cannot
apologise your way out of, and this is the single line that prevents it. New clients are added
automatically by `onboard-client` from now on.

**Check the result** — a readiness report in plain language:

```
[ ok ] Python found and runs (`python`)
[ ok ] uv installed (runs the Google connector)
[FAIL] Sender identity still has placeholders: physical_address
         Edit pipeline/pipeline-config.json (README step 10). ...
------------------------------------------------------------
SENDING: OFF. `enabled` is false in pipeline-config.json - the shipped default.
```

Ask *"is my outbound setup ready?"* any time you are unsure what state things are in. It is
read-only and always safe to run. The one thing it cannot check is Google sign-in — that proves
itself the first time SCOUT uses it.

<details>
<summary>Prefer to run these yourself?</summary>

```bash
sh <plugin>/scripts/pipeline/run.sh pipeline-init.py <workspace>
# edit pipeline/pipeline-config.json -> sender_identity
sh <plugin>/scripts/pipeline/run.sh check-setup.py <workspace>
```

Use `run.sh` rather than calling `python3` directly — it finds an interpreter that actually works,
which matters on Windows where `python3` is often the Store stub.

</details>

**Then verify the safety gate itself fires.** Do not skip this: a gate that has stopped working
looks exactly like a well-behaved agent.

```bash
sh <plugin>/scripts/pipeline/run.sh test-send-gate.py     # expect 22/22 passed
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

Every step is a sentence you say. Claude runs the scripts, checks setup first, and reports back.
Do the whole thing once in dry run before you ever send for real.

**1. Create the campaign.**

> *"Start an outbound campaign to find SaaS founders in the UK. Keep it small for a first run."*

Claude checks your setup, asks whether this is for the agency or a client, proposes caps, and
creates it. On a first campaign it will suggest **50 total at 20 a day** — you are testing the
machine, not running a campaign.

Say *"for the agency"* to find clients for **you**, or *"for bloom-skincare"* to find leads for
**them**.

**2. Source the list.** *"Source the leads."* SCOUT queries Apollo and writes `leads.csv`. Free —
no email credits yet. Expect a count back, not a list.

**3. Enrich.** *"Enrich the qualified survivors."* SCOUT filters on free fields, drops anything
suppressed, tells you how many it is about to enrich, then reveals work emails only. **This spends
your Apollo credits.**

**4. Create the form.** *"Create the intake form for this campaign."* Nine questions, fixed schema,
ids recorded into `campaign.json`.

**5. Write the copy.** *"Draft the outreach email."* Then **read it yourself.** This is the one
artefact a stranger will judge your agency on, and it is the step most worth your ten minutes.

**6. Dry run the whole thing.** *"Start sending."* Every attempt returns `blocked_dry_run` and
nothing is transmitted. Then *"how did the dry run look?"* — Claude regenerates the digest and
reports it. Check: did every merge field resolve, is the footer present, are the counts sensible?

**7. Go live.** *"Everything looks right — take this campaign live."*

Claude will confirm with you before making the two edits, because this is the moment real email
starts reaching real people:

```
pipeline/pipeline-config.json            "enabled": true
pipeline/campaigns/<id>/campaign.json    "dry_run": false
```

**Send to one address you own first.** Confirm it arrives, reads well, and that a second attempt
to the same person is refused by the dedupe rule. Then let the loop run.

**8. Harvest.** Nothing to do — responses are collected automatically at the start of your next
cycle (`run-marketing-cycle` for client campaigns, `agency-portfolio-review` for agency ones).
SIFT scores them; qualified agency leads route to `onboard-client`, qualified client leads to
`clients/<slug>/leads.csv`.

**Stop everything, instantly, at any point:** say *"halt all outbound"*, or create the file
yourself:

```bash
touch <workspace>/pipeline/HALT
```

## The full cycle — what happens after the runbooks

The two runbooks above are the *first* pass. This is what the loop looks like once it is turning,
and where each piece hands off to the next. Read this once and the rest of the plugin stops feeling
like a pile of separate features.

### The whole thing in one line

**Apollo → outreach email → form response → SIFT scores it → qualified only → onboard or hand to a
client → weekly cycles → monthly report → the numbers feed back into the next campaign.**

### Stage 1 — a stranger becomes a response

Runbook B, steps 1–7. Ends when someone submits your form. Nothing is qualified yet — a response is
an intent signal, not a lead.

### Stage 2 — the response gets scored (automatic)

You never trigger this. It runs as **stage 0** of whichever review you run next:

| Campaign owner | Harvested by | You say |
| --- | --- | --- |
| `agency` | `agency-portfolio-review` | *"How is the agency doing?"* |
| a client slug | `run-marketing-cycle` | *"Run the weekly cycle for bloom-skincare"* |

SIFT scores each response 0–100 on ICP fit, budget signal, timing and authority, then writes a
verdict: `qualified`, `nurture`, or `disqualified`. Only `qualified` moves on. This is deliberate —
the point of the pipeline is to protect your calendar, not fill it.

**So responses sit unread until you run a cycle.** If you are actively sending, run one at least
weekly. A lead that waited nine days is usually a lead that already bought elsewhere.

### Stage 3a — an agency lead becomes a client

For `owner: agency` campaigns, a qualified response routes into `onboard-client`:

> *"Onboard the qualified lead from the SaaS founders campaign."*

Onboarding is **prefilled from what they already told you** — company, website, budget band,
timeline, goal — and marks those fields as *needs confirming* rather than assuming them. You are
confirming a form, not running a discovery call from scratch.

It also does one thing that matters more than it looks: **appends their domain to
`suppression.csv`**. Your new client can never be cold-emailed by a future campaign.

You pick their tier and `operating_mode` here. Use `review` mode for the first two cycles of any new
client — every deliverable waits for you until you trust the output.

### Stage 3b — a client lead is delivered to the client

For `owner: <client-slug>` campaigns, qualified responses land in `clients/<slug>/leads.csv` and the
`leads` / `qualified_leads` / `cost_per_qualified_lead` columns of that month's metrics file are
populated. Two consequences:

- The lead has a `status` you should keep current: `new → delivered_to_client → accepted | rejected
  → won | lost`. **`accepted` and `rejected` record the client's verdict, not yours** — that is what
  keeps `qualified_leads` honest over months instead of measuring your own optimism.
- Because the numbers land in the same metrics file APEX already reads, outbound becomes directly
  comparable with paid channels at the next cycle. That is the whole reason it writes there.

### Stage 4 — the client enters the normal rhythm

From here it is Runbook A, and outbound is just another channel in it:

1. Fresh data arrives in `clients/<slug>/data/` (scheduled fetch or manual export)
2. *"Run the weekly cycle for `<slug>`"* — stage 0 harvests any responses, then the channel agents
   that survived triage run, then APEX reconciles them
3. You action whatever is sitting in `clients/<slug>/approvals.md`
4. Monthly: *"Build the monthly report for `<slug>`"* → `client-report`

### Stage 5 — the loop closes

At the monthly portfolio review, `cost_per_qualified_lead` from stage 3 sits next to your paid
channel numbers. That comparison is what tells you the next campaign's ICP, budget and whether to
run outbound at all. Feed it back into the Apollo query rather than into the scoring thresholds —
if the leads are weak, you targeted the wrong people; loosening SIFT only hides it.

### The operating rhythm

| Cadence | What you say | What it covers |
| --- | --- | --- |
| **Daily, while a campaign is live** | nothing | The send loop runs under its caps. Check in only if Claude reports a repeated `blocked_*` status. |
| **Weekly, per active client** | *"Run the weekly cycle for `<slug>`"* | Harvests responses, 2–4 channel agents, tactical adjustments |
| **Weekly, for the agency** | *"How is the agency doing?"* | Harvests agency responses, churn risk, aged approvals, pipeline health |
| **Monthly, per client** | *"Run the monthly cycle"* then *"build the report"* | Full pass incl. technical audit and budget reallocation |
| **Monthly, for the agency** | *"Portfolio review"* | Revenue, concentration risk, agent health, cost per qualified lead |
| **When a campaign finishes** | *"How did the campaign do?"* | Response rate with sample size, verdict split, what to change next |

### Where a lead can get stuck, and what it looks like

| Symptom | Cause | Fix |
| --- | --- | --- |
| Responses exist but nothing is scored | No cycle has run since they arrived | Run the cycle. Stage 0 is the only harvester. |
| `contacted.csv` is all `blocked_dry_run` | The campaign is still in dry run | Runbook B step 7 — and only after you have read the copy |
| `contacted.csv` is all `blocked_disabled` | `pipeline-config.json` still ships `enabled: false` | Same step. Both switches are needed. |
| Everything is `blocked_cap_day` | Working as designed | Wait. Raising the cap to go faster is how domains get burned. |
| Qualified leads never reach the client | `status` never moved past `new` | Update `leads.csv`, or ask Claude to |
| `cost_per_qualified_lead` is empty | `cost_model.monthly_prospecting_cost` is unset | Set it. Empty means unmeasured, never zero. |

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
- "Set up the outbound pipeline" → `run-prospecting-campaign` (scaffolds and configures it for you)
- "Is my outbound setup ready?" → runs the readiness check and explains the result
- "Find me new clients — SaaS founders in the UK" → `run-prospecting-campaign`
- "Which of this week's form responses are worth calling?" → `sift-lead-qualifier`
- "Halt all outbound" → engages the kill switch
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
