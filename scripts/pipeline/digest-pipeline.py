#!/usr/bin/env python3
"""Reduce a prospecting campaign's CSVs to a compact digest an agent can read cheaply.

Standard library only. The outbound counterpart to digest-exports.py, and it exists for the
same reason: leads.csv, contacted.csv and responses.csv grow monotonically and get consulted
every cycle forever, while reading them costs tokens that tell you nothing the aggregate does
not already say.

Usage:
    python3 digest-pipeline.py <campaign-dir> [--top N]
    python3 digest-pipeline.py <campaign-dir> --write-metrics <client-dir> [--period YYYY-MM]

Writes <campaign-dir>/campaign-context.md. With --write-metrics, also upserts the three lead
columns into <client-dir>/metrics/metrics-<period>.csv.
"""
import argparse, csv, json, os, sys
from collections import Counter
from datetime import date

MAX_ROWS = 10          # per table in the digest
METRIC_COLUMNS = ["month", "blended_roas", "attributed_revenue", "ad_spend", "organic_sessions",
                  "organic_conversions", "email_revenue", "sms_revenue", "leads",
                  "qualified_leads", "cost_per_qualified_lead", "ai_citation_share",
                  "churn_risk_score"]


def rows(path):
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        return []


def get(r, key):
    return (r.get(key) or "").strip()


def table(title, counter, total, top=MAX_ROWS):
    if not counter:
        return []
    out = [f"### {title}", ""]
    for name, n in counter.most_common(top):
        pct = f" ({n / total:.0%})" if total else ""
        out.append(f"- {name or '(unspecified)'} — {n}{pct}")
    return out + [""]


def build_digest(cdir):
    campaign = {}
    try:
        with open(os.path.join(cdir, "campaign.json"), encoding="utf-8") as f:
            campaign = json.load(f)
    except (OSError, ValueError):
        pass

    leads = rows(os.path.join(cdir, "leads.csv"))
    contacted = rows(os.path.join(cdir, "contacted.csv"))
    responses = rows(os.path.join(cdir, "responses.csv"))
    scored = rows(os.path.join(cdir, "scored.csv"))

    cid = campaign.get("campaign_id") or os.path.basename(cdir)
    caps = campaign.get("caps") or {}
    enriched = [r for r in leads if get(r, "enriched").lower() == "true"]
    statuses = Counter(get(r, "send_status") for r in contacted)
    sent = statuses.get("sent", 0)
    blocked = {k: v for k, v in statuses.items() if k.startswith("blocked_")}
    verdicts = Counter(get(r, "verdict") for r in scored)

    L = [f"# Campaign digest — {cid}", "",
         f"Generated {date.today().isoformat()} by digest-pipeline.py. "
         f"Read this file, not the CSVs.", "",
         "## Status", "",
         f"- Status: **{campaign.get('status', 'unknown')}**"
         + ("  ⚠️ **DRY RUN — nothing is being transmitted**" if campaign.get("dry_run") is not False else ""),
         f"- Owner: {campaign.get('owner', 'unknown')}",
         f"- Objective: {campaign.get('objective', '(not set)')}",
         "",
         "## Funnel", "",
         f"| Stage | Count |", "| --- | --- |",
         f"| Sourced | {len(leads)} |",
         f"| Enriched (email revealed) | {len(enriched)} |",
         f"| Send attempts | {len(contacted)} |",
         f"| Actually sent | {sent} |",
         f"| Responses | {len(responses)} |",
         f"| Scored | {len(scored)} |", ""]

    if sent:
        L.append(f"Response rate: **{len(responses) / sent:.1%}** of sent.")
        if verdicts.get("qualified"):
            L.append(f"Qualified rate: **{verdicts['qualified'] / sent:.1%}** of sent.")
        L.append("")

    # Headroom is the number an operator actually acts on: how many more can go out today.
    L += ["## Cap headroom", ""]
    for label, cap, used in (
            ("Total sends", caps.get("max_sends_total"), sent),
            ("Enrichments", caps.get("max_enrichments_per_campaign"), len(enriched))):
        if isinstance(cap, int):
            L.append(f"- {label}: {used}/{cap} — {max(0, cap - used)} remaining")
    if isinstance(caps.get("max_sends_per_day"), int):
        L.append(f"- Daily send cap: {caps['max_sends_per_day']} per day")
    eligible = sum(1 for r in enriched if get(r, "email")) - len(contacted)
    L += [f"- Leads enriched but not yet attempted: {max(0, eligible)}", ""]

    if blocked:
        # Why a campaign stalled, without anyone reading a log.
        L += ["## Blocked attempts", "",
              "A campaign that is not progressing is usually explained here.", ""]
        for k, v in sorted(blocked.items(), key=lambda kv: -kv[1]):
            L.append(f"- `{k}` — {v}")
        L.append("")
    if statuses.get("dry_run"):
        L += [f"## Dry run", "",
              f"{statuses['dry_run']} sends were simulated and **not transmitted**. "
              f"Set `dry_run: false` in campaign.json to go live.", ""]
    if statuses.get("failed"):
        L += [f"## Failures", "",
              f"{statuses['failed']} attempts were allowed by the gate but errored at the API. "
              f"Check the `error` column in contacted.csv.", ""]

    L += table("Industries sourced", Counter(get(r, "industry") for r in leads), len(leads))
    L += table("Titles sourced", Counter(get(r, "title") for r in leads), len(leads))

    if responses:
        L += ["## Who responded", ""]
        for col, title in (("budget_band", "Budget band"), ("timeline", "Timeline"),
                           ("primary_goal", "Primary goal"), ("decision_role", "Decision role")):
            L += table(title, Counter(get(r, col) for r in responses), len(responses))
    if scored:
        L += table("Verdicts", verdicts, len(scored))

    return "\n".join(L).rstrip() + "\n", {
        "sourced": len(leads), "enriched": len(enriched), "sent": sent,
        "responses": len(responses), "qualified": verdicts.get("qualified", 0),
        "blocked": sum(blocked.values()),
    }


