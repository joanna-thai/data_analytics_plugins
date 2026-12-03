#!/usr/bin/env python3
"""Period-over-period contribution analysis for a metric, by segment.

Answers "which segments explain the change in metric X between two periods?"
for every dimension column in a CSV, and — for ratio metrics — splits the change
into a *mix* effect (segment weights shifted) and a *rate* effect (segment rates
changed).

Input: a tidy CSV, one row per (period, dimension values...) with either
  * an additive metric column            (--metric revenue), or
  * numerator + denominator columns       (--numerator orders --denominator sessions)
Rows are summed per segment, so pre-aggregated or row-level data both work.

Additive metric:
    delta_i = compare_i − base_i ;  share_i = delta_i / total_delta
Ratio metric R = Σnum / Σden, with segment weight w_i = den_i / Σden and rate r_i:
    ΔR = Σ_i [ mix_i + rate_i ]   (exact, symmetric / Shapley-style)
    mix_i  = (w1_i − w0_i) · ((r0_i + r1_i)/2 − (R0 + R1)/2)
    rate_i = (r1_i − r0_i) · (w0_i + w1_i)/2
  A segment present in only one period uses its observed rate for both periods
  (so its whole effect is mix). Subtracting the mean overall rate in mix_i does
  not change the sum (Σ(w1−w0) = 0) but makes per-segment mix effects readable:
  growing a below-average segment shows a negative mix effect.

Examples:
    python3 contribution_analysis.py data.csv --period-col week \
        --base 2026-W46 --compare 2026-W47 --metric revenue
    python3 contribution_analysis.py data.csv --period-col month --base 2026-10 \
        --compare 2026-11 --numerator orders --denominator sessions --dims country,device
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict


def _num(value: str):
    if value is None:
        return None
    v = value.strip().replace("_", "")
    if v == "":
        return None
    try:
        return float(v)
    except ValueError:
        return None


def load_rows(path: str, delimiter: str):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh, delimiter=delimiter)
        if not reader.fieldnames:
            raise SystemExit("error: CSV has no header row")
        return reader.fieldnames, list(reader)


def auto_dims(fieldnames, rows, exclude, max_card):
    dims = []
    for col in fieldnames:
        if col in exclude:
            continue
        values = {r.get(col, "") for r in rows}
        non_blank = [v for v in values if v not in ("", None)]
        if not non_blank:
            continue
        if all(_num(v) is not None for v in non_blank):
            continue  # numeric column → not a dimension
        if len(values) <= max_card:
            dims.append(col)
    return dims


def aggregate(rows, period_col, base, compare, dims, value_cols):
    """Return {dim: {segment: {period: [sums...]}}} plus totals and skipped count."""
    out = {d: defaultdict(lambda: {"base": [0.0] * len(value_cols), "compare": [0.0] * len(value_cols)})
           for d in dims}
    totals = {"base": [0.0] * len(value_cols), "compare": [0.0] * len(value_cols)}
    skipped = 0
    for r in rows:
        p = (r.get(period_col) or "").strip()
        if p == base:
            key = "base"
        elif p == compare:
            key = "compare"
        else:
            continue
        vals = [_num(r.get(c)) for c in value_cols]
        if any(v is None for v in vals):
            skipped += 1
            continue
        for i, v in enumerate(vals):
            totals[key][i] += v
        for d in dims:
            seg = r.get(d)
            seg = "(blank)" if seg in (None, "") else seg
            bucket = out[d][seg][key]
            for i, v in enumerate(vals):
                bucket[i] += v
    return out, totals, skipped


def additive_analysis(agg, totals):
    b, c = totals["base"][0], totals["compare"][0]
    total_delta = c - b
    results = {}
    for dim, segs in agg.items():
        rows = []
        for seg, v in segs.items():
            sb, sc = v["base"][0], v["compare"][0]
            d = sc - sb
            rows.append({
                "dimension": dim, "segment": seg, "base": sb, "compare": sc, "delta": d,
                "pct_change": (d / sb) if sb else None,
                "share_of_delta": (d / total_delta) if total_delta else None,
            })
        rows.sort(key=lambda r: abs(r["delta"]), reverse=True)
        abs_sum = sum(abs(r["delta"]) for r in rows)
        results[dim] = {
            "segments": rows,
            "concentration": (abs(rows[0]["delta"]) / abs_sum) if rows and abs_sum else 0.0,
        }
    summary = {"base": b, "compare": c, "delta": total_delta, "pct_change": (total_delta / b) if b else None}
    return summary, results


def ratio_analysis(agg, totals):
    n0, d0 = totals["base"]
    n1, d1 = totals["compare"]
    if d0 == 0 or d1 == 0:
        raise SystemExit("error: denominator total is zero in one of the periods")
    R0, R1 = n0 / d0, n1 / d1
    Rbar = (R0 + R1) / 2
    results = {}
    for dim, segs in agg.items():
        rows = []
        for seg, v in segs.items():
            sn0, sd0 = v["base"]
            sn1, sd1 = v["compare"]
            w0, w1 = sd0 / d0, sd1 / d1
            r0 = sn0 / sd0 if sd0 else None
            r1 = sn1 / sd1 if sd1 else None
            if r0 is None and r1 is None:
                continue
            r0e = r0 if r0 is not None else r1
            r1e = r1 if r1 is not None else r0
            mix = (w1 - w0) * ((r0e + r1e) / 2 - Rbar)
            rate = (r1e - r0e) * (w0 + w1) / 2
            rows.append({
                "dimension": dim, "segment": seg, "base_rate": r0, "compare_rate": r1,
                "base_weight": w0, "compare_weight": w1,
                "mix_effect": mix, "rate_effect": rate, "total_effect": mix + rate,
            })
        rows.sort(key=lambda r: abs(r["total_effect"]), reverse=True)
        abs_sum = sum(abs(r["total_effect"]) for r in rows)
        results[dim] = {
            "segments": rows,
            "mix_total": sum(r["mix_effect"] for r in rows),
            "rate_total": sum(r["rate_effect"] for r in rows),
            "concentration": (abs(rows[0]["total_effect"]) / abs_sum) if rows and abs_sum else 0.0,
        }
    summary = {"base": R0, "compare": R1, "delta": R1 - R0,
               "pct_change": (R1 - R0) / R0 if R0 else None}
    return summary, results


def _f(x, pct=False, digits=2):
    if x is None:
        return "–"
    if pct:
        return f"{x * 100:+.{digits}f}%" if pct == "signed" else f"{x * 100:.{digits}f}%"
    if abs(x) >= 1000:
        return f"{x:,.0f}"
    return f"{x:.4g}"


def render_markdown(mode, summary, results, top, base, compare, skipped):
    out = []
    if mode == "additive":
        out.append(f"## Contribution analysis: {base} → {compare}\n")
        out.append(f"Total: {_f(summary['base'])} → {_f(summary['compare'])} "
                   f"(Δ {_f(summary['delta'])}, {_f(summary['pct_change'], 'signed')})\n")
    else:
        out.append(f"## Mix / rate decomposition: {base} → {compare}\n")
        out.append(f"Rate: {_f(summary['base'], True, 3)} → {_f(summary['compare'], True, 3)} "
                   f"(Δ {summary['delta'] * 100:+.3f} pp, {_f(summary['pct_change'], 'signed')} relative)\n")
    if skipped:
        out.append(f"_Skipped {skipped} rows with missing/non-numeric values._\n")

    out.append("### Dimensions ranked by concentration\n")
    out.append("Concentration = share of absolute movement explained by the single largest segment "
               "(high → the change is localised in that dimension).\n")
    if mode == "additive":
        out.append("| Dimension | Top segment | Top segment Δ | Concentration |")
        out.append("|---|---|---:|---:|")
    else:
        out.append("| Dimension | Top segment | Top effect (pp) | Mix total (pp) | Rate total (pp) | Concentration |")
        out.append("|---|---|---:|---:|---:|---:|")
    ranked_dims = sorted(results.items(), key=lambda kv: kv[1]["concentration"], reverse=True)
    for dim, res in ranked_dims:
        if not res["segments"]:
            continue
        s = res["segments"][0]
        if mode == "additive":
            out.append(f"| {dim} | {s['segment']} | {_f(s['delta'])} | {_f(res['concentration'], True, 0)} |")
        else:
            out.append(f"| {dim} | {s['segment']} | {s['total_effect'] * 100:+.3f} | "
                       f"{res['mix_total'] * 100:+.3f} | {res['rate_total'] * 100:+.3f} | "
                       f"{_f(res['concentration'], True, 0)} |")
    out.append("")

    for dim, res in ranked_dims:
        out.append(f"### {dim}\n")
        if mode == "additive":
            out.append("| Segment | Base | Compare | Δ | % change | Share of total Δ |")
            out.append("|---|---:|---:|---:|---:|---:|")
            for s in res["segments"][:top]:
                out.append(f"| {s['segment']} | {_f(s['base'])} | {_f(s['compare'])} | {_f(s['delta'])} | "
                           f"{_f(s['pct_change'], 'signed', 1)} | {_f(s['share_of_delta'], True, 1)} |")
        else:
            out.append("| Segment | Base rate | Compare rate | Base weight | Compare weight | "
                       "Mix (pp) | Rate (pp) | Total (pp) |")
            out.append("|---|---:|---:|---:|---:|---:|---:|---:|")
            for s in res["segments"][:top]:
                out.append(f"| {s['segment']} | {_f(s['base_rate'], True, 2)} | {_f(s['compare_rate'], True, 2)} | "
                           f"{_f(s['base_weight'], True, 1)} | {_f(s['compare_weight'], True, 1)} | "
                           f"{s['mix_effect'] * 100:+.3f} | {s['rate_effect'] * 100:+.3f} | "
                           f"{s['total_effect'] * 100:+.3f} |")
        if len(res["segments"]) > top:
            out.append(f"\n_{len(res['segments']) - top} more segments not shown (use --top)._")
        out.append("")
    out.append("> Contribution ≠ causation. Use the top segments to form hypotheses, then verify "
               "(data issues, releases, campaigns, seasonality).")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", help="input CSV file")
    ap.add_argument("--period-col", required=True, help="column identifying the period")
    ap.add_argument("--base", required=True, help="base period value (as written in the CSV)")
    ap.add_argument("--compare", required=True, help="comparison period value")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--metric", help="additive metric column (summed)")
    g.add_argument("--numerator", help="numerator column for a ratio metric (requires --denominator)")
    ap.add_argument("--denominator", help="denominator column for a ratio metric")
    ap.add_argument("--dims", help="comma-separated dimension columns (default: auto-detect categorical columns)")
    ap.add_argument("--max-cardinality", type=int, default=50, help="max distinct values for auto-detected dims")
    ap.add_argument("--top", type=int, default=10, help="segments shown per dimension")
    ap.add_argument("--delimiter", default=",")
    ap.add_argument("--format", choices=["markdown", "json"], default="markdown")
    args = ap.parse_args(argv)

    if args.numerator and not args.denominator:
        ap.error("--numerator requires --denominator")
    fieldnames, rows = load_rows(args.csv, args.delimiter)
    value_cols = [args.metric] if args.metric else [args.numerator, args.denominator]
    for col in [args.period_col, *value_cols]:
        if col not in fieldnames:
            ap.error(f"column '{col}' not found; available: {', '.join(fieldnames)}")

    if args.dims:
        dims = [d.strip() for d in args.dims.split(",") if d.strip()]
        missing = [d for d in dims if d not in fieldnames]
        if missing:
            ap.error(f"dimension(s) not found: {', '.join(missing)}")
    else:
        dims = auto_dims(fieldnames, rows, {args.period_col, *value_cols}, args.max_cardinality)
    if not dims:
        ap.error("no dimension columns found; pass --dims")

    periods = {(r.get(args.period_col) or "").strip() for r in rows}
    for p in (args.base, args.compare):
        if p not in periods:
            ap.error(f"period '{p}' not found in column '{args.period_col}'")

    agg, totals, skipped = aggregate(rows, args.period_col, args.base, args.compare, dims, value_cols)
    if args.metric:
        mode = "additive"
        summary, results = additive_analysis(agg, totals)
    else:
        mode = "ratio"
        summary, results = ratio_analysis(agg, totals)

    if args.format == "json":
        print(json.dumps({"mode": mode, "base": args.base, "compare": args.compare, "summary": summary,
                          "skipped_rows": skipped, "dimensions": results}, indent=2, default=str))
    else:
        print(render_markdown(mode, summary, results, args.top, args.base, args.compare, skipped))
    return 0


if __name__ == "__main__":
    sys.exit(main())
