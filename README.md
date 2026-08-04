# ADVERT360 — Agency Plugin

Run a digital marketing agency with ten specialist AI agents. APEX orchestrates strategy and
budget; nine channel agents handle SEO, paid search, paid social, short-form video, B2B social,
email, SMS, AI search, and creative. Built for agency operators managing multiple client accounts.

## What this plugin actually does

Read this section before installing. It sets correct expectations.

**It does:** research, audit, diagnose, plan, draft, reallocate budget on paper, and report.
Every agent produces a written brief backed by data, with specific executable instructions.

**It does not:** push changes into live ad platforms, publish to live websites, or send email and
SMS. Data flows **in** automatically via the bundled fetch layer; changes flow **out** only through
human approval. That is a deliberate design choice, not just a technical limit — autonomous
unsupervised changes to live ad spend is not something worth shipping to other agencies.

**Data access:** Semrush is a live MCP connector. Google Ads, Meta, GA4, Search Console, Klaviyo and
Mailchimp are covered by read-only fetch scripts that call their APIs directly. TikTok, LinkedIn, and
SMS platforms are manual export for now.

## Components

**10 agents** (`agents/`)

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

**8 skills** (`skills/`)

- `advert360-core` — workspace conventions, tiers, operating modes, metric definitions. Load first.
- `onboard-client` — five-step intake, workspace creation, first-90-days plan
- `run-marketing-cycle` — dispatches the agents, runs APEX, writes state. The main workflow.
- `client-report` — monthly or weekly client-facing report as PDF, XLSX, or DOCX
- `agency-portfolio-review` — recurring revenue, churn risk, agent health, aged approvals
- `client-questions` — answers account questions from workspace data
- `connect-data-sources` — connector setup and the export workflow
- `efficient-operation` — token and cost discipline. Load before any cycle.

**2 hooks** (`hooks/hooks.json`)

- `PreToolUse` — blocks any action that would push a change to a live marketing system, routing it
  to human approval instead
- `SessionStart` — loads plugin orientation so Claude knows the conventions and constraints

**Scripts** (`scripts/`)

- `digest-exports.py` — reduces raw CSV/TSV exports to a compact digest plus a metrics snapshot.
  Measured 72x context reduction on a 5,800-row export set.
- `fetch-all.py` + `fetch/` — read-only API clients for Google Ads (campaigns + search terms), Meta
  (ad-level insights with frequency), GA4 (channels + landing pages), Search Console (queries), and
  Klaviyo or Mailchimp. Writes CSVs the digest pipeline already reads, then digests them.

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

**1 MCP server** (`.mcp.json`) — Semrush, for SEO and competitor data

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

## Setup

### 1. Pick a workspace folder

Choose a folder on your computer for agency data and connect it in Cowork, or point Claude Code at
it. Everything the agents read and write lives here. It is plain markdown, JSON, and CSV — readable
and version-controllable.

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

## Usage

Trigger by asking in plain language:

- "Onboard a new client, Bloom Skincare" → `onboard-client`
- "Run the weekly cycle for momentum-store" → `run-marketing-cycle`
- "Why did Maple Legal's ROAS drop?" → `client-questions`
- "Build the monthly report for RushFit" → `client-report`
- "How is the agency doing? Which clients are at risk?" → `agency-portfolio-review`
- "Connect my accounts" → `connect-data-sources`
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

## Version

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
