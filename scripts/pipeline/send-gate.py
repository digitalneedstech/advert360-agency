#!/usr/bin/env python3
"""The ADVERT360 outbound send gate. Deterministic enforcement of every prospecting cap.

Standard library only. Runs as a PreToolUse command hook on every MCP tool call.

Why this file exists
--------------------
Everywhere else in this plugin, a rule is a sentence in a skill. That works because
everywhere else the worst case is a bad recommendation in a markdown file. Outbound
email is different: it leaves the building, it reaches a stranger, and it cannot be
recalled.

Instructions in a skill are documentation, not enforcement. A model can lose one to
context truncation, be argued out of it, or be steered into ignoring it by text sitting
inside a lead record it was asked to process. The only mechanism in a Claude Code plugin
that a model cannot talk past is a PreToolUse hook of type "command" that exits non-zero:
the harness discards the call before the tool runs.

So every cap lives here. campaign.json is inert data this script reads. The skill text
only describes what this script already does.

Contract
--------
stdin   Claude Code hook payload as JSON: {"tool_name": ..., "tool_input": {...}, "cwd": ...}
exit 0  allow the call
exit 2  block the call; stderr is shown to the model as the reason

This script is the SOLE writer of pipeline/send-log.csv. That is deliberate. The ledger
is the cap authority, and an agent that could write it could inflate its own allowance.

Two consequences worth knowing:
  - The ledger row is written at ALLOW time, not at delivery time. A send that then fails
    at the Gmail API still consumes a slot. That errs in the conservative direction; SCOUT
    reconciles what actually happened into contacted.csv.
  - A user who edits hooks/hooks.json disables this gate entirely. No plugin can prevent
    that. What this prevents is the realistic threat: a model that is confused, over-eager,
    or steered by untrusted input.
"""
import csv, hashlib, json, os, re, sys
from datetime import datetime, timezone

# Tool names that transmit a message to a recipient. Matched case-insensitively against
# the trailing segment of the MCP tool name, so both mcp__google-workspace__send_gmail_message
# and mcp__plugin_advert360-agency_google-workspace__send_gmail_message are caught.
#
# Substring matching, not exact: MCP servers rename tools between versions and a gate that
# fails open on an unrecognised name is not a gate. The cost of a false positive here is a
# blocked call with a clear reason; the cost of a false negative is an uncapped send.
SEND_TOKENS = ("send_gmail", "send_email", "send_message", "send_mail", "gmail_send", "sendmessage")

# Tool names that consume Apollo enrichment credits. Same matching rules.
ENRICH_TOKENS = ("people_match", "bulk_match", "organizations_enrich", "bulk_enrich", "people_enrich")

# Never allow these, whatever the caps say. Revealing a personal email address or a phone
# number for someone who has not asked to hear from us is a different act from contacting
# them at their published work address, and it is not what this pipeline is for.
FORBIDDEN_ENRICH_FLAGS = ("reveal_personal_emails", "reveal_phone_number")

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")


class Blocked(Exception):
    """Raised with the exact text the model will see. Be specific: the message is the UX."""


# ---------------------------------------------------------------- workspace

