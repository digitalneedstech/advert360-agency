# Fetch layer — API connectivity without MCP

These scripts pull data directly from platform APIs and write CSVs into
`clients/<slug>/data/`. Everything downstream is unchanged: `digest-exports.py` reads the same
shapes it always did, so the agents cannot tell whether a file arrived by API or by hand.

**Why this instead of an MCP server.** `.mcp.json` only accepts servers that speak the MCP protocol.
A REST endpoint cannot go in there. Wrapping each platform in an MCP server is possible but means
writing and maintaining protocol code per platform, and every agency installing the plugin needs it
configured before anything works. Fetch scripts get the same data into the same place with a fraction
of the moving parts. Add an MCP server later if you want agents querying live mid-analysis.

**Standard library only.** No `pip install`. Every platform here has a REST interface, so the vendor
SDKs buy nothing but dependency drift.

**Read-only by design.** Nothing here writes to an ad platform. Live changes stay behind the approval
gates in each client's `approvals.md`. Keep it that way — an automated fetch job is a fine thing to
run unattended; an automated bid change is not.

## Usage

```bash
# one client, current month, all configured sources, then digest automatically
python3 scripts/fetch-all.py <agency-workspace> momentum-store

# a specific month, only two sources
python3 scripts/fetch-all.py <workspace> momentum-store --period 2026-07 --only google_ads,meta_ads

# fetch without digesting
python3 scripts/fetch-all.py <workspace> momentum-store --no-digest
```

A partial fetch is not a failure — the script reports which sources succeeded and which did not, and
tells you to name the missing ones before drawing conclusions. Silently analysing three of five
channels is how a client gets a confident report built on a hole.

> **Storing credentials safely is covered in `STORAGE.md`.** Read that first — it has four tiers
> and tells you which one fits. The fastest route is `python3 scripts/fetch/setup.py`, which sets
> everything up interactively.

## Where to run this, and where to keep credentials

**Run these scripts on your own machine, not through an AI assistant's sandbox.**

This matters more than it sounds. An assistant's shell is an isolated VM — it does not inherit your
machine's environment variables, so `${ENV_VAR}` references cannot resolve there. More importantly,
you do not want platform credentials reachable from a session that reads files and keeps transcripts.
Run the fetch locally on a schedule; the CSVs land in the workspace folder; the assistant reads the
digest and never touches a token.

**Keep the credentials file outside the workspace.**

```bash
mkdir -p ~/.advert360
cp scripts/fetch/credentials.example.json ~/.advert360/credentials.json
chmod 600 ~/.advert360/credentials.json
export ADVERT360_CREDENTIALS=~/.advert360/credentials.json     # add to ~/.bashrc or ~/.zshrc
```

Windows PowerShell:

```powershell
mkdir "$env:USERPROFILE\.advert360"
copy scripts\fetch\credentials.example.json "$env:USERPROFILE\.advert360\credentials.json"
setx ADVERT360_CREDENTIALS "$env:USERPROFILE\.advert360\credentials.json"
```

Anything inside the agency workspace is readable by whatever has access to that folder — cloud sync,
a colleague, a connected AI assistant, a backup service. Account ids being visible there is fine.
Tokens are not.

**Write every secret as `${ENV_VAR}`, not as a literal.** Then even the credentials file contains
nothing sensitive — only account ids, property ids, and the *names* of variables. Set the actual
values in your shell profile or your OS secret store.

The script audits the file on every run and warns if it finds a literal token, if the file sits in
the workspace, if it is inside a git repo without being gitignored, or if permissions are loose. It
warns rather than blocks — but the warnings are worth acting on rather than living with.

**Fallback if you accept the tradeoff:** `credentials.json` at the workspace root works and is
simpler. Add it to `.gitignore` first. You will get a warning each run, which is the point.

## Setup

Per-client ids go in the `customers` / `accounts` / `properties` / `sites` / `api_keys` maps, keyed by
client slug. One credentials file serves the whole roster.

## Two ownership models, both supported

**Agency-managed (the common case).** One set of agency credentials with access to many client
accounts — your Google Ads MCC, your Meta Business Manager system user, your agency Google login
granted a role on each client's GA4 and Search Console. Only the account id varies per client:

```json
"google_ads": {
  "refresh_token": "${GOOGLE_ADS_REFRESH_TOKEN}",
  "login_customer_id": "1234567890",
  "customers": { "momentum-store": "9876543210", "bloom-skincare": "9876543211" }
}
```

This works whether the *client* owns the account and linked it to your MCC, or the *agency* owns it
outright. From the API's point of view they are the same; the difference is commercial, not technical.

**Client-owned with separate credentials.** Some clients cannot or will not link into your manager
account — enterprise accounts, agency-of-record arrangements, or a client on a different Business
Manager. Put their credentials under `clients.<slug>` and they override the agency defaults key by key:

