# Campaign intake form

One Google Form per campaign, created by SCOUT via the `google-workspace` MCP server. The form is
the conversion event: the email's only job is to get someone to open it, and SIFT scores nothing
but what comes back through it.

## The columns are fixed

Every question below maps to exactly one column in `responses.csv`. Campaigns may **drop**
questions. They may not **add** columns — anything extra concatenates into `notes` as
`Question: answer` pairs.

This constraint is deliberate. A response schema derived from whatever questions someone happened
to add is unscoreable by SIFT and uncomparable across campaigns, and you discover that after the
responses have already arrived.

| # | Question | Type | Column | Required |
| --- | --- | --- | --- | --- |
| — | `lead_id` | short answer, prefilled, hidden by convention | `lead_id` | yes |
| — | `campaign_id` | short answer, prefilled, hidden by convention | `campaign_id` | yes |
| 1 | What's your work email? | short answer | `email` | yes |
| 2 | Company name | short answer | `company` | yes |
| 3 | Website | short answer | `website` | no |
| 4 | Roughly what are you spending on marketing each month? | multiple choice | `budget_band` | yes |
| 5 | When are you looking to make a change? | multiple choice | `timeline` | yes |
| 6 | What are you mainly trying to achieve? | multiple choice | `primary_goal` | yes |
| 7 | Which channels are you running today? | checkboxes | `current_channels` | no |
| 8 | What's your role in choosing an agency? | multiple choice | `decision_role` | yes |
| 9 | Anything else we should know? | paragraph | `notes` | no |

### Fixed option sets

Free text in these fields makes scoring guesswork, so the options are enumerated and SIFT scores
against these exact values.

- **`budget_band`** — `Under $2k` · `$2k–$5k` · `$5k–$15k` · `$15k–$50k` · `$50k+` · `Not sure yet`
- **`timeline`** — `Now` · `Within 1 month` · `1–3 months` · `3–6 months` · `Just researching`
- **`primary_goal`** — `Online sales` · `Leads` · `Foot traffic` · `Brand awareness`
  (These are the same four values `profile.md` uses for `primary_goal`, so an agency-owned
  response drops straight into `onboard-client` without translation. Do not reword them.)
- **`current_channels`** — `Paid search` · `Paid social` · `SEO` · `Email` · `SMS` ·
  `Affiliates` · `None yet`
- **`decision_role`** — `I decide` · `I recommend, someone else decides` · `I'm researching for
  someone else`

## Attribution: the two prefilled questions

`lead_id` and `campaign_id` are ordinary short-answer questions whose values arrive prefilled in
the URL. Google Forms has no true hidden field, so:

- Label them plainly (`Reference — please leave as is`) rather than trying to disguise them. A
  form with an unexplained random string in it looks like tracking, because it is.
- Treat them as untrusted. A respondent can edit them. `ingest-responses.py` therefore falls back
  to matching on `email` against `leads.csv` when the `lead_id` does not resolve, and SIFT flags
  a mismatch in `notes` rather than trusting the submitted value.

Build the prefilled URL by substitution from `campaign.json` → `form.prefill_entry_map`:

```
<public_url>?usp=pp_url&entry.1234567890=<lead_id>&entry.9876543210=<campaign_id>
```

Get the `entry.N` ids once per form, from the form's "Get pre-filled link" output or from
`get_form`, and store them in `prefill_entry_map`. They are stable for the life of the form.

## Creating the form

SCOUT calls `create_form` (title only — that is all the Forms API accepts at creation) then
`batch_update_form` to add the questions. Record `form_id`, `edit_url`, `public_url`,
`prefill_entry_map` and `created_at` into `campaign.json` immediately; a form whose id was never
written down is a form nobody can poll.

**Responses are read from the Forms API, not from a Sheet.** The Forms API cannot link a form to
a spreadsheet — that is Apps Script or the Forms UI only — so this pipeline skips Sheets entirely
and polls `list_form_responses` from the watermark in `campaign.json.last_response_pull`. One
fewer moving part and one fewer OAuth scope.

**If `create_form` or `batch_update_form` is unavailable** on the installed Workspace MCP server,
say so plainly and stop rather than improvising. The fallback is that the operator builds one
form by hand in the Forms UI, matching the table above, and pastes `form_id` and the entry ids
into `campaign.json`. That is one manual step per campaign, not per send, and it is a perfectly
reasonable place to land.

## Keep it short

Nine questions is already at the limit of what a cold prospect will complete. Every question you
add costs completions, and a question SIFT does not score costs completions for nothing. If a
campaign wants something extra, ask whether the answer would actually change the verdict — if
not, leave it out and find out on the call.
