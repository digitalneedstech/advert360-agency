# Prospecting pipeline scripts

Standard library only, Python 3.8+. No pip installs, no vendor SDKs — same rule as
`scripts/fetch/`. These four scripts do the arithmetic and the enforcement; the agents do the
judgement.

| Script | Role | Called by |
| --- | --- | --- |
| `gate.sh` | Launcher for the gate. Finds a Python that actually runs, and fails closed on sends if none does. | the hook |
| `send-gate.py` | **The enforcement point.** Allows or exits 2. Sole writer of `send-log.csv`. | `gate.sh`, never an agent |
| `pipeline-init.py` | Scaffolds `pipeline/` and individual campaigns with correct headers and safe defaults. | operator, `run-prospecting-campaign` |
| `digest-pipeline.py` | Reduces the campaign CSVs to `campaign-context.md`. `--write-metrics` upserts lead columns into a client's metrics snapshot. | cycle stage 0, SIFT |
| `ingest-responses.py` | Watermarked, deduped ingest of Forms API responses from stdin. | cycle stage 0 |
| `check-setup.py` | Read-only readiness report in plain language: prerequisites, config placeholders, suppression, and whether anything can currently send. | operator |
| `test-send-gate.py` | 22 acceptance cases for the gate. Run after any change to it. | operator, CI |

## send-gate.py

The only thing standing between a confused model and a live mailbox. Read the module docstring
before changing it.

Everywhere else in this plugin a rule is a sentence in a skill, which is fine when the worst case
is a bad recommendation in a markdown file. Outbound email leaves the building and cannot be
recalled, so its limits live in a script that exits non-zero — the one mechanism a model cannot
argue with, because the harness discards the call before the tool runs.

**It is invoked through `gate.sh`, not directly, and that indirection is load-bearing.** On Windows
`python3` is frequently the Microsoft Store alias stub: it resolves on PATH, prints "Python was not
found", and exits non-zero without running anything. Claude Code treats a non-zero exit that is not
exactly 2 as a *non-blocking* error — so `python3 send-gate.py` would have skipped the gate and let
the send through while appearing to be protected. `gate.sh` tries `python3`, `python` and `py`,
verifies each actually executes, and if none does it blocks sends while still letting reads
through, so a missing interpreter cannot break Semrush.

It is wired on `matcher: "mcp__.*"` deliberately. A matcher keyed to a specific server name breaks
silently, in the permissive direction, the moment the plugin-vs-user tool-naming prefix differs or
someone renames the server. A broad matcher plus a script that exits 0 in microseconds on any
non-send tool name is both cheaper to reason about and fails safe.

**After any change to `send-gate.py`, run:**

```bash
python3 scripts/pipeline/test-send-gate.py
```

22 cases covering every refusal path, the fast path, the ledger contents, and the fail-closed
case. A gate that has stopped firing looks exactly like a well-behaved agent; this is how you tell
the difference.

## pipeline-init.py

```bash
python3 pipeline-init.py <workspace>
python3 pipeline-init.py <workspace> --campaign saas-founders --owner agency \
        [--target 250] [--per-day 40] [--total 250] [--enrich 250]
```

Everything it writes is inert: `enabled: false`, `dry_run: true`, `status: draft`. An operator who
runs it and walks away sends exactly zero email.

It owns the column definitions. `references/campaign-schema.md` documents them for humans, but
`COLUMNS` and `CAMPAIGN_COLUMNS` in this file are authoritative — if the two disagree, the doc is
stale.

## Conventions

- Never print or log a credential.
- Fail loudly with the real reason. A swallowed error becomes an agent reporting "no responses"
  when the truth is "the form id is wrong".
- Emit a compact JSON summary to stdout so the calling agent learns the outcome in ~10 tokens
  instead of re-reading the files it just wrote.
- Never rewrite the header of an append-only file. Doing so orphans every row beneath it.