def upsert_metrics(client_dir, period, leads_n, qualified_n, cost):
    """Add the three lead columns to the period's metrics row without clobbering the others.

    Header-aware on purpose. digest-exports.py writes a narrower header than the schema in
    client-workspace-schema.md, so a blind append would leave two incompatible row shapes in
    one file. Read what is there, widen it, rewrite the period's row.
    """
    mdir = os.path.join(client_dir, "metrics")
    os.makedirs(mdir, exist_ok=True)
    path = os.path.join(mdir, f"metrics-{period}.csv")
    existing = rows(path)
    header = list(existing[0].keys()) if existing else []
    for col in METRIC_COLUMNS:
        if col not in header:
            header.append(col)

    updates = {"month": period, "leads": str(leads_n), "qualified_leads": str(qualified_n)}
    # An empty cell means unknown. A zero here would claim the agency generates free leads.
    updates["cost_per_qualified_lead"] = (
        f"{cost / qualified_n:.2f}" if (cost is not None and qualified_n) else "")

    out, found = [], False
    for r in existing:
        if (r.get("month") or "").strip() == period:
            r.update(updates)
            found = True
        out.append({c: r.get(c, "") for c in header})
    if not found:
        out.append({c: updates.get(c, "") for c in header})

    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        w.writerows(out)
    return path


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("campaign_dir")
    p.add_argument("--write-metrics", metavar="CLIENT_DIR")
    p.add_argument("--period", default=date.today().strftime("%Y-%m"))
    p.add_argument("--cost", type=float, default=None,
                   help="monthly prospecting cost; omit to leave cost_per_qualified_lead empty")
    args = p.parse_args()

    cdir = os.path.abspath(args.campaign_dir)
    if not os.path.isdir(cdir):
        sys.stderr.write(f"digest-pipeline: no campaign directory at {cdir}\n")
        return 1

    text, summary = build_digest(cdir)
    out_path = os.path.join(cdir, "campaign-context.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(text)
    summary["digest"] = out_path

    if args.write_metrics:
        summary["metrics"] = upsert_metrics(
            os.path.abspath(args.write_metrics), args.period,
            summary["responses"], summary["qualified"], args.cost)

    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
