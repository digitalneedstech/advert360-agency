# Prospecting pipeline schema

The field-level reference for everything under `<agency-workspace>/pipeline/`. This is the
outbound counterpart to `advert360-core/references/client-workspace-schema.md`, and the same
rule applies: apply the layout exactly rather than improvising one. Two scripts and two agents
read these files, and the send gate parses `campaign.json` on every single send.

**Never create these files by hand.** Run:

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/pipeline/run.sh" pipeline-init.py <workspace>
sh "${CLAUDE_PLUGIN_ROOT}/scripts/pipeline/run.sh" pipeline-init.py <workspace> \
    --campaign <objective-slug> --owner agency|<client-slug>
```

The column orders below are documented here for humans; the authoritative copy is the
`COLUMNS` and `CAMPAIGN_COLUMNS` dicts in `pipeline-init.py`. If the two ever disagree, the
script is right and this file is stale.

## Layout

```
<agency-workspace>/pipeline/
├── pipeline-config.json      Global caps, sender identity, domain policy mode, cost model
├── HALT                      Presence = no sends. Absent by default. `touch` it to stop everything.
├── suppression.csv           Global do-not-contact. Append-only.
├── domain-policy.csv         allow / block patterns. Block always wins.
├── send-log.csv              Append-only ledger. Written ONLY by send-gate.py. The cap authority.
└── campaigns/<campaign-id>/
    ├── campaign.json         Owner, ICP, caps, form ids, status, counters, response watermark
    ├── outreach.md           Subject + body + merge fields + the mandatory footer
    ├── leads.csv             Apollo output. Never Read this file.
    ├── contacted.csv         One row per send attempt and its outcome
    ├── responses.csv         Pulled from the Forms API
    ├── scored.csv            SIFT output
    └── campaign-context.md   Generated digest. This is what agents read.
