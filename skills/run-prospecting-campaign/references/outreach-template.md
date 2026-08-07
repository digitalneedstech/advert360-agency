# Outreach copy

The email is the whole campaign. Everything else — sourcing, forms, scoring — is machinery that
exists to put this one message in front of the right person. A perfectly targeted list with a bad
email produces nothing.

`outreach.md` lives in the campaign folder and holds the approved subject and body. SCOUT writes
it; a human should read it once before the campaign leaves dry run.

## Format

```markdown
---
subject: {{first_name}}, quick question about {{company}}'s paid search
variants: []
---

Hi {{first_name}},

<opening line that proves you looked at their business>

<one sentence on the specific problem you suspect they have>

<the ask: two minutes, a short form, no call required>

{{form_url}}

<sign-off>
— {{sender_name}}, {{agency_name}}

---
{{unsubscribe_line}}
{{physical_address}}
```

## Merge fields

| Field | Source |
| --- | --- |
| `{{first_name}}` | `leads.csv` → `contact_first_name` |
| `{{company}}` | `leads.csv` → `company` |
| `{{title}}` | `leads.csv` → `title` |
| `{{website}}` | `leads.csv` → `website` |
| `{{form_url}}` | The campaign's prefilled form URL, per `form-template.md` |
| `{{sender_name}}`, `{{agency_name}}` | `pipeline-config.json` → `sender_identity` |
| `{{unsubscribe_line}}`, `{{physical_address}}` | `pipeline-config.json` → `sender_identity` |

**A merge field that resolves to empty must abort that lead's send, not produce "Hi ,".**
Record it in `contacted.csv` as `failed` with the missing field named in `error`. One malformed
greeting reaches one person; a loop that tolerates them reaches everyone.

## The footer is not optional

The last two lines are checked **mechanically** by `send-gate.py`. It refuses any body that does
not contain the exact `unsubscribe_url_base` string and the exact `physical_address` string from
`pipeline-config.json`. This is not the gate being pedantic — an unsubscribe route and a real
postal address are legally required in commercial email in the US (CAN-SPAM) and functionally
required everywhere else. If the agency hosts no unsubscribe page, a `mailto:` opt-out is
acceptable and the operator adds replies to `suppression.csv` by hand.

There is no way to send without them. Do not try to find one.

## What the copy must do

- **Prove you looked.** One concrete, verifiable detail about their business — a product they
  launched, a market they entered, something visible on their site. Not "I noticed you're in
  SaaS." Everyone in their inbox noticed that.
- **Name one problem, not five.** A list of services reads as a brochure. One specific suspected
  problem reads as a person.
- **Ask for two minutes, not a meeting.** The form exists precisely so the first ask is small. A
  cold email that opens with "do you have 30 minutes Thursday" is asking a stranger for their
  afternoon.
- **Be short.** Under 120 words in the body. It will be read on a phone, in a hurry, by someone
  who owes you nothing.

## What the copy must never do

- **Never fabricate.** No invented metric about their business, no "I saw your recent campaign"
  when you saw no such thing, no fake mutual connection, no made-up case-study number. The data
  honesty rules in `advert360-core` apply here with more force than anywhere else in this plugin,
  because this text goes to a stranger who will judge the agency entirely on it.
- **Never imply an existing relationship.** No "following up on my last email" on a first touch.
  No "as discussed."
- **Never use a misleading subject line.** The subject must describe what the email is. This is
  also a CAN-SPAM requirement, not only a courtesy.
- **Never disguise that this is outreach.** The recipient did not ask to hear from you. A message
  that pretends otherwise is the reason cold email has the reputation it has.

## Personalisation without extra cost

SCOUT already holds `company`, `title`, `industry`, `employee_count` and `website` from the free
Apollo search — that is enough for genuine per-lead specificity with no extra API call and no
extra token spend. Reach for `~~seo data` on a prospect's domain only when a campaign is small
enough that per-lead research is genuinely affordable, and say so in the campaign objective.
Never fetch a prospect's site per lead across a 250-lead campaign; that is a research project
wearing a campaign's clothes.
