#!/usr/bin/env python3
"""Scaffold the outbound prospecting pipeline, or add a campaign to it.

Standard library only.

Usage:
    python3 pipeline-init.py <workspace>
    python3 pipeline-init.py <workspace> --campaign <objective-slug> --owner agency|<client-slug>
                             [--target N] [--per-day N] [--total N] [--enrich N]

The point: every CSV in this pipeline is read by a script that assumes an exact column
order, and campaign.json is parsed by the send gate on every single send. If an agent
creates these files by hand they will drift, and the drift will be discovered at the worst
possible moment — mid-campaign, with the gate refusing sends for a reason nobody can read.
So the files are created here, once, from one definition.

Everything this script writes is inert and safe. `enabled` is false, `dry_run` is true,
and a campaign starts in `draft`. An operator who runs this and then walks away sends
exactly zero email.
"""
import argparse, csv, json, os, re, sys
from datetime import date

# Column orders. These are the single source of truth; references/campaign-schema.md
# documents them for humans and must be kept in step.
COLUMNS = {
    "suppression.csv": ["entry", "entry_type", "reason", "source", "added_at", "added_by"],
    "domain-policy.csv": ["pattern", "policy", "reason", "added_at"],
    "send-log.csv": ["sent_at_utc", "date", "campaign_id", "owner", "lead_id",
                     "email_domain", "message_id", "dry_run"],
}

CAMPAIGN_COLUMNS = {
    "leads.csv": ["lead_id", "company", "domain", "website", "employee_count", "industry",
                  "country", "region", "contact_first_name", "contact_last_name", "title",
                  "seniority", "email", "linkedin_url", "apollo_person_id", "apollo_org_id",
                  "enriched", "source_query", "sourced_at"],
    "contacted.csv": ["lead_id", "email", "campaign_id", "owner", "send_status", "attempted_at",
                      "sent_at", "message_id", "form_url", "dry_run", "gate_reason", "error"],
    "responses.csv": ["response_id", "campaign_id", "lead_id", "email", "submitted_at",
                      "form_response_id", "company", "website", "budget_band", "timeline",
                      "primary_goal", "current_channels", "decision_role", "notes"],
    "scored.csv": ["response_id", "lead_id", "campaign_id", "owner", "verdict", "score_total",
                   "icp_fit", "budget_signal", "timing", "authority", "rationale",
                   "routed_to", "routed_at", "scored_at"],
}

DEFAULT_CONFIG = {
    "enabled": False,
    "dry_run_default": True,
    "global_caps": {
        "max_sends_per_day_all_campaigns": 100,
        "max_active_campaigns": 3,
    },
    "sender_identity": {
        "from_name": "TODO — your agency name",
        "from_address": "TODO — the mailbox that will send, e.g. growth@youragency.com",
        "physical_address": "TODO — a real postal address. Legally required in every cold email.",
        "unsubscribe_url_base": "TODO — a working opt-out URL, or mailto:unsubscribe@youragency.com",
    },
    "domain_policy_mode": "blocklist",
    "cost_model": {"monthly_prospecting_cost": None, "currency": "USD"},
    "updated": None,
}

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class InitError(Exception):
    pass


