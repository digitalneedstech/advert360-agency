#!/usr/bin/env python3
"""Ingest Google Forms responses into a campaign's responses.csv.

Standard library only. Reads raw Forms API JSON on stdin, writes deduped rows, advances the
watermark in campaign.json.

Usage:
    <forms api response json> | python3 ingest-responses.py <campaign-dir>

Why a script and not the agent: the raw response payload is verbose and arrives in context
already, so the least it can do is not get re-read on every cycle. This deduplicates on the
Forms API's own responseId, maps the fixed question set onto the fixed responses.csv columns,
and advances last_response_pull so the next poll asks only for what is new. A quiet week then
costs one empty read.

Accepts either the Forms API shape ({"responses": [{responseId, createTime, answers: {...}}]})
or a plain list of already-flattened {column: value} dicts, so a manual paste also works.
"""
import argparse, csv, json, os, sys
from datetime import datetime, timezone

COLUMNS = ["response_id", "campaign_id", "lead_id", "email", "submitted_at", "form_response_id",
           "company", "website", "budget_band", "timeline", "primary_goal",
           "current_channels", "decision_role", "notes"]

# Question title fragments -> column. Matched case-insensitively as substrings, because form
# titles get reworded and a mapping that breaks on punctuation is a mapping that silently
# dumps everything into notes. Keep in step with references/form-template.md.
TITLE_MAP = [
    ("lead_id", "lead_id"), ("reference", "lead_id"),
    ("campaign_id", "campaign_id"),
    ("work email", "email"), ("email", "email"),
    ("company", "company"),
    ("website", "website"),
    ("spending", "budget_band"), ("budget", "budget_band"),
    ("looking to make a change", "timeline"), ("timeline", "timeline"),
    ("trying to achieve", "primary_goal"), ("goal", "primary_goal"),
    ("channels", "current_channels"),
    ("role in choosing", "decision_role"), ("your role", "decision_role"),
    ("anything else", "notes"),
]


def column_for(title):
    t = (title or "").strip().lower()
    for frag, col in TITLE_MAP:
        if frag in t:
            return col
    return None


def flatten_response(item):
    """Turn one Forms API response object into a {column: value} dict.

    Unmapped questions are not discarded — they are folded into notes as "Question: answer".
    Dropping an answer a prospect took the trouble to write is worse than a slightly long
    notes field.
    """
    out = {"form_response_id": item.get("responseId") or "",
           "submitted_at": item.get("lastSubmittedTime") or item.get("createTime") or ""}
    extras = []
    for ans in (item.get("answers") or {}).values():
        title = ans.get("questionTitle") or ans.get("title") or ""
        values = [a.get("value", "") for a in
                  ((ans.get("textAnswers") or {}).get("answers") or [])]
        value = "; ".join(v for v in values if v)
        col = column_for(title)
        if col and not out.get(col):
            out[col] = value
        elif value:
            extras.append(f"{title}: {value}")
    if extras:
        out["notes"] = "; ".join(filter(None, [out.get("notes", ""), *extras]))
    return out


def load_leads(cdir):
    by_email, by_id = {}, set()
    try:
        with open(os.path.join(cdir, "leads.csv"), newline="", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                e = (r.get("email") or "").strip().lower()
                lid = (r.get("lead_id") or "").strip()
                if e:
                    by_email[e] = lid
                if lid:
                    by_id.add(lid)
    except FileNotFoundError:
        pass
    return by_email, by_id


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("campaign_dir")
    args = p.parse_args()
    cdir = os.path.abspath(args.campaign_dir)
    cpath = os.path.join(cdir, "campaign.json")
    if not os.path.exists(cpath):
        sys.stderr.write(f"ingest-responses: no campaign.json at {cpath}\n")
        return 1

    raw = sys.stdin.read().strip()
    if not raw:
        print(json.dumps({"new": 0, "skipped_duplicate": 0, "note": "empty input"}))
        return 0
    try:
        data = json.loads(raw)
    except ValueError as e:
        sys.stderr.write(f"ingest-responses: stdin is not valid JSON ({e})\n")
        return 1

    items = data.get("responses", data) if isinstance(data, dict) else data
    if not isinstance(items, list):
        sys.stderr.write("ingest-responses: expected a list of responses\n")
        return 1

    with open(cpath, encoding="utf-8") as f:
        campaign = json.load(f)
    cid = campaign.get("campaign_id") or os.path.basename(cdir)

    rpath = os.path.join(cdir, "responses.csv")
    existing = []
    try:
        with open(rpath, newline="", encoding="utf-8-sig") as f:
            existing = list(csv.DictReader(f))
    except FileNotFoundError:
        pass
    seen = {(r.get("form_response_id") or "").strip() for r in existing}
    by_email, known_ids = load_leads(cdir)

    new_rows, dupes, unmatched = [], 0, 0
    for item in items:
        row = flatten_response(item) if isinstance(item, dict) and "answers" in item else dict(item)
        frid = (row.get("form_response_id") or "").strip()
        if frid and frid in seen:
            dupes += 1
            continue
        seen.add(frid)

        email = (row.get("email") or "").strip().lower()
        lid = (row.get("lead_id") or "").strip()
        # The prefilled lead_id is respondent-editable, so it is a hint, not a fact. Fall back
        # to the email, and flag a mismatch rather than trusting the submitted value.
        if lid not in known_ids:
            fallback = by_email.get(email, "")
            if lid and fallback and lid != fallback:
                row["notes"] = "; ".join(filter(None, [
                    row.get("notes", ""), f"lead_id mismatch: form said {lid}, matched {fallback} by email"]))
            if not fallback and lid:
                row["notes"] = "; ".join(filter(None, [
                    row.get("notes", ""), f"lead_id {lid} not in this campaign's leads.csv"]))
                unmatched += 1
            lid = fallback or lid

        row["lead_id"] = lid
        row["campaign_id"] = cid
        row["email"] = email
        row["response_id"] = frid or f"{cid}-{len(existing) + len(new_rows) + 1}"
        new_rows.append({c: row.get(c, "") for c in COLUMNS})

    if new_rows:
        exists = os.path.exists(rpath)
        with open(rpath, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS)
            if not exists:
                w.writeheader()
            w.writerows(new_rows)

    watermark = campaign.get("last_response_pull") or {}
    watermark["index"] = int(watermark.get("index") or 0) + len(items)
    watermark["at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    campaign["last_response_pull"] = watermark
    counters = campaign.get("counters") or {}
    counters["responses"] = len(existing) + len(new_rows)
    campaign["counters"] = counters
    with open(cpath, "w", encoding="utf-8") as f:
        json.dump(campaign, f, indent=2)
        f.write("\n")

    print(json.dumps({"new": len(new_rows), "skipped_duplicate": dupes,
                      "unmatched_lead_id": unmatched, "total": len(existing) + len(new_rows)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
