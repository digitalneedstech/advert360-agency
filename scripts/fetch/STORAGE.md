# Where to keep your credentials

Read the first section, pick your tier, stop reading. Most people belong in Tier 0 or Tier 2.

## The one rule

**Never put a platform token inside your Cowork folder, and never paste one into a chat.**

The Cowork folder is readable by anything with access to it — cloud sync, colleagues, backup
software, and the AI assistant itself. Chat messages end up in conversation transcripts. Account ids
in either place are harmless. Tokens are not.

If you have already pasted a token into a chat, rotate it. It is in a transcript now.

## Pick your tier

### Tier 0 — No credentials at all (start here if you are not technical)

**Skip the fetch layer entirely and use manual exports.** This is a legitimate choice, not a
consolation prize. Everything in the plugin works: every agent, every skill, every report.

Set up a scheduled export inside each platform — Google Ads, Meta, GA4 and the rest can all email
or drop a recurring report. Save the files into `clients/<slug>/data/` named
`<source>-<YYYY-MM>.csv`. That is the whole setup. Ten minutes a month, zero credentials anywhere,
nothing to secure or rotate.

Choose this if you are a solo operator or a small agency, you do not have an IT function, or the
phrase "environment variable" is not something you want to deal with. You can move up later.

### Tier 1 — Config file in the workspace (quickest, weakest)

`credentials.json` at your workspace root with tokens written directly in it.

Works immediately. Also means your tokens sit in a folder that is synced to the cloud and readable
by your AI assistant. The scripts will warn you on every run, and the warning is correct.

Only acceptable as a short-lived test on a throwaway or read-only token. Add the file to
`.gitignore` before you create it. Do not leave a real agency setup here.

### Tier 2 — OS credential store (recommended for most agencies)

Run the wizard once and it handles everything:

```bash
python3 scripts/fetch/setup.py
```

It asks for your tokens without echoing them, stores each one in your operating system's credential
store, writes a config file containing only account ids and secret *names*, sets file permissions to
owner-only, and prints the scheduling command for your machine.

| Your OS | Where secrets actually go |
| ------- | ------------------------- |
| macOS   | Keychain (`security`) |
| Windows | DPAPI, encrypted per Windows user account |
| Linux   | Secret Service via libsecret (`apt install libsecret-tools`) |

The resulting config file looks like this and is safe to sync, back up, or show a colleague:

```json
"google_ads": {
  "developer_token": "keychain:GOOGLE_ADS_DEVELOPER_TOKEN",
  "refresh_token": "keychain:GOOGLE_ADS_REFRESH_TOKEN",
  "customers": { "momentum-store": "9876543210" }
}
```

Secrets are encrypted at rest by the OS, tied to your login, absent from every file and shell
profile, and invisible in a process listing. If the credential store is unavailable the wizard falls
back to `${ENV_VAR}` references and tells you so.

### Tier 3 — Managed secret manager (agencies with an IT function)

Keep secrets in AWS Secrets Manager, Azure Key Vault, GCP Secret Manager, 1Password, HashiCorp
Vault, or whatever your organisation already runs. Have your scheduled job export them as
environment variables for the duration of the run, and keep `${ENV_VAR}` references in the config.

Choose this if you have more than a handful of clients, staff turnover, compliance obligations, or a
client contract with security requirements attached. It gives you rotation, audit trails, and
revocation that the desktop stores cannot.

## Where the config file itself goes

Outside the workspace, always. The wizard defaults to:

- macOS and Linux: `~/.advert360/credentials.json`
- Windows: `%USERPROFILE%\.advert360\credentials.json`

Then point the scripts at it:

```bash
export ADVERT360_CREDENTIALS="$HOME/.advert360/credentials.json"    # add to ~/.bashrc or ~/.zshrc
```

```powershell
setx ADVERT360_CREDENTIALS "$env:USERPROFILE\.advert360\credentials.json"
```

## Where the scripts run

**On your machine. Not in an AI assistant's session.**

An assistant's shell is an isolated virtual machine. It does not inherit your environment variables
or your credential store, so credential references cannot resolve there — and you would not want
platform tokens reachable from a session that keeps transcripts anyway.

The working arrangement:

1. A scheduled task on your machine runs the fetch and writes CSVs into the workspace
2. Claude reads the digest of those CSVs and runs the marketing cycle
3. Claude never sees a credential, because it never needs one

The wizard prints the exact `cron` or `schtasks` command for your OS at the end.

## Rotation and offboarding

Rotate a token by re-running the wizard for that one source; it overwrites the stored secret and the
config needs no edit. Revoke at the platform end too — removing your copy does not invalidate it.

When staff leave, rotate anything they had access to. When a **client** leaves, revoke your access to
their accounts and delete their entry from the id maps. If the agency owns any of their accounts, the
portability note in their `profile.md` covers what happens to the data — deal with it then, having
raised it at signing.

## Quick answers

**Can I keep it in the Cowork folder?** Only if every value is a `keychain:` or `${ENV_VAR}`
reference. Then the file holds nothing secret and its location stops mattering. Tokens written
literally, no.

**Can I let Claude run the fetch?** No. The sandbox has no access to your secrets by design. Have
Claude run the cycle instead, after your scheduled fetch.

**Multiple people at the agency?** Each person runs the wizard on their own machine with their own
credentials. Do not share a config file with literal secrets. Above three or four people, move to
Tier 3.

**Client wants their token not stored at all?** Tier 0 for that client — manual exports only. Record
it in their `profile.md` under Data sources so nobody wonders why the fetch skips them.
