# ADVERT360 — Agency Plugin

Run a digital marketing agency with ten specialist AI agents. APEX orchestrates strategy and
budget; nine channel agents handle SEO, paid search, paid social, short-form video, B2B social,
email, SMS, AI search, and creative. Built for agency operators managing multiple client accounts.

## What this plugin actually does

Read this section before installing. It sets correct expectations.

**It does:** research, audit, diagnose, plan, draft, reallocate budget on paper, and report.
Every agent produces a written brief backed by data, with specific executable instructions.

**It does not:** push changes into live ad platforms, publish to live websites, or send email and
SMS. No MCP connector exists for Google Ads, Meta Ads, TikTok Ads, LinkedIn Ads, GA4, Search
Console, or the email and SMS platforms. The agents work from exported data and produce change
checklists a human applies in the platform UI. Semrush is bundled and does provide live SEO data.

This is a deliberate design choice as much as a technical constraint. Autonomous, unsupervised
changes to live ad spend is not something worth shipping to other agencies.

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

**7 skills** (`skills/`)

- `advert360-core` — workspace conventions, tiers, operating modes, metric definitions. Load first.
- `onboard-client` — five-step intake, workspace creation, first-90-days plan
- `run-marketing-cycle` — dispatches the agents, runs APEX, writes state. The main workflow.
- `client-report` — monthly or weekly client-facing report as PDF, XLSX, or DOCX
- `agency-portfolio-review` — recurring revenue, churn risk, agent health, aged approvals
- `client-questions` — answers account questions from workspace data
- `connect-data-sources` — connector setup and the export workflow

**2 hooks** (`hooks/hooks.json`)

- `PreToolUse` — blocks any action that would push a change to a live marketing system, routing it
  to human approval instead
- `SessionStart` — loads plugin orientation so Claude knows the conventions and constraints

**1 MCP server** (`.mcp.json`) — Semrush, for SEO and competitor data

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

### 4. Set up exports for everything else

For each platform without a connector, configure a scheduled export and drop the files into
`clients/<slug>/data/` using the pattern `<source>-<YYYY-MM>.csv`. Run the `connect-data-sources`
skill and it will walk you through which report to export from each platform and which columns are
required. Weekly for paid channels, monthly for analytics.

The naming pattern matters — the agents locate files by it. A misnamed file reads as missing data.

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

### 7. Optional — schedule the cycles

Ask Claude to run the weekly cycle every Monday morning and the portfolio review every Friday. This
creates scheduled tasks in Cowork. Scheduling is per-user and cannot ship inside a plugin.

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

- No live ad platform read or write. Exports only, until connectors exist.
- Attribution is only as good as the client's analytics. The agents report attribution caveats
  rather than papering over them.
- SEO and AI search work needs 3–9 months to show results. The agents say this rather than promising
  faster.
- GEO/AEO practice is genuinely young. PRISM distinguishes evidence from inference instead of
  presenting speculation as tactics.
- Portfolio metrics are unreliable below roughly twenty clients. The review says so rather than
  extrapolating.

## Version

0.1.0 — first release. Built for internal agency testing before wider distribution.
