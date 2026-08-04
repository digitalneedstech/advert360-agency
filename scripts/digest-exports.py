#!/usr/bin/env python3
"""Reduce raw marketing exports to a compact digest an agent can read cheaply.

Standard library only - no pandas, no installs. Works on any machine with Python 3.8+.

Usage:
    python3 digest-exports.py <client-dir> [--period YYYY-MM] [--top N]

Reads every CSV/TSV in <client-dir>/data/, writes <client-dir>/cycle-context.md
and appends a row to <client-dir>/metrics/metrics-<period>.csv.

The point: a search terms report with 50,000 rows costs a fortune to put in a model's
context and tells it nothing that the aggregate does not. This script does the arithmetic
in Python, where rows are free, and emits only the decisions-relevant slice.
"""
import csv, sys, os, glob, re, json, argparse
from datetime import date
from collections import defaultdict

MAX_DIGEST_ROWS = 15          # per table in the digest
MAX_TOTAL_LINES = 400         # hard ceiling on the whole digest file

# Column aliases seen across Google Ads, Meta, TikTok, LinkedIn, GA4, Search Console, ESPs.
ALIASES = {
    "impressions": ["impressions", "impr.", "impr", "reach", "sends", "delivered", "recipients"],
    "clicks":      ["clicks", "link clicks", "unique clicks", "clicks (all)", "url clicks"],
    "cost":        ["cost", "spend", "amount spent", "amount spent (usd)", "cost (usd)", "total spend"],
    "conversions": ["conversions", "conv.", "results", "purchases", "leads", "orders", "total conversions"],
    "revenue":     ["conv. value", "conversion value", "total revenue", "revenue", "purchase value",
                    "value", "conv. value / cost"],
    "position":    ["position", "average position", "avg. position", "avg position"],
    "opens":       ["opens", "unique opens", "open rate"],
}
NUMERIC = set(ALIASES) - {"position"}

def norm(s):
    return re.sub(r"[^a-z0-9. ]", "", (s or "").strip().lower())

def to_num(v):
    if v is None: return 0.0
    s = str(v).strip().replace(",", "").replace("$", "").replace("%", "")
    if s in ("", "-", "--", "n/a", "null", "none"): return 0.0
    try: return float(s)
    except ValueError: return 0.0

def sniff(path):
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
        head = f.read(8192); f.seek(0)
        delim = "\t" if path.lower().endswith((".tsv", ".txt")) or head.count("\t") > head.count(",") else ","
        # Platform exports often prepend title/date rows before the real header.
        rows = list(csv.reader(f, delimiter=delim))
    if not rows: return [], []
    best_i, best_score = 0, -1
    for i, r in enumerate(rows[:12]):
        score = sum(1 for c in r if norm(c) in {a for v in ALIASES.values() for a in v})
        if score > best_score and len(r) > 1:
            best_score, best_i = score, i
    header = [norm(c) for c in rows[best_i]]
    return header, [r for r in rows[best_i+1:] if any(c.strip() for c in r)]

def map_cols(header):
    found = {}
    for canon, names in ALIASES.items():
        for i, h in enumerate(header):
            if h in names:
                found[canon] = i; break
    metric_idx = set(found.values())
    dim = next((i for i, h in enumerate(header) if i not in metric_idx and h), 0)
    return found, dim

def fmt(n, money=False):
    if money: return f"${n:,.0f}" if abs(n) >= 100 else f"${n:,.2f}"
    if n == int(n): return f"{int(n):,}"
    return f"{n:,.2f}"

def digest_file(path):
    header, rows = sniff(path)
    if not header or not rows:
        return {"file": os.path.basename(path), "error": "no parseable rows"}
    cols, dim = map_cols(header)
    agg = defaultdict(lambda: defaultdict(float))
    for r in rows:
        if dim >= len(r): continue
        key = r[dim].strip() or "(not set)"
        for canon, i in cols.items():
            if canon in NUMERIC and i < len(r):
                agg[key][canon] += to_num(r[i])
    totals = defaultdict(float)
    for k, m in agg.items():
        for canon, v in m.items(): totals[canon] += v
    return {
        "file": os.path.basename(path),
        "dimension": header[dim] or "(unnamed)",
        "rows": len(rows),
        "groups": len(agg),
        "metrics": sorted(cols),
        "totals": dict(totals),
        "agg": agg,
    }

def derive(m):
    out = {}
    cost, conv, rev, clk, imp = (m.get(k, 0.0) for k in ("cost","conversions","revenue","clicks","impressions"))
    if cost and rev: out["roas"] = rev / cost
    if cost and conv: out["cpa"] = cost / conv
    if clk and imp: out["ctr_pct"] = 100 * clk / imp
    if clk and conv: out["cvr_pct"] = 100 * conv / clk
    if clk and cost: out["cpc"] = cost / clk
    return out

def table(d, sort_key, limit, title, note=""):
    if sort_key not in d["totals"] or not d["agg"]: return []
    ranked = sorted(d["agg"].items(), key=lambda kv: kv[1].get(sort_key, 0), reverse=True)[:limit]
    if not ranked: return []
    keys = [k for k in ("cost","conversions","revenue","clicks","impressions") if k in d["totals"]]
    lines = [f"**{title}**" + (f" — {note}" if note else ""), "",
             "| " + d["dimension"] + " | " + " | ".join(keys) + " | roas |",
             "|" + "---|" * (len(keys) + 2)]
    for name, m in ranked:
        dv = derive(m)
        cells = [fmt(m.get(k, 0), money=(k in ("cost","revenue"))) for k in keys]
        roas = f"{dv['roas']:.2f}x" if "roas" in dv else "-"
        lines.append(f"| {name[:60]} | " + " | ".join(cells) + f" | {roas} |")
    return lines + [""]