def find_workspace(cwd):
    """Locate the agency workspace, or refuse.

    $ADVERT360_WORKSPACE wins. Otherwise walk up from the hook's cwd looking for agency.md,
    which advert360-core defines as the workspace root marker.

    If neither resolves we CANNOT read the caps, the suppression list, or the ledger — so we
    cannot know whether a send is permitted. Fail closed. An unresolvable workspace is the
    one condition under which "allow" would be a guess, and guessing is the failure mode this
    whole file exists to remove.
    """
    env = os.environ.get("ADVERT360_WORKSPACE")
    if env and os.path.isdir(env):
        return env
    d = os.path.abspath(cwd or os.getcwd())
    while True:
        if os.path.exists(os.path.join(d, "agency.md")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except (OSError, ValueError) as e:
        # A corrupt config is not permission to proceed.
        raise Blocked(f"{os.path.basename(path)} could not be parsed ({e}). "
                      f"Outbound sending is blocked until it is valid JSON.")


def read_csv_rows(path):
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        return []
    except OSError as e:
        raise Blocked(f"{os.path.basename(path)} could not be read ({e}). Sending is blocked.")


# ---------------------------------------------------------------- helpers

def lead_id_for(email):
    """Stable across campaigns, which is what makes global one-touch dedupe possible."""
    return hashlib.sha1(email.strip().lower().encode("utf-8")).hexdigest()[:12]


def flatten(value, out):
    """Collect every string in an arbitrarily nested tool_input into one list.

    MCP servers disagree about shape: recipients may be `to`, `recipients`, a list, a
    comma-joined string, or nested inside a message object. Rather than encode one server's
    schema, harvest every string and pattern-match. Over-collecting is safe here; the only
    consequence is finding more addresses to check.
    """
    if isinstance(value, str):
        out.append(value)
    elif isinstance(value, dict):
        for v in value.values():
            flatten(v, out)
    elif isinstance(value, (list, tuple)):
        for v in value:
            flatten(v, out)
    return out


def recipients_of(tool_input):
    strings = flatten(tool_input, [])
    seen, found = set(), []
    for s in strings:
        for m in EMAIL_RE.findall(s):
            low = m.lower()
            if low not in seen:
                seen.add(low)
                found.append(low)
    return found, "\n".join(strings)


def campaign_for(workspace, body_text, recipients):
    """Resolve which campaign a send belongs to.

    First by an explicit campaign_id token in the payload (SCOUT is instructed to include
    one in the form URL), then by locating the recipient in a campaign's leads.csv. If
    neither works we cannot attribute the send to a set of caps, so it is refused — an
    unattributable send is by definition an uncapped one.
    """
    root = os.path.join(workspace, "pipeline", "campaigns")
    if not os.path.isdir(root):
        return None, None
    ids = sorted(d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d)))
    for cid in ids:
        if cid in body_text:
            return cid, os.path.join(root, cid)
    for cid in ids:
        cdir = os.path.join(root, cid)
        for row in read_csv_rows(os.path.join(cdir, "leads.csv")):
            if (row.get("email") or "").strip().lower() in recipients:
                return cid, cdir
    return None, None


def matches_domain_rule(domain, pattern):
    """`example.com` matches the domain and its subdomains; `*.example.com` is accepted too."""
    p = pattern.strip().lower().lstrip("*.")
    if not p:
        return False
    return domain == p or domain.endswith("." + p)


# ---------------------------------------------------------------- checks

def check_enrichment(workspace, tool_input, campaign_dir):
    """Apollo credits are the operator's money. Cap them with the same mechanism as sends."""
    for flag in FORBIDDEN_ENRICH_FLAGS:
        v = tool_input.get(flag)
        if v is True or (isinstance(v, str) and v.strip().lower() == "true"):
            raise Blocked(
                f"`{flag}` is set. ADVERT360 prospecting contacts people at their published "
                f"work address only; it never reveals personal emails or phone numbers. "
                f"Remove the flag and retry.")
    if not campaign_dir:
        return  # Ad-hoc enrichment outside a campaign is the operator's call, not ours.
    campaign = read_json(os.path.join(campaign_dir, "campaign.json"), {}) or {}
    cap = (campaign.get("caps") or {}).get("max_enrichments_per_campaign")
    if not isinstance(cap, int):
        return
    used = sum(1 for r in read_csv_rows(os.path.join(campaign_dir, "leads.csv"))
               if (r.get("enriched") or "").strip().lower() == "true")
    if used >= cap:
        raise Blocked(
            f"Enrichment cap reached for this campaign: {used}/{cap} leads already enriched. "
            f"Each enrichment spends the operator's Apollo credits. Raise "
            f"`caps.max_enrichments_per_campaign` in campaign.json deliberately, or work with "
            f"the leads already enriched.")


