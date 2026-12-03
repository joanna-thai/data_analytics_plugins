#!/usr/bin/env python3
"""Profile a tabular data file and print a markdown EDA report.

Supported: CSV, TSV, TXT (delimited), JSONL/NDJSON (stdlib); Parquet and Excel
(requires pandas + pyarrow/openpyxl, or duckdb for Parquet).

Report: row/column counts, per-column inferred type, null %, distinct count,
min/max/mean/percentiles, top values, candidate keys, date ranges and
suspicious-column flags (constant, high-null, mixed types, possible PII).

Usage:
    python3 profile_data.py data.csv
    python3 profile_data.py data.parquet --sample 200000 --out report.md
    python3 profile_data.py book.xlsx --sheet Sales --top 5
    python3 profile_data.py data.csv --format json
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import re
import sys
from collections import Counter
from datetime import date, datetime
from pathlib import Path

# Only empty strings are missing by default: "NA" is often a real value (North America,
# Namibia, "not applicable" as a category). Opt in with --null-tokens "NA,N/A,null".
NULL_TOKENS = {""}
# Text that *might* mean missing; reported as a flag for a human to decide, never auto-nulled.
NULL_LIKE_TOKENS = {"na", "n/a", "null", "none", "nan", "nil", "-", "#n/a", "missing", "unknown", "?"}
PII_NAME_RE = re.compile(
    r"(e[-_]?mail|phone|mobile|ssn|social_sec|passport|national_id|tax_id|nin\b|"
    r"first_?name|last_?name|full_?name|surname|address|street|postcode|zip(_?code)?|"
    r"birth|dob|ip_?addr|iban|card_?num|credit_?card|account_?num|license|medical|mrn|patient)",
    re.I,
)
EMAIL_RE = re.compile(r"^[\w.+-]+@[\w-]+\.[\w.-]+$")
PHONE_RE = re.compile(r"^\+?[\d\s().-]{8,}$")
CARD_RE = re.compile(r"^\d{4}[ -]?\d{4}[ -]?\d{4}[ -]?\d{1,7}$")
DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%Y%m%d")
DATETIME_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M",
                    "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%d %H:%M:%S.%f")


# --------------------------------------------------------------------------- loading
def load(path: Path, sheet: str | None, sample: int | None, delimiter: str | None, seed: int):
    """Return (columns, rows_as_list_of_lists, total_row_count, engine)."""
    suffix = path.suffix.lower()
    if suffix in (".csv", ".tsv", ".txt"):
        return _load_delimited(path, sample, delimiter, seed)
    if suffix in (".jsonl", ".ndjson"):
        return _load_jsonl(path, sample, seed)
    if suffix in (".parquet", ".pq"):
        return _load_parquet(path, sample, seed)
    if suffix in (".xlsx", ".xlsm", ".xls"):
        return _load_excel(path, sheet, sample, seed)
    raise SystemExit(f"error: unsupported file type '{suffix}'")


def _reservoir(iterable, k: int | None, seed: int):
    """Reservoir sample; returns (sample, total_seen)."""
    rng = random.Random(seed)
    out, n = [], 0
    for item in iterable:
        n += 1
        if k is None or len(out) < k:
            out.append(item)
        else:
            j = rng.randrange(n)
            if j < k:
                out[j] = item
    return out, n


def _load_delimited(path: Path, sample, delimiter, seed):
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as fh:
        head = fh.read(64_000)
        fh.seek(0)
        if delimiter is None:
            if path.suffix.lower() == ".tsv":
                delimiter = "\t"
            else:
                try:
                    delimiter = csv.Sniffer().sniff(head, delimiters=",;\t|").delimiter
                except csv.Error:
                    delimiter = ","
        reader = csv.reader(fh, delimiter=delimiter)
        try:
            columns = next(reader)
        except StopIteration:
            return [], [], 0, "csv"
        rows, total = _reservoir(reader, sample, seed)
    width = len(columns)
    rows = [(r + [""] * width)[:width] for r in rows]
    return _dedupe_names(columns), rows, total, "stdlib-csv"


def _load_jsonl(path: Path, sample, seed):
    def gen():
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    try:
                        obj = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(obj, dict):
                        yield obj
    objs, total = _reservoir(gen(), sample, seed)
    columns: list[str] = []
    seen = set()
    for o in objs:
        for k in o:
            if k not in seen:
                seen.add(k)
                columns.append(k)
    rows = [[_jsonish(o.get(c)) for c in columns] for o in objs]
    return columns, rows, total, "stdlib-json"


def _jsonish(v):
    if isinstance(v, (dict, list)):
        return json.dumps(v, sort_keys=True)
    return v


def _frame_to_rows(df):
    columns = [str(c) for c in df.columns]
    rows = []
    for rec in df.itertuples(index=False, name=None):
        rows.append([None if _is_nan(v) else v for v in rec])
    return _dedupe_names(columns), rows


def _is_nan(v):
    try:
        return v is None or (isinstance(v, float) and math.isnan(v)) or (str(v) in ("NaT", "<NA>"))
    except Exception:  # noqa: BLE001
        return False


def _load_parquet(path: Path, sample, seed):
    try:
        import duckdb  # type: ignore
        con = duckdb.connect()
        total = con.execute("SELECT COUNT(*) FROM read_parquet(?)", [str(path)]).fetchone()[0]
        q = "SELECT * FROM read_parquet(?)"
        if sample and total > sample:
            q += f" USING SAMPLE reservoir({int(sample)} ROWS) REPEATABLE ({int(seed)})"
        cur = con.execute(q, [str(path)])
        columns = [d[0] for d in cur.description]
        rows = [list(r) for r in cur.fetchall()]
        return _dedupe_names(columns), rows, total, "duckdb"
    except ImportError:
        pass
    try:
        import pandas as pd  # type: ignore
    except ImportError:
        raise SystemExit("error: Parquet needs duckdb or pandas+pyarrow: pip install duckdb  (or pandas pyarrow)")
    df = pd.read_parquet(path)
    total = len(df)
    if sample and total > sample:
        df = df.sample(n=sample, random_state=seed)
    cols, rows = _frame_to_rows(df)
    return cols, rows, total, "pandas"


def _load_excel(path: Path, sheet, sample, seed):
    try:
        import pandas as pd  # type: ignore
    except ImportError:
        raise SystemExit("error: Excel needs pandas + openpyxl: pip install pandas openpyxl")
    xls = pd.ExcelFile(path)
    sheet_name = sheet if sheet is not None else xls.sheet_names[0]
    if sheet is None and len(xls.sheet_names) > 1:
        print(f"note: profiling first sheet '{sheet_name}' of {xls.sheet_names}; use --sheet",
              file=sys.stderr)
    df = pd.read_excel(xls, sheet_name=sheet_name, keep_default_na=False, na_values=[""])
    total = len(df)
    if sample and total > sample:
        df = df.sample(n=sample, random_state=seed)
    cols, rows = _frame_to_rows(df)
    return cols, rows, total, f"pandas (sheet: {sheet_name})"


def _dedupe_names(cols):
    seen: Counter = Counter()
    out = []
    for c in cols:
        c = str(c).strip() or "unnamed"
        seen[c] += 1
        out.append(c if seen[c] == 1 else f"{c}.{seen[c] - 1}")
    return out


# --------------------------------------------------------------------------- typing
def coerce(v):
    """Return (kind, value). kind in null,bool,int,float,date,datetime,str."""
    if v is None:
        return "null", None
    if isinstance(v, bool):
        return "bool", v
    if isinstance(v, int):
        return "int", v
    if isinstance(v, float):
        return ("null", None) if math.isnan(v) else ("float", v)
    if isinstance(v, datetime):
        return "datetime", v
    if isinstance(v, date):
        return "date", v
    if hasattr(v, "to_pydatetime"):  # pandas Timestamp
        return "datetime", v.to_pydatetime()
    if not isinstance(v, str):
        try:
            f = float(v)  # numpy / Decimal
            return ("int", int(f)) if f.is_integer() and "int" in type(v).__name__.lower() else ("float", f)
        except (TypeError, ValueError):
            return "str", str(v)
    s = v.strip()
    if s.lower() in NULL_TOKENS:
        return "null", None
    if s.lower() in ("true", "false"):
        return "bool", s.lower() == "true"
    if re.fullmatch(r"[+-]?\d+", s) and not (len(s) > 1 and s[0] == "0"):  # keep zero-padded IDs as str
        try:
            return "int", int(s)
        except ValueError:
            pass
    if re.fullmatch(r"0\d+", s):  # zero-padded codes (zip, account) stay text
        return "str", s
    if re.fullmatch(r"[+-]?(\d+\.\d*|\.\d+|\d+)([eE][+-]?\d+)?", s):
        try:
            return "float", float(s)
        except ValueError:
            pass
    if 6 <= len(s) <= 32 and s[0].isdigit():
        for fmt in DATE_FORMATS:
            try:
                return "date", datetime.strptime(s, fmt).date()
            except ValueError:
                pass
        s2 = s.replace("Z", "")
        s2 = re.sub(r"[+-]\d{2}:?\d{2}$", "", s2)
        for fmt in DATETIME_FORMATS:
            try:
                return "datetime", datetime.strptime(s2, fmt)
            except ValueError:
                pass
    return "str", s


def percentile(sorted_vals, q):
    if not sorted_vals:
        return None
    k = (len(sorted_vals) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    if lo == hi:
        return sorted_vals[int(k)]
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


# --------------------------------------------------------------------------- profiling
def profile_column(name, values, top_n):
    n = len(values)
    kinds: Counter = Counter()
    typed = []
    raw_non_null = []
    for v in values:
        k, val = coerce(v)
        kinds[k] += 1
        if k != "null":
            typed.append((k, val))
            raw_non_null.append(val if not isinstance(val, str) else val)
    non_null = n - kinds["null"]
    kinds_nn = {k: c for k, c in kinds.items() if k != "null"}
    if not kinds_nn:
        dtype = "empty"
    elif set(kinds_nn) <= {"int"}:
        dtype = "integer"
    elif set(kinds_nn) <= {"int", "float"}:
        dtype = "float"
    elif set(kinds_nn) <= {"date"}:
        dtype = "date"
    elif set(kinds_nn) <= {"date", "datetime"}:
        dtype = "datetime"
    elif set(kinds_nn) <= {"bool"}:
        dtype = "boolean"
    else:
        dominant = max(kinds_nn, key=kinds_nn.get)
        dtype = "string" if dominant == "str" and kinds_nn[dominant] / non_null >= 0.95 else "mixed"

    hashable = [repr(v) if isinstance(v, (list, dict)) else v for _, v in typed]
    counter = Counter(hashable)
    distinct = len(counter)
    col = {
        "name": name,
        "type": dtype,
        "type_counts": dict(kinds_nn),
        "n": n,
        "nulls": kinds["null"],
        "null_pct": round(100.0 * kinds["null"] / n, 2) if n else 0.0,
        "distinct": distinct,
        "unique": distinct == non_null and non_null == n and n > 0,
        "top": [(str(v), c) for v, c in counter.most_common(top_n)],
        "flags": [],
    }

    if dtype in ("integer", "float"):
        nums = sorted(float(v) for _, v in typed)
        mean = sum(nums) / len(nums)
        var = sum((x - mean) ** 2 for x in nums) / (len(nums) - 1) if len(nums) > 1 else 0.0
        q1, q3 = percentile(nums, 0.25), percentile(nums, 0.75)
        iqr = q3 - q1
        lo_f, hi_f = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        col.update({
            "min": nums[0], "p01": percentile(nums, 0.01), "p25": q1, "p50": percentile(nums, 0.5),
            "p75": q3, "p99": percentile(nums, 0.99), "max": nums[-1], "mean": mean,
            "std": math.sqrt(var),
            "n_negative": sum(1 for x in nums if x < 0), "n_zero": sum(1 for x in nums if x == 0),
            "n_outliers_iqr": sum(1 for x in nums if x < lo_f or x > hi_f) if iqr > 0 else 0,
        })
        if col["p50"] and abs(mean - col["p50"]) > 0.5 * abs(col["p50"]) and col["std"] > 0:
            col["flags"].append("skewed (mean far from median)")
        sentinels = {-1.0, 9999.0, 99999.0, 999999.0, -999.0}
        hits = [s for s in sentinels if counter.get(int(s)) or counter.get(s)]
        if hits:
            col["flags"].append(f"possible sentinel values {sorted(hits)}")
    elif dtype in ("date", "datetime"):
        vals = sorted(v for _, v in typed)
        col.update({"min": vals[0], "max": vals[-1]})
        if dtype == "date" or all(isinstance(v, date) for v in vals):
            years = {getattr(v, "year", None) for v in vals}
            if any(y and (y < 1900 or y > 2100) for y in years):
                col["flags"].append("dates outside 1900–2100 (sentinels?)")
    elif dtype in ("string", "mixed"):
        strs = [str(v) for _, v in typed]
        lens = sorted(len(s) for s in strs)
        col.update({"min_len": lens[0], "max_len": lens[-1], "p50_len": percentile(lens, 0.5)})
        norm = Counter(s.strip().lower() for s in strs)
        if len(norm) < distinct:
            col["flags"].append(f"case/whitespace variants ({distinct - len(norm)} collapsible values)")
        raw_strs = [v for v in values[:5000] if isinstance(v, str) and v.strip()]
        if any(v != v.strip() for v in raw_strs):
            col["flags"].append("leading/trailing whitespace")

    # generic flags
    if n and distinct == 1 and non_null == n:
        col["flags"].append("constant")
    if col["null_pct"] >= 50:
        col["flags"].append(f"high null rate ({col['null_pct']}%)")
    null_like = Counter(v.strip() for v in values if isinstance(v, str) and v.strip().lower() in NULL_LIKE_TOKENS)
    if null_like:
        tok, cnt = null_like.most_common(1)[0]
        col["flags"].append(f"null-like text '{tok}' in {sum(null_like.values()):,} rows — a real value "
                            f"(e.g. NA = North America) or missing? If missing, re-run with --null-tokens")
    if dtype == "mixed":
        col["flags"].append(f"mixed types {dict(kinds_nn)}")
    if dtype == "string" and non_null:
        sample_vals = [str(v) for _, v in typed[:2000]]
        num_like = sum(1 for s in sample_vals if re.fullmatch(r"[+-]?[\d,]+(\.\d+)?%?", s))
        if num_like / len(sample_vals) > 0.9:
            col["flags"].append("numeric values stored as text (commas/%/leading zeros?)")
    pii = pii_reason(name, [str(v) for _, v in typed[:2000]])
    if pii:
        col["flags"].append(f"possible PII: {pii}")
        col["pii"] = True
        col["top"] = [("<redacted>", c) for _, c in col["top"]]
    return col


def pii_reason(name, sample_strs):
    if PII_NAME_RE.search(name):
        return "column name"
    if not sample_strs:
        return ""
    total = len(sample_strs)
    for label, rx in (("email pattern", EMAIL_RE), ("card-number pattern", CARD_RE)):
        if sum(1 for s in sample_strs if rx.match(s)) / total > 0.5:
            return label
    if sum(1 for s in sample_strs if PHONE_RE.match(s) and sum(ch.isdigit() for ch in s) >= 9) / total > 0.8 \
            and not all(re.fullmatch(r"\d+", s) for s in sample_strs[:50]):
        return "phone pattern"
    return ""


def candidate_keys(columns, rows, profiles, max_combo_cols=12):
    n = len(rows)
    singles = [p["name"] for p in profiles if p["unique"] and p["type"] not in ("float", "boolean")]
    if singles or n == 0:
        return singles, []
    # try pairs among low-null, reasonably distinct columns
    cand_idx = [i for i, p in enumerate(profiles) if p["nulls"] == 0 and p["distinct"] > 1][:max_combo_cols]
    pairs = []
    for a in range(len(cand_idx)):
        for b in range(a + 1, len(cand_idx)):
            i, j = cand_idx[a], cand_idx[b]
            if len({(r[i], r[j]) for r in rows}) == n:
                pairs.append(f"({columns[i]}, {columns[j]})")
                if len(pairs) >= 5:
                    return singles, pairs
    return singles, pairs


def profile(columns, rows, top_n):
    cols_values = list(zip(*rows)) if rows else [[] for _ in columns]
    profiles = [profile_column(c, list(vals), top_n) for c, vals in zip(columns, cols_values)]
    keys, pairs = candidate_keys(columns, rows, profiles)
    exact_dupes = len(rows) - len({tuple(map(str, r)) for r in rows})
    return profiles, keys, pairs, exact_dupes


# --------------------------------------------------------------------------- output
def fmt(v):
    if v is None:
        return ""
    if isinstance(v, float):
        if v == 0 or (1e-3 <= abs(v) < 1e9):
            return f"{v:,.4g}" if abs(v) < 1000 else f"{v:,.2f}"
        return f"{v:.3e}"
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return str(v)


def to_markdown(path, engine, total, sampled, columns, profiles, keys, pairs, dupes):
    out = [f"# Data profile: `{path.name}`", ""]
    out.append(f"- **Rows:** {total:,}" + (f" (profiled a random sample of {sampled:,})" if sampled < total else ""))
    out.append(f"- **Columns:** {len(columns)}")
    out.append(f"- **Engine:** {engine}")
    out.append(f"- **Exact duplicate rows:** {dupes:,}" + (" ⚠️" if dupes else ""))
    if keys:
        out.append(f"- **Candidate keys (unique, non-null):** {', '.join(f'`{k}`' for k in keys)}")
    elif pairs:
        out.append(f"- **No single-column key; unique pairs:** {', '.join(pairs)}")
    else:
        out.append("- **Candidate keys:** none found — check grain / duplicates")
    dates = [p for p in profiles if p["type"] in ("date", "datetime")]
    for p in dates:
        out.append(f"- **Date range `{p['name']}`:** {fmt(p['min'])} → {fmt(p['max'])}")
    out += ["", "## Columns", "",
            "| column | type | null % | distinct | min | p50 | max | mean | flags |",
            "|---|---|---:|---:|---|---|---|---|---|"]
    for p in profiles:
        if p["type"] in ("integer", "float"):
            mn, med, mx, mean = p["min"], p["p50"], p["max"], p["mean"]
        elif p["type"] in ("date", "datetime"):
            mn, med, mx, mean = p["min"], None, p["max"], None
        elif "min_len" in p:
            mn, med, mx, mean = f"len {p['min_len']}", None, f"len {p['max_len']}", None
        else:
            mn = med = mx = mean = None
        flags = "; ".join(p["flags"])
        out.append(f"| `{p['name']}` | {p['type']} | {p['null_pct']} | {p['distinct']:,} | "
                   f"{fmt(mn)} | {fmt(med)} | {fmt(mx)} | {fmt(mean)} | {flags} |")

    numeric = [p for p in profiles if p["type"] in ("integer", "float")]
    if numeric:
        out += ["", "## Numeric distributions", "",
                "| column | p01 | p25 | p50 | p75 | p99 | std | negatives | zeros | IQR outliers |",
                "|---|---|---|---|---|---|---|---:|---:|---:|"]
        for p in numeric:
            out.append(f"| `{p['name']}` | {fmt(p['p01'])} | {fmt(p['p25'])} | {fmt(p['p50'])} | "
                       f"{fmt(p['p75'])} | {fmt(p['p99'])} | {fmt(p['std'])} | {p['n_negative']:,} | "
                       f"{p['n_zero']:,} | {p['n_outliers_iqr']:,} |")

    cats = [p for p in profiles if p["type"] in ("string", "boolean", "mixed") and not p["unique"]]
    if cats:
        out += ["", "## Top values", ""]
        for p in cats:
            n_nn = p["n"] - p["nulls"]
            tops = ", ".join(f"`{v[:40]}` ({c:,}, {100 * c / n_nn:.1f}%)" for v, c in p["top"]) if n_nn else "—"
            out.append(f"- **{p['name']}** ({p['distinct']:,} distinct): {tops}")

    flagged = [p for p in profiles if p["flags"]]
    out += ["", "## Suspicious columns", ""]
    if flagged:
        for p in flagged:
            out.append(f"- `{p['name']}`: " + "; ".join(p["flags"]))
    else:
        out.append("- none flagged")
    out += ["", "_Next: confirm grain, decide handling for each flagged column, then segment cuts "
            "(see exploratory-data-analysis skill)._"]
    return "\n".join(out) + "\n"


def to_json(path, engine, total, sampled, columns, profiles, keys, pairs, dupes):
    def clean(o):
        if isinstance(o, (date, datetime)):
            return o.isoformat()
        if isinstance(o, dict):
            return {k: clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        return o
    return json.dumps(clean({
        "file": str(path), "engine": engine, "rows": total, "rows_profiled": sampled,
        "columns": profiles, "candidate_keys": keys, "candidate_key_pairs": pairs,
        "exact_duplicate_rows": dupes,
    }), indent=2, default=str)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", help="data file (csv, tsv, txt, jsonl, parquet, xlsx)")
    ap.add_argument("--sheet", help="Excel sheet name (default: first sheet)")
    ap.add_argument("--sample", type=int, default=200_000,
                    help="max rows to profile via reservoir sampling (default 200000; 0 = all)")
    ap.add_argument("--delimiter", help="force a delimiter for text files")
    ap.add_argument("--top", type=int, default=5, help="top values per categorical column")
    ap.add_argument("--format", choices=["markdown", "json"], default="markdown")
    ap.add_argument("--out", help="write the report to this file instead of stdout")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--null-tokens", default="",
                    help='extra text values to treat as missing, comma-separated (e.g. "NA,N/A,null"); '
                         "by default only empty strings are missing")
    args = ap.parse_args(argv)

    path = Path(args.path)
    if not path.is_file():
        print(f"error: file not found: {path}", file=sys.stderr)
        return 2
    NULL_TOKENS.clear()
    NULL_TOKENS.update({""} | {t.strip().lower() for t in args.null_tokens.split(",") if t.strip()})
    sample = args.sample or None
    columns, rows, total, engine = load(path, args.sheet, sample, args.delimiter, args.seed)
    profiles, keys, pairs, dupes = profile(columns, rows, args.top)
    render = to_json if args.format == "json" else to_markdown
    report = render(path, engine, total, len(rows), columns, profiles, keys, pairs, dupes)
    if args.out:
        Path(args.out).write_text(report, encoding="utf-8")
        print(f"wrote {args.out}", file=sys.stderr)
    else:
        sys.stdout.write(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