def waste(d, min_cost=25.0):
    if "cost" not in d["totals"] or "conversions" not in d["totals"]: return []
    bad = [(k, m) for k, m in d["agg"].items()
           if m.get("cost", 0) >= min_cost and m.get("conversions", 0) == 0]
    if not bad: return []
    bad.sort(key=lambda kv: kv[1]["cost"], reverse=True)
    total = sum(m["cost"] for _, m in bad)
    lines = [f"**Zero-conversion spend** — {len(bad)} groups, {fmt(total, True)} total "
             f"({100*total/d['totals']['cost']:.0f}% of spend)", "",
             f"| {d['dimension']} | cost | clicks |", "|---|---|---|"]
    for k, m in bad[:MAX_DIGEST_ROWS]:
        lines.append(f"| {k[:60]} | {fmt(m['cost'], True)} | {fmt(m.get('clicks',0))} |")
    if len(bad) > MAX_DIGEST_ROWS:
        lines.append(f"| _...{len(bad)-MAX_DIGEST_ROWS} more, {fmt(sum(m['cost'] for _,m in bad[MAX_DIGEST_ROWS:]), True)}_ | | |")
    return lines + [""]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("client_dir")
    ap.add_argument("--period", default=date.today().strftime("%Y-%m"))
    ap.add_argument("--top", type=int, default=MAX_DIGEST_ROWS)
    a = ap.parse_args()

    cdir = os.path.abspath(a.client_dir)
    ddir = os.path.join(cdir, "data")
    if not os.path.isdir(ddir):
        print(f"ERROR: no data/ directory in {cdir}", file=sys.stderr); sys.exit(1)

    files = sorted(f for ext in ("csv","tsv","txt") for f in glob.glob(os.path.join(ddir, f"*.{ext}")))
    if not files:
        print(f"ERROR: no exports found in {ddir}", file=sys.stderr); sys.exit(1)

    out = [f"# Cycle context — {os.path.basename(cdir)}", "",
           f"Generated {date.today().isoformat()} from {len(files)} export(s) for period {a.period}.",
           "Digest only. Raw exports stay on disk — never read them into context. "
           "Re-run this script with a different --period or --top if you need another slice.", ""]
    grand, digests = defaultdict(float), []

    for p in files:
        d = digest_file(p)
        digests.append(d)
        out.append(f"## {d['file']}")
        if d.get("error"):
            out += ["", f"Could not parse: {d['error']}. Check the export format.", ""]; continue
        for k, v in d["totals"].items(): grand[k] += v
        dv = derive(d["totals"])
        tot = " · ".join(f"{k} {fmt(v, money=(k in ('cost','revenue')))}" for k, v in d["totals"].items())
        drv = " · ".join(f"{k} {v:.2f}" for k, v in dv.items())
        out += ["", f"{d['rows']:,} rows reduced to {d['groups']:,} groups by `{d['dimension']}`.", "",
                f"Totals: {tot}" if tot else "No recognised metric columns.",
                f"Derived: {drv}" if drv else "", ""]
        out += table(d, "cost", a.top, "Top by spend")
        out += table(d, "revenue", min(a.top, 10), "Top by revenue")
        out += waste(d)

    out += ["## Combined totals across all exports", ""]
    gd = derive(grand)
    for k, v in grand.items(): out.append(f"- {k}: {fmt(v, money=(k in ('cost','revenue')))}")
    for k, v in gd.items(): out.append(f"- {k}: {v:.2f}")
    out += ["", "> Combined figures may double-count conversions when platforms overlap in "
            "attribution. Use analytics-reported revenue for blended ROAS. Never sum "
            "platform-reported ROAS and present it as blended.", ""]

    if len(out) > MAX_TOTAL_LINES:
        out = out[:MAX_TOTAL_LINES] + ["", f"_Digest truncated at {MAX_TOTAL_LINES} lines. "
                                          f"Re-run with --top 5 for a shorter view._"]

    ctx = os.path.join(cdir, "cycle-context.md")
    with open(ctx, "w", encoding="utf-8") as f: f.write("\n".join(out) + "\n")

    mdir = os.path.join(cdir, "metrics"); os.makedirs(mdir, exist_ok=True)
    snap = os.path.join(mdir, f"metrics-{a.period}.csv")
    cols = ["month","ad_spend","clicks","impressions","conversions","attributed_revenue","blended_roas"]
    row = {"month": a.period, "ad_spend": round(grand.get("cost",0),2),
           "clicks": int(grand.get("clicks",0)), "impressions": int(grand.get("impressions",0)),
           "conversions": round(grand.get("conversions",0),2),
           "attributed_revenue": round(grand.get("revenue",0),2),
           "blended_roas": round(gd["roas"],3) if "roas" in gd else ""}
    exists = os.path.exists(snap)
    with open(snap, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        if not exists: w.writeheader()
        w.writerow(row)

    total_rows = sum(d.get("rows",0) for d in digests)
    print(json.dumps({
        "cycle_context": ctx, "metrics_snapshot": snap,
        "files_processed": len(files), "raw_rows": total_rows,
        "digest_lines": len(out),
        "reduction": f"{total_rows}/{len(out)} rows-to-lines" if total_rows else "n/a",
    }, indent=2))

if __name__ == "__main__":
    main()