```json
"google_ads": {
  "refresh_token": "${GOOGLE_ADS_REFRESH_TOKEN}",
  "login_customer_id": "1234567890",
  "customers": { "momentum-store": "9876543210" },
  "clients": {
    "acme-corp": {
      "refresh_token": "${GOOGLE_ADS_REFRESH_TOKEN_ACME}",
      "customer_id": "5551234567",
      "login_customer_id": ""
    }
  }
}
```

Both styles coexist in one file. Most clients inherit the agency credentials; only the awkward ones
need an override. The same pattern works for every source, including switching a single client to a
different ESP.

Note that email platforms have no agency-parent concept at all — Klaviyo and Mailchimp issue keys per
account, so every client needs its own key regardless of who owns it. That is why `api_keys` is
already a per-client map.

**Record ownership in the client's `profile.md`.** Not for the fetcher's benefit — for yours. If the
agency owns a client's ad account, that client cannot take their conversion history, pixel data, or
custom audiences with them on exit. Surface that at onboarding, not at termination.

### Google Ads

Needs three things, and the first has a queue attached — start it now.

1. **Developer token.** Apply in your Google Ads manager account under API Center. Basic access is
   enough for reporting. Approval takes days to weeks, so this is the long pole on the whole
   integration, not the code.
2. **OAuth2 client.** Create a Desktop app credential in Google Cloud Console, enable the Google Ads
   API on the project.
3. **Refresh token.** Run the OAuth flow once with scope
   `https://www.googleapis.com/auth/adwords`. Keep the consent screen **published**, not in testing
   mode — testing-mode refresh tokens expire after 7 days and you will spend an afternoon confused
   about why a working integration broke.

Set `login_customer_id` to your manager (MCC) account, and each client's own id under `customers`.
Both without dashes.

Current API version is `v24`. It is configurable — Google ships a major version roughly quarterly and
sunsets old ones after about a year, so expect to bump `api_version` occasionally.

### Meta Ads

1. **App** in Meta for Developers with the Marketing API product added.
2. **System user token** from Business Manager — a business asset rather than a personal one, so it
   survives staff turnover. Grant `ads_read`.
3. **App review + business verification** for production access.

Assign each client's ad account to the system user, then map the account ids under `accounts`.

Current version is `v25.0`. Meta ships roughly every three to four months and sunsets versions after
about two years.

### GA4 and Search Console

Both ride the same OAuth client as Google Ads — one credential, three services. Add scopes
`analytics.readonly` and `webmasters.readonly` and generate one refresh token covering all of them.

For GA4, use the **numeric property id**, not the `G-XXXXXXX` measurement id. Mixing these up is the
single most common GA4 API mistake.

For Search Console, use the exact property string as it appears in the interface —
`sc-domain:example.com` for a domain property, `https://example.com/` with the trailing slash for a
URL-prefix property.

### Email platform

Set `provider` to `klaviyo` or `mailchimp`.

**Klaviyo** needs a private API key per client, a `revision` date string, and
`conversion_metric_id` — the metric id for Placed Order or your equivalent, found under
Analytics → Metrics. The reporting API will not infer it and returns an error without it. Klaviyo
versions its API by date, so an outdated `revision` produces a 400 rather than degrading gracefully.

**Mailchimp** needs an API key including the datacentre suffix (`...-us14`). Nothing else.

For another ESP, copy `email_platform.py` — the shape is the same and the reporting concepts map
across.

## Automating it

Once a fetch works by hand, schedule it. Weekly for paid channels, monthly for analytics:

```bash
# Monday 6am, every client in the roster
0 6 * * 1 for s in $(tail -n +2 /path/workspace/portfolio/roster.csv | cut -d, -f1); do \
  python3 /path/plugin/scripts/fetch-all.py /path/workspace "$s"; done
```

Windows Task Scheduler works the same way — point it at `python.exe` with the script path.

Do not have Claude run the fetch itself. Have Claude run the *cycle*, after your scheduled fetch has
already put fresh CSVs in place. That keeps credentials on your machine and out of every transcript.

## When it breaks

The scripts surface the platform's own error text rather than swallowing it, because a swallowed API
error becomes an agent reporting "no data available" when the truth is "your token expired three days
ago". Read the message — these APIs are specific about what is wrong.

Common causes, in rough order of frequency:

- **Google `invalid_grant`** — refresh token revoked, or the consent screen is in testing mode
- **Google Ads `PERMISSION_DENIED`** — developer token not approved, or `login_customer_id` is not a
  manager of that client account
- **Meta code 190** — token expired or malformed. System user tokens do not expire; personal ones do.
- **Meta code 200** — missing `ads_read` on that specific ad account
- **Klaviyo 400 on revision** — stale `revision` date string
- **Empty results, no error** — usually a date range with no delivery, or the wrong account id.
  Check the account actually spent money in that period before assuming the script is broken.
