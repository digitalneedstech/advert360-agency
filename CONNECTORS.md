# Connectors

## How tool references work

Files in this plugin refer to external systems by **category**, using a `~~` placeholder
rather than naming a specific product. For example `~~search ads` means whichever search
advertising platform your agency actually uses.

This keeps the plugin portable. Every agency wires up its own stack, and the agents adapt
to whatever is connected instead of assuming one vendor.

When a category has no connector available, the agents fall back to **file ingestion**:
you drop a CSV export into the client's `data/` folder and the agent reads it. Every agent
in this plugin is written to work either way.

## Connector categories used by this plugin

| Category           | Placeholder          | Bundled           | Other options                                      | Used by            |
| ------------------ | -------------------- | ----------------- | -------------------------------------------------- | ------------------ |
| SEO & keyword data | `~~seo data`         | Semrush           | Ahrefs, Moz, DataForSEO                            | NOVA, PRISM, APEX  |
| Search ads         | `~~search ads`       | — (file ingest)   | Google Ads, Microsoft Advertising                  | PULSE, APEX        |
| Social ads         | `~~social ads`       | — (file ingest)   | Meta Ads Manager, TikTok Ads, LinkedIn Campaign Mgr| SPARK, FLUX, LINK  |
| Web analytics      | `~~web analytics`    | — (file ingest)   | GA4, Plausible, Amplitude, Matomo                  | All agents         |
| Search console     | `~~search console`   | — (file ingest)   | Google Search Console, Bing Webmaster              | NOVA, PRISM        |
| Email platform     | `~~email platform`   | — (file ingest)   | Klaviyo, Mailchimp, Brevo, ActiveCampaign          | ECHO               |
| SMS / push         | `~~sms platform`     | — (file ingest)   | Attentive, Postscript, Klaviyo SMS, Twilio         | HALO               |
| CMS / website      | `~~cms`              | — (file ingest)   | WordPress, Shopify, Webflow, HubSpot               | NOVA, CANVAS       |
| Billing            | `~~billing`          | — (file ingest)   | Stripe, Chargebee, QuickBooks                      | Portfolio review   |
| Team chat          | `~~chat`             | — (optional)      | Slack, Microsoft Teams, Google Chat                | Alerts, digests    |
| Prospect data      | `~~prospect data`    | Apollo            | Clay, Lusha, Cognism                               | SCOUT              |
| Outbound mailbox   | `~~outbound mailbox` | Gmail (Workspace) | Any MCP server exposing a send tool                | SCOUT              |
| Form & responses   | `~~form responses`   | Google Forms      | Typeform, Tally                                    | SCOUT, SIFT        |

## What is actually connectable today

**Semrush ships wired up.** It is included in this plugin's MCP config and gives NOVA and
PRISM live keyword, competitor, backlink, and organic research data. Connect it in your
connector settings and it works immediately.

**Apollo ships wired up too, and needs no key.** The official MCP server at
`https://mcp.apollo.io/mcp` uses OAuth, so there is no credential for this plugin to store or
leak. You authenticate with your own Apollo account and every credit consumed bills to your plan.
Search is free of email credits; revealing an address is not, which is why enrichment has its own
cap.

**Google Workspace you run yourself.** `google-workspace` launches
`taylorwilsdon/google_workspace_mcp` via `uvx`, using OAuth client credentials you supply through
the plugin's `userConfig` prompts (stored in Claude Code's secure storage, not in `settings.json`).
It is the only server covering Gmail send, Forms creation and Forms responses together — Google's
own Gmail MCP server can create drafts but cannot send, and there is no official Forms server.
This means `uv` must be installed.

> **Do not rename the `google-workspace` server key.** The second outbound guardrail in
> `hooks/hooks.json` matches on it. Renaming it will not break sending — it will silently remove a
> safety layer, which is worse. The deterministic send gate matches on `mcp__.*` and is unaffected,
> by design.

**The ad platforms are not available as connectors.** There is no Google Ads, Meta Ads,
TikTok Ads, LinkedIn Ads, GA4, or Search Console MCP server in the directory at time of
writing. This is a real limitation, not an oversight. Until those exist, the paid-channel
agents run on exported data and produce change plans for a human to apply in the platform UI.

Two ways to close that gap, both documented in `README.md`:

1. **Export workflow (default).** Scheduled CSV exports land in `clients/<slug>/data/`.
   Zero setup, works today, one manual step per cycle.
2. **Bring your own MCP server.** If your agency already runs an internal API wrapper for
   the ad platforms, add it to `.mcp.json` under the matching category name. The agents will
   discover and prefer it over file ingestion automatically.

## Adding a connector

Edit `.mcp.json` at the plugin root. Remote servers with OAuth:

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

Then record the mapping in `agency.md` so the agents know which server serves which category:

```markdown
## Connector map
- ~~seo data      -> Semrush (connected)
- ~~search ads    -> our-ads-api (connected)
- ~~social ads    -> file ingest
- ~~web analytics -> file ingest
```

Never hardcode credentials. Use `${ENV_VAR}` and set the variable in your shell.
