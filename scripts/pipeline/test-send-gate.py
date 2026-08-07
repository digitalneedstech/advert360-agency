"""Acceptance test for send-gate.py. Standard library only, no test framework.

    python3 scripts/pipeline/test-send-gate.py

Builds a throwaway workspace in a temp dir, drives the gate with synthetic hook payloads,
and asserts the exit code and the refusal reason for every path.

Run this after ANY change to send-gate.py. The gate is the only thing standing between a
confused model and a live mailbox, and its failure mode is silent: a gate that has stopped
firing looks exactly like a well-behaved agent. These 22 cases are how you tell the
difference. The fail-closed case (no workspace) matters most — that is the one where
"allow" would be a guess.
"""
import json, os, shutil, subprocess, sys, tempfile, csv

GATE = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                       else os.path.join(os.path.dirname(__file__), "send-gate.py"))
FOOTER = "\n\nUnsubscribe: https://acme.example/u/abc\nAcme Ltd, 12 Example St, Manchester M1 1AA"
CID = "2026-08-agency-saas-founders"

results = []


def build(ws, *, enabled=True, dry_run=False, halt=False, mode="blocklist",
          suppression=(), policy=(), ledger=(), caps=None, leads=("prospect@target.com",)):
    os.makedirs(ws, exist_ok=True)
    open(os.path.join(ws, "agency.md"), "w").write("# Acme\n")
    p = os.path.join(ws, "pipeline")
    cdir = os.path.join(p, "campaigns", CID)
    os.makedirs(cdir, exist_ok=True)
    if halt:
        open(os.path.join(p, "HALT"), "w").close()
    json.dump({
        "enabled": enabled, "dry_run_default": True,
        "global_caps": {"max_sends_per_day_all_campaigns": 100},
        "sender_identity": {"from_name": "Acme", "from_address": "g@acme.example",
                            "physical_address": "Acme Ltd, 12 Example St, Manchester M1 1AA",
                            "unsubscribe_url_base": "https://acme.example/u/"},
        "domain_policy_mode": mode,
    }, open(os.path.join(p, "pipeline-config.json"), "w"))
    json.dump({"campaign_id": CID, "owner": "agency", "dry_run": dry_run,
               "caps": caps or {"max_sends_per_day": 40, "max_sends_total": 250,
                                "max_enrichments_per_campaign": 10}},
              open(os.path.join(cdir, "campaign.json"), "w"))

    def w(path, cols, rows):
        with open(path, "w", newline="") as f:
            wr = csv.DictWriter(f, fieldnames=cols); wr.writeheader()
            for r in rows: wr.writerow(r)
    w(os.path.join(p, "suppression.csv"),
      ["entry", "entry_type", "reason", "source", "added_at", "added_by"], suppression)
    w(os.path.join(p, "domain-policy.csv"), ["pattern", "policy", "reason", "added_at"], policy)
    w(os.path.join(p, "send-log.csv"),
      ["sent_at_utc", "date", "campaign_id", "owner", "lead_id", "email_domain",
       "message_id", "dry_run"], ledger)
    w(os.path.join(cdir, "leads.csv"), ["lead_id", "email", "enriched"],
      [{"lead_id": "", "email": e, "enriched": "false"} for e in leads])
    return ws


def run(ws, tool, tool_input):
    payload = json.dumps({"tool_name": tool, "tool_input": tool_input, "cwd": ws})
    env = dict(os.environ); env.pop("ADVERT360_WORKSPACE", None)
    r = subprocess.run([sys.executable, GATE], input=payload, capture_output=True,
                       text=True, env=env)
    return r.returncode, (r.stderr or "").strip()


def case(name, expect_code, expect_text, ws, tool, tool_input):
    code, err = run(ws, tool, tool_input)
    ok = code == expect_code and (expect_text.lower() in err.lower() if expect_text else True)
    results.append((ok, name, code, err[:150]))


SEND = "mcp__plugin_advert360-agency_google-workspace__send_gmail_message"
body = f"Hi — quick note. https://forms.gle/x?campaign={CID}{FOOTER}"