```

`campaign-id` is `<YYYY-MM>-<owner>-<objective-slug>`, e.g. `2026-08-agency-saas-founders` or
`2026-08-bloom-skincare-uk-partners`. Owner comes second on purpose: the folder name alone tells
you who a send belongs to, which is what you want when you are reading a block message and
deciding whether to act.

## Owner

Every campaign has exactly one `owner`, and it is either:

- **`"agency"`** — prospecting for the agency's own new clients. The form is a discovery and
  intake questionnaire. Qualified responses route into `onboard-client`. Tier-independent: the
  agency is its own customer here.
- **a client slug** — prospecting for that client, against the ICP in
  `clients/<slug>/profile.md`. Qualified responses become that client's leads. Requires the
  SCALE or AGENCY tier.

`agency` is a reserved value. `pipeline-init.py` refuses to create a client-owned campaign for a
slug with no `clients/<slug>/` directory, which also prevents a client ever being slugged
`agency` from mattering.

## pipeline-config.json

```json
{
  "enabled": false,
  "dry_run_default": true,
  "global_caps": {
    "max_sends_per_day_all_campaigns": 100,
    "max_active_campaigns": 3
  },
  "sender_identity": {
    "from_name": "ADVERT360",
    "from_address": "growth@youragency.com",
    "physical_address": "Your Agency Ltd, 12 Example Street, Manchester M1 1AA, United Kingdom",
    "unsubscribe_url_base": "https://youragency.com/u/"
  },
  "domain_policy_mode": "blocklist",
  "cost_model": { "monthly_prospecting_cost": null, "currency": "USD" },
  "updated": "2026-08-07"
}
```

| Field | Notes |
| --- | --- |
| `enabled` | Master switch. Ships `false`. The gate refuses every send while it is not exactly `true`. |
| `dry_run_default` | What a new campaign gets. Informational; the gate reads the campaign's own flag. |
| `max_sends_per_day_all_campaigns` | Across every campaign. Protects the sending domain, which is a shared resource. |
| `max_active_campaigns` | Advisory; enforced by the skill, not the gate. |
| `physical_address` | **Legally required** in cold commercial email. The gate refuses to send a body that does not contain this exact string. |
| `unsubscribe_url_base` | Same. A `mailto:` opt-out is acceptable if the agency hosts no page. |
| `domain_policy_mode` | `blocklist` (default) or `allowlist`. Under `allowlist`, a domain with no matching allow row is refused. |
| `cost_model.monthly_prospecting_cost` | Feeds `cost_per_qualified_lead`. Leave `null` if unknown — that column then stays **empty**, never `0`. |

## campaign.json

```json
{
  "campaign_id": "2026-08-agency-saas-founders",
  "owner": "agency",
  "status": "draft",
  "created": "2026-08-07",
  "objective": "Book discovery calls with SaaS founders already spending on paid acquisition",
  "icp": {
    "source": "campaign",
    "apollo_query": {
      "person_titles": ["Founder", "Co-Founder", "Head of Growth", "VP Marketing"],
      "person_seniorities": ["owner", "founder", "c_suite", "vp"],
      "organization_num_employees_ranges": ["11,50", "51,200"],
      "organization_locations": ["United States", "United Kingdom"],
      "q_organization_keyword_tags": ["saas", "b2b software"]
    },
    "target_lead_count": 250,
    "exclusions": "Every domain in pipeline/suppression.csv and every client in portfolio/roster.csv"
  },
  "caps": {
    "max_sends_per_day": 40,
    "max_sends_total": 250,
    "max_enrichments_per_campaign": 250,
    "min_seconds_between_sends": 45
  },
  "dry_run": true,
  "form": {
    "form_id": null,
    "edit_url": null,
    "public_url": null,
    "prefill_entry_map": { "lead_id": "entry.1234567890", "campaign_id": "entry.9876543210" },
    "created_at": null
  },
  "counters": {
    "leads_sourced": 0, "leads_enriched": 0, "sent_total": 0, "responses": 0, "qualified": 0
  },
  "last_response_pull": { "index": 0, "at": null }
}
```

**`status`** moves `draft → sourced → enriched → form_ready → copy_approved → sending →
complete`, with `paused` and `halted` available at any point. Nothing enforces the order except
the skill; the gate does not read `status` at all, because a field an agent can write is not a
safety control.

**`icp.source`** is `campaign` (query written here directly) or `client_profile` (SCOUT derives
it from `clients/<slug>/profile.md`). In the second case SCOUT still **writes the derived query
back into `apollo_query`**, so the query that produced a given lead list stays auditable after
the profile changes.

**`caps.max_enrichments_per_campaign`** is a spending limit, not a quality one. Apollo search is
free of email credits; revealing an address is not. The gate counts `enriched=true` rows in
`leads.csv` and refuses an enrichment call that would exceed this.

**`counters` is a reporting cache and explicitly not the cap authority.** `send-log.csv` is. The
gate never reads `counters`. A model that trusts a counter it can itself write has no cap.

**`last_response_pull.index`** is the watermark into the Forms API response list. Stage 0 reads
from `index` onward and `ingest-responses.py` advances it. This is what keeps a quiet week cheap.

## CSV schemas

Empty cell means unknown. Never write `0` to mean "we did not measure this" — the same rule the
client workspace uses, and for the same reason: a zero response rate and an unmeasured one lead
to opposite decisions.

### `leads.csv`

```
lead_id,company,domain,website,employee_count,industry,country,region,
contact_first_name,contact_last_name,title,seniority,email,linkedin_url,
apollo_person_id,apollo_org_id,enriched,source_query,sourced_at
```

`lead_id` = `sha1(lowercase(email))[:12]`. Deterministic and stable **across campaigns**, which
is what makes global one-touch dedupe possible — the gate checks it against the whole ledger, not
just this campaign. Rows sourced but not yet enriched have `enriched=false` and an empty `email`;
their `lead_id` is filled in at enrichment.

`source_query` is a short label for which Apollo query produced the row, so a campaign that mixed
two queries can still tell which one converted.

### `contacted.csv`

```
lead_id,email,campaign_id,owner,send_status,attempted_at,sent_at,message_id,
form_url,dry_run,gate_reason,error
```

`send_status` is one of:

| Value | Meaning |
| --- | --- |
| `sent` | Delivered to the Gmail API without error |
| `dry_run` | The gate refused because the campaign is in dry run. Nothing was transmitted. |
| `blocked_halt` | `pipeline/HALT` exists |
| `blocked_disabled` | `pipeline-config.json.enabled` is not `true` |
| `blocked_suppressed` | Recipient or domain on the suppression list |
| `blocked_duplicate` | This `lead_id` is already in the ledger |
| `blocked_domain` | Domain policy refusal |
| `blocked_cap_day` / `blocked_cap_campaign` / `blocked_cap_global` | A cap was reached |
| `blocked_footer` | Body missing the unsubscribe URL or the postal address |
| `blocked_unattributed` | The gate could not tie the send to a campaign |
| `failed` | The gate allowed it and the API then errored. See `error`. |

Every refusal gets its own status so `campaign-context.md` can say *why* a campaign stalled
without anyone reading a log. `gate_reason` holds the gate's stderr text verbatim.

### `responses.csv`

```
response_id,campaign_id,lead_id,email,submitted_at,form_response_id,company,website,
budget_band,timeline,primary_goal,current_channels,decision_role,notes
```

**These columns are fixed.** `form-template.md` maps every form question onto exactly one of
them; anything extra or free-text is concatenated into `notes`. A schema derived from whatever
questions someone happened to add is unscoreable by SIFT and uncomparable across campaigns.
Campaigns may drop questions. They may not invent columns.

`form_response_id` is the Forms API's own id and is what `ingest-responses.py` dedupes on, so a
re-poll that overlaps the watermark cannot double-count.

### `scored.csv`

```
response_id,lead_id,campaign_id,owner,verdict,score_total,icp_fit,budget_signal,
timing,authority,rationale,routed_to,routed_at,scored_at
```

`verdict` ∈ `qualified | nurture | disqualified`. Four sub-scores 0–25 summing to `score_total`.
`rationale` must quote or paraphrase the respondent's own words — a score with no grounding in
what they actually said is a number SIFT made up.

`routed_to` ∈ `onboard-client | clients/<slug>/leads.csv | nurture | none`.

### `suppression.csv` (global, append-only)

```
entry,entry_type,reason,source,added_at,added_by
```

`entry_type` ∈ `email | domain`. A domain entry matches the domain and all its subdomains.
`reason` ∈ `unsubscribed | bounced | complaint | manual | existing_client | client_conflict |
competitor`.

**Every current client's domain belongs in here**, added at onboarding with
`reason=existing_client`. Cold-emailing your own client is one line of prevention and an
unrecoverable relationship if you skip it.

Never delete a row. An unsubscribe is permanent, and the gate treats this list as absolute.

### `domain-policy.csv`

```
pattern,policy,reason,added_at
```

`policy` ∈ `allow | block`. `pattern` is a bare domain (`example.com`, matching subdomains too).
Block always wins over allow. Under `domain_policy_mode: "allowlist"`, a domain with no allow row
is refused.

### `send-log.csv` (global, append-only, written only by the gate)

```
sent_at_utc,date,campaign_id,owner,lead_id,email_domain,message_id,dry_run
```

Note `email_domain`, **not** the address. This file is global and permanent; `lead_id` is
sufficient for dedupe and the domain is sufficient for policy reporting, so there is no reason to
concentrate every address the agency has ever contacted into one durable file. The plaintext
address already lives in that campaign's `contacted.csv`.

The row is appended at **allow** time, not delivery time. A send that then fails at the API still
consumes a slot. That errs conservative; SCOUT reconciles what actually happened into
`contacted.csv`.

### `clients/<slug>/leads.csv`

New file in the client workspace, written by SIFT for client-owned campaigns.

```
lead_id,campaign_id,received_at,company,contact_name,email,title,website,
budget_band,timeline,score_total,verdict,status,handoff_at,notes
```

`status` ∈ `new | delivered_to_client | accepted | rejected | won | lost`. The `accepted` and
`rejected` values are what make `qualified_leads` honest over time: they record the *client's*
verdict on a lead, not the agency's own scoring of it.