def write_csv_header(path, columns):
    """Create the file with its header. Never touch one that already exists — these are
    append-only ledgers and rewriting a header would orphan every row beneath it."""
    if os.path.exists(path):
        return False
    with open(path, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(columns)
    return True


def init_pipeline(workspace):
    if not os.path.exists(os.path.join(workspace, "agency.md")):
        raise InitError(
            f"{workspace} does not contain agency.md, so it is not an ADVERT360 workspace. "
            f"Run onboard-client or create the workspace first — scaffolding a pipeline into "
            f"the wrong folder is worse than not scaffolding one.")
    pipeline = os.path.join(workspace, "pipeline")
    os.makedirs(os.path.join(pipeline, "campaigns"), exist_ok=True)
    created = []
    for name, cols in COLUMNS.items():
        if write_csv_header(os.path.join(pipeline, name), cols):
            created.append(name)
    cfg_path = os.path.join(pipeline, "pipeline-config.json")
    if not os.path.exists(cfg_path):
        cfg = dict(DEFAULT_CONFIG)
        cfg["updated"] = date.today().isoformat()
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
            f.write("\n")
        created.append("pipeline-config.json")
    return pipeline, created


def init_campaign(workspace, objective, owner, target, per_day, total, enrich):
    pipeline = os.path.join(workspace, "pipeline")
    if not os.path.isdir(pipeline):
        raise InitError("pipeline/ does not exist yet. Run this script without --campaign first.")

    if not SLUG_RE.match(objective):
        raise InitError(f"--campaign must be a kebab-case slug; got {objective!r}.")
    if owner != "agency":
        if not SLUG_RE.match(owner):
            raise InitError(f"--owner must be `agency` or a kebab-case client slug; got {owner!r}.")
        # `agency` is a reserved owner value. A client slugged `agency` would make every
        # campaign in the workspace ambiguous about who it belongs to, and the routing step
        # would send that client's leads into onboard-client.
        if not os.path.isdir(os.path.join(workspace, "clients", owner)):
            raise InitError(
                f"No client at clients/{owner}/. Onboard the client first, or use "
                f"--owner agency for a campaign that prospects for the agency itself.")

    cid = f"{date.today().strftime('%Y-%m')}-{owner}-{objective}"
    cdir = os.path.join(pipeline, "campaigns", cid)
    if os.path.exists(cdir):
        raise InitError(f"Campaign {cid} already exists at {cdir}.")
    os.makedirs(cdir)

    for name, cols in CAMPAIGN_COLUMNS.items():
        write_csv_header(os.path.join(cdir, name), cols)

    campaign = {
        "campaign_id": cid,
        "owner": owner,
        "status": "draft",
        "created": date.today().isoformat(),
        "objective": "TODO — one sentence: what a successful response looks like",
        "icp": {
            # For a client-owned campaign SCOUT derives the query from the client's
            # profile.md and writes it back here, so the query that produced a lead list
            # stays auditable and reproducible after the profile changes.
            "source": "campaign" if owner == "agency" else "client_profile",
            "apollo_query": {},
            "target_lead_count": target,
            "exclusions": "Every domain in pipeline/suppression.csv and every client in "
                          "portfolio/roster.csv",
        },
        "caps": {
            "max_sends_per_day": per_day,
            "max_sends_total": total,
            "max_enrichments_per_campaign": enrich,
            "min_seconds_between_sends": 45,
        },
        "dry_run": True,
        "form": {
            "form_id": None,
            "edit_url": None,
            "public_url": None,
            "prefill_entry_map": {},
            "created_at": None,
        },
        "counters": {
            # A reporting cache only. send-log.csv is the cap authority; the gate never
            # reads these numbers. A model that trusts a counter it can itself write has
            # no cap at all.
            "leads_sourced": 0, "leads_enriched": 0, "sent_total": 0,
            "responses": 0, "qualified": 0,
        },
        "last_response_pull": {"index": 0, "at": None},
    }
    with open(os.path.join(cdir, "campaign.json"), "w", encoding="utf-8") as f:
        json.dump(campaign, f, indent=2)
        f.write("\n")
    return cid, cdir


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("workspace")
    p.add_argument("--campaign", help="kebab-case objective slug, e.g. saas-founders")
    p.add_argument("--owner", default="agency", help="`agency` or a client slug")
    p.add_argument("--target", type=int, default=250, help="target lead count to source")
    p.add_argument("--per-day", type=int, default=40, help="max sends per day for this campaign")
    p.add_argument("--total", type=int, default=250, help="max sends total for this campaign")
    p.add_argument("--enrich", type=int, default=250,
                   help="max Apollo enrichments; these spend the operator's credits")
    args = p.parse_args()

    ws = os.path.abspath(args.workspace)
    try:
        pipeline, created = init_pipeline(ws)
        out = {"pipeline": pipeline, "created": created, "enabled": False}
        if args.campaign:
            cid, cdir = init_campaign(ws, args.campaign, args.owner, args.target,
                                      args.per_day, args.total, args.enrich)
            out["campaign_id"] = cid
            out["campaign_dir"] = cdir
            out["status"] = "draft"
    except InitError as e:
        sys.stderr.write(f"pipeline-init: {e}\n")
        return 1
    # Compact JSON so the calling agent learns the outcome in ~10 tokens rather than
    # re-reading the files it just created.
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