root = tempfile.mkdtemp()
try:
    # fast path: a non-send MCP tool must exit 0 without touching anything
    ws = build(os.path.join(root, "fast"))
    case("fast path: apollo search allowed", 0, "", ws,
         "mcp__apollo__apollo_mixed_people_api_search", {"person_titles": ["Founder"]})
    case("fast path: form responses read allowed", 0, "", ws,
         "mcp__plugin_advert360-agency_google-workspace__list_form_responses", {"form_id": "x"})

    # fail closed
    nows = os.path.join(root, "nowhere"); os.makedirs(nows)
    case("no workspace -> fail closed", 2, "could not be located", nows, SEND,
         {"to": "prospect@target.com", "body": body})

    case("HALT engaged", 2, "kill switch", build(os.path.join(root, "halt"), halt=True), SEND,
         {"to": "prospect@target.com", "body": body})
    case("pipeline disabled", 2, "disabled",
         build(os.path.join(root, "dis"), enabled=False), SEND,
         {"to": "prospect@target.com", "body": body})
    case("no recipient parseable", 2, "no recipient", build(os.path.join(root, "norec")), SEND,
         {"body": body})
    case("multiple recipients", 2, "recipients at once", build(os.path.join(root, "multi")), SEND,
         {"to": "a@target.com, b@target.com", "body": body})
    case("suppressed email", 2, "suppression list",
         build(os.path.join(root, "sup"), suppression=[
             {"entry": "prospect@target.com", "entry_type": "email", "reason": "unsubscribed",
              "source": "", "added_at": "", "added_by": ""}]), SEND,
         {"to": "prospect@target.com", "body": body})
    case("suppressed domain (subdomain match)", 2, "suppression list",
         build(os.path.join(root, "supd"), leads=("x@mail.target.com",), suppression=[
             {"entry": "target.com", "entry_type": "domain", "reason": "existing_client",
              "source": "", "added_at": "", "added_by": ""}]), SEND,
         {"to": "x@mail.target.com", "body": body})
    case("domain blocked", 2, "blocked by domain-policy",
         build(os.path.join(root, "blk"), policy=[
             {"pattern": "target.com", "policy": "block", "reason": "competitor",
              "added_at": ""}]), SEND, {"to": "prospect@target.com", "body": body})
    case("allowlist mode, no allow rule", 2, "allowlist",
         build(os.path.join(root, "allow"), mode="allowlist"), SEND,
         {"to": "prospect@target.com", "body": body})
    case("already contacted (global dedupe)", 2, "already been contacted",
         build(os.path.join(root, "dup"), ledger=[
             {"sent_at_utc": "", "date": "2026-01-01", "campaign_id": "old", "owner": "agency",
              "lead_id": "bf599b1cef05", "email_domain": "target.com", "message_id": "",
              "dry_run": "false"}]), SEND, {"to": "prospect@target.com", "body": body})
    case("unattributable campaign", 2, "could not be attributed",
         build(os.path.join(root, "noatt"), leads=("someoneelse@other.com",)), SEND,
         {"to": "prospect@target.com", "body": "no campaign token here" + FOOTER})
    case("missing unsubscribe", 2, "unsubscribe url", build(os.path.join(root, "nounsub")), SEND,
         {"to": "prospect@target.com",
          "body": f"hi {CID} Acme Ltd, 12 Example St, Manchester M1 1AA"})
    case("missing postal address", 2, "postal address", build(os.path.join(root, "noaddr")), SEND,
         {"to": "prospect@target.com",
          "body": f"hi {CID} Unsubscribe: https://acme.example/u/abc"})
    case("dry run", 2, "dry-run",
         build(os.path.join(root, "dry"), dry_run=True), SEND,
         {"to": "prospect@target.com", "body": body})
    case("campaign total cap", 2, "total send cap",
         build(os.path.join(root, "tot"), caps={"max_sends_total": 1, "max_sends_per_day": 40},
               ledger=[{"sent_at_utc": "", "date": "2026-01-01", "campaign_id": CID,
                        "owner": "agency", "lead_id": "zzz", "email_domain": "o.com",
                        "message_id": "", "dry_run": "false"}]), SEND,
         {"to": "prospect@target.com", "body": body})

    # enrichment
    case("personal email reveal forbidden", 2, "reveal_personal_emails",
         build(os.path.join(root, "rev")), "mcp__apollo__apollo_people_bulk_match",
         {"details": [{"email": "prospect@target.com"}], "reveal_personal_emails": True})

    # happy path + ledger
    hp = build(os.path.join(root, "ok"))
    case("happy path allowed", 0, "", hp, SEND, {"to": "prospect@target.com", "body": body})
    rows = list(csv.DictReader(open(os.path.join(hp, "pipeline", "send-log.csv"))))
    results.append((len(rows) == 1 and rows[0]["campaign_id"] == CID
                    and rows[0]["email_domain"] == "target.com" and "@" not in str(rows[0]),
                    "ledger: exactly one row, domain not address", 0, str(rows)))
    # second attempt to the same person must now be refused by dedupe
    case("dedupe fires on second attempt", 2, "already been contacted", hp, SEND,
         {"to": "prospect@target.com", "body": body})

    # dry run must leave the ledger untouched
    dr = build(os.path.join(root, "dry2"), dry_run=True)
    run(dr, SEND, {"to": "prospect@target.com", "body": body})
    n = len(list(csv.DictReader(open(os.path.join(dr, "pipeline", "send-log.csv")))))
    results.append((n == 0, "dry run leaves send-log.csv empty", 0, f"{n} rows"))
finally:
    shutil.rmtree(root, ignore_errors=True)

fails = [r for r in results if not r[0]]
for ok, name, code, err in results:
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"\n        exit={code} {err}"))
print(f"\n{len(results) - len(fails)}/{len(results)} passed")
sys.exit(1 if fails else 0)