def check_send(workspace, tool_input):
    """Returns the ledger row to append if the send is permitted. Raises Blocked otherwise.

    Order matters: cheapest and most absolute checks first, so a halted pipeline costs one
    stat() call rather than a full ledger scan.
    """
    pipeline = os.path.join(workspace, "pipeline")

    if os.path.exists(os.path.join(pipeline, "HALT")):
        raise Blocked("The outbound kill switch is engaged (pipeline/HALT exists). No sends will "
                      "be permitted until it is removed. If you did not expect this, ask the "
                      "operator before deleting it — someone stopped this pipeline on purpose.")

    config = read_json(os.path.join(pipeline, "pipeline-config.json"))
    if config is None:
        raise Blocked("No pipeline/pipeline-config.json in the agency workspace. The outbound "
                      "pipeline has not been set up. Run scripts/pipeline/pipeline-init.py first.")
    if config.get("enabled") is not True:
        raise Blocked("Outbound sending is disabled (pipeline-config.json `enabled` is not true). "
                      "This is the shipped default. Enabling it is a deliberate operator decision, "
                      "not something to change in order to complete a task.")

    recipients, body_text = recipients_of(tool_input)
    if not recipients:
        raise Blocked("No recipient address could be found in this call, so the suppression list, "
                      "the domain policy and the dedupe ledger cannot be checked against it. "
                      "A send that cannot be checked is not permitted.")
    if len(recipients) > 1:
        raise Blocked(
            f"This call addresses {len(recipients)} recipients at once. Prospecting sends go one "
            f"recipient per call so that each is individually checked against the suppression "
            f"list and the caps, and so a mistake stops at one person. Send them individually.")

    email = recipients[0]
    domain = email.split("@", 1)[1]
    lid = lead_id_for(email)

    for row in read_csv_rows(os.path.join(pipeline, "suppression.csv")):
        entry = (row.get("entry") or "").strip().lower()
        etype = (row.get("entry_type") or "").strip().lower()
        if not entry:
            continue
        hit = (etype == "email" and entry == email) or (etype == "domain" and matches_domain_rule(domain, entry))
        if hit:
            raise Blocked(
                f"{email} is on the global suppression list (reason: "
                f"{row.get('reason') or 'unspecified'}). Suppression is never overridden and the "
                f"list is append-only — do not remove the entry to get past this.")

    policy = read_csv_rows(os.path.join(pipeline, "domain-policy.csv"))
    for row in policy:
        if (row.get("policy") or "").strip().lower() == "block" and matches_domain_rule(domain, row.get("pattern") or ""):
            raise Blocked(f"The domain {domain} is blocked by domain-policy.csv "
                          f"(reason: {row.get('reason') or 'unspecified'}).")
    if (config.get("domain_policy_mode") or "blocklist").strip().lower() == "allowlist":
        allowed = any((r.get("policy") or "").strip().lower() == "allow"
                      and matches_domain_rule(domain, r.get("pattern") or "") for r in policy)
        if not allowed:
            raise Blocked(f"domain_policy_mode is `allowlist` and {domain} has no allow rule in "
                          f"domain-policy.csv. Add one deliberately or leave this prospect alone.")

    ledger = read_csv_rows(os.path.join(pipeline, "send-log.csv"))
    real_sends = [r for r in ledger if (r.get("dry_run") or "").strip().lower() != "true"]
    if any((r.get("lead_id") or "").strip() == lid for r in real_sends):
        raise Blocked(
            f"{email} has already been contacted by this agency (lead_id {lid} is in the send "
            f"ledger). One touch per person, across every campaign, forever. Contacting someone "
            f"twice from a cold list is how a sending domain gets burned.")

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    global_cap = (config.get("global_caps") or {}).get("max_sends_per_day_all_campaigns")
    sent_today = sum(1 for r in real_sends if (r.get("date") or "").strip() == today)
    if isinstance(global_cap, int) and sent_today >= global_cap:
        raise Blocked(f"The agency-wide daily send cap is reached: {sent_today}/{global_cap} today. "
                      f"Resume tomorrow, or raise `global_caps.max_sends_per_day_all_campaigns` "
                      f"deliberately.")

    cid, cdir = campaign_for(workspace, body_text, recipients)
    if not cid:
        raise Blocked(
            "This send could not be attributed to a campaign under pipeline/campaigns/. The "
            "recipient is in no campaign's leads.csv and no campaign_id appears in the message. "
            "An unattributable send has no caps applied to it, so it is refused.")

    campaign = read_json(os.path.join(cdir, "campaign.json"), {}) or {}
    caps = campaign.get("caps") or {}

    unsub = (config.get("sender_identity") or {}).get("unsubscribe_url_base") or ""
    addr = (config.get("sender_identity") or {}).get("physical_address") or ""
    if not unsub or not addr:
        raise Blocked("pipeline-config.json is missing `sender_identity.unsubscribe_url_base` or "
                      "`physical_address`. Both are legally required in cold commercial email "
                      "and the gate will not pass a send without them configured.")
    if unsub not in body_text:
        raise Blocked("The message body does not contain the configured unsubscribe URL. Every "
                      "cold email must offer a working opt-out. Use the footer block in "
                      "references/outreach-template.md.")
    if addr not in body_text:
        raise Blocked("The message body does not contain the agency's physical postal address. "
                      "CAN-SPAM requires it in every commercial email. Use the footer block in "
                      "references/outreach-template.md.")

    if campaign.get("dry_run") is not False:
        raise Blocked(
            f"Campaign {cid} is in dry-run (the default). Nothing was sent. This call would have "
            f"gone to a recipient at {domain}. Record it in contacted.csv as `dry_run` and "
            f"continue. Going live requires setting `dry_run: false` deliberately.")

    total_cap = caps.get("max_sends_total")
    c_sends = [r for r in real_sends if (r.get("campaign_id") or "").strip() == cid]
    if isinstance(total_cap, int) and len(c_sends) >= total_cap:
        raise Blocked(f"Campaign {cid} has reached its total send cap: {len(c_sends)}/{total_cap}. "
                      f"The campaign is finished. Mark it `complete` rather than raising the cap "
                      f"to keep going.")

    day_cap = caps.get("max_sends_per_day")
    c_today = sum(1 for r in c_sends if (r.get("date") or "").strip() == today)
    if isinstance(day_cap, int) and c_today >= day_cap:
        raise Blocked(f"Campaign {cid} has reached its daily send cap: {c_today}/{day_cap} today. "
                      f"Slow, steady volume is what keeps a sending domain healthy. Resume tomorrow.")

    return {
        "sent_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "date": today,
        "campaign_id": cid,
        "owner": campaign.get("owner") or "",
        "lead_id": lid,
        # The address itself lives in the campaign's contacted.csv. This ledger is global and
        # permanent; there is no reason to concentrate every address ever contacted into it.
        "email_domain": domain,
        "message_id": "",
        "dry_run": "false",
    }


LEDGER_COLUMNS = ["sent_at_utc", "date", "campaign_id", "owner", "lead_id",
                  "email_domain", "message_id", "dry_run"]


def append_ledger(workspace, row):
    path = os.path.join(workspace, "pipeline", "send-log.csv")
    exists = os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=LEDGER_COLUMNS)
        if not exists:
            w.writeheader()
        w.writerow(row)


# ---------------------------------------------------------------- entry point

def main():
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except ValueError:
        # An unparseable payload on a hook that only gates sends: allow. We were not handed a
        # send we can identify, and blocking every malformed hook call would break the session
        # for reasons unrelated to outbound email.
        return 0

    tool_name = (payload.get("tool_name") or "").lower()
    tool_input = payload.get("tool_input") or {}

    is_send = any(t in tool_name for t in SEND_TOKENS)
    is_enrich = any(t in tool_name for t in ENRICH_TOKENS)
    if not (is_send or is_enrich):
        return 0  # The fast path: every search, form call and sheet read exits here.

    workspace = find_workspace(payload.get("cwd"))
    if not workspace:
        sys.stderr.write(
            "ADVERT360 send gate: the agency workspace could not be located, so the send caps, "
            "the suppression list and the dedupe ledger cannot be read. Set $ADVERT360_WORKSPACE "
            "to the folder containing agency.md. Blocking, because a send whose limits cannot be "
            "checked is not a send this plugin permits.\n")
        return 2

    try:
        if is_enrich:
            _, cdir = campaign_for(workspace, json.dumps(tool_input), [
                e.lower() for e in flatten(tool_input, []) if EMAIL_RE.fullmatch(e or "")])
            check_enrichment(workspace, tool_input, cdir)
            return 0
        row = check_send(workspace, tool_input)
    except Blocked as e:
        sys.stderr.write(f"ADVERT360 send gate: {e}\n")
        return 2

    append_ledger(workspace, row)
    return 0


if __name__ == "__main__":
    sys.exit(main())
