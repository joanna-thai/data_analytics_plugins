#!/usr/bin/env python3
"""Scan CSV / text files for likely personal or sensitive data (PII/PHI/PCI).

Reports, per file, which columns (CSV/TSV) or patterns (other text files) look
sensitive — based on value patterns *and* column names — with counts and
**masked** samples only. Raw values are never printed.

Detectors (values): email, phone, credit card (Luhn-validated), IBAN (mod-97
validated), US SSN, UK National Insurance number, IPv4, IPv6.
Detectors (column names): names, addresses/postcodes, dates of birth,
government IDs, financial accounts, health (PHI), special-category attributes,
precise location, device/online identifiers, credentials.

Heuristic only: false positives and negatives happen. Use it to decide what to
mask, aggregate or exclude — not as a compliance certification.

Examples:
    python3 pii_scan.py customers.csv
    python3 pii_scan.py data/ --max-rows 50000 --format json
    python3 pii_scan.py export.csv --fail-on-find      # exit 1 if anything found (CI / hooks)
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from collections import defaultdict

TEXT_EXT = {".txt", ".log", ".json", ".jsonl", ".ndjson", ".md", ".sql", ".yml", ".yaml", ".xml", ".html"}
TABULAR_EXT = {".csv": ",", ".tsv": "\t", ".psv": "|"}

# ---------------------------------------------------------------- validators

def luhn_ok(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        alt = not alt
    return total % 10 == 0


def iban_ok(raw: str) -> bool:
    s = raw.replace(" ", "").upper()
    if not 15 <= len(s) <= 34:
        return False
    rearranged = s[4:] + s[:4]
    try:
        num = "".join(str(int(c, 36)) for c in rearranged)
    except ValueError:
        return False
    return int(num) % 97 == 1


def card_ok(raw: str) -> bool:
    digits = re.sub(r"\D", "", raw)
    return 13 <= len(digits) <= 19 and len(set(digits)) > 1 and luhn_ok(digits)


DATE_LIKE = re.compile(r"\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}")


def phone_ok(raw: str) -> bool:
    s = raw.strip()
    digits = re.sub(r"\D", "", s)
    if not 9 <= len(digits) <= 15 or DATE_LIKE.search(s):
        return False
    # require phone-like formatting — bare digit runs and decimals are usually IDs/amounts
    seps = re.findall(r"[\s.\-]+", s)
    return (s.startswith("+") or "(" in s or len(seps) >= 2
            or (len(seps) == 1 and s.startswith("0") and " " in s))


VALUE_DETECTORS = [
    ("email", re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"), None),
    ("credit_card", re.compile(r"(?<![\d+-])(?:\d[ -]?){12,18}\d(?![\d-])"), card_ok),
    ("iban", re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]){11,30}\b"), iban_ok),
    ("us_ssn", re.compile(r"\b(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b"), None),
    ("uk_nino", re.compile(r"\b(?!BG|GB|NK|KN|TN|NT|ZZ)[A-CEGHJ-PR-TW-Z][A-CEGHJ-NPR-TW-Z] ?\d{2} ?\d{2} ?\d{2} ?[A-D]\b"), None),
    ("ipv4", re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\b"), None),
    ("ipv6", re.compile(r"\b(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}\b|\b(?:[0-9a-fA-F]{1,4}:){1,6}:[0-9a-fA-F]{1,4}\b"), None),
    ("phone", re.compile(r"(?<![\w+])\+?\d[\d\s.\-()]{7,18}\d(?!\w)"), phone_ok),
]

NAME_HINTS = [
    ("credentials", r"password|passwd|pwd|secret|api_?key|token|private_?key"),
    ("government_id", r"ssn|social_?sec|national_?id|passport|driv(er|ing)_?licen|tax_?id|\btin\b|nino|aadhaar|\bsin\b|\bnric\b"),
    ("financial_account", r"card_?(num|no)|cc_?num|\bpan\b|iban|account_?(num|no)|acct_?(num|no)|routing|\bcvv|\bcvc|sort_?code|\bbic\b|swift"),
    ("health_phi", r"diagnos|\bicd|\bmrn\b|medical|patient|prescri|medication|condition|\blab_|allerg|disab"),
    ("special_category", r"ethnic|\brace\b|religio|sexual|orientation|political|trade_?union|biometric|genetic"),
    ("date_of_birth", r"\bdob\b|birth|_dob$|^dob_"),
    ("email", r"e_?mail"),
    ("phone", r"phone|mobile|\btel\b|msisdn|cell"),
    ("person_name", r"first_?name|last_?name|full_?name|surname|given_?name|middle_?name|^name$|customer_?name|patient_?name|contact_?name"),
    ("address", r"address|street|addr\b|addr_|postcode|postal|zip|city_?line"),
    ("precise_location", r"latitude|longitude|^lat$|^lon$|^lng$|geo_?point|gps"),
    ("online_identifier", r"ip_?addr|^ip$|device_?id|\bidfa|\bgaid|advertising_?id|cookie|user_?agent|mac_?addr"),
    ("gender", r"gender|\bsex\b"),
]
NAME_HINTS = [(cat, re.compile(rx, re.I)) for cat, rx in NAME_HINTS]


def name_hint(column: str):
    norm = re.sub(r"[^a-z0-9]+", "_", column.strip().lower())
    for cat, rx in NAME_HINTS:
        if rx.search(norm):
            return cat
    return None

# ---------------------------------------------------------------- masking

def mask(kind: str, value: str) -> str:
    v = value.strip()
    if kind == "email" and "@" in v:
        local, _, domain = v.partition("@")
        parts = domain.split(".")
        return f"{local[:1]}***@{parts[0][:1]}***.{parts[-1]}"
    if kind in ("credit_card", "iban", "us_ssn", "uk_nino", "phone"):
        alnum = re.sub(r"[^A-Za-z0-9]", "", v)
        return "*" * max(len(alnum) - 4, 0) + alnum[-4:] if len(alnum) > 4 else "****"
    if kind in ("ipv4",):
        parts = v.split(".")
        return ".".join(parts[:1] + ["***"] * (len(parts) - 1))
    if kind == "ipv6":
        return v.split(":")[0] + ":****"
    if len(v) <= 2:
        return "*" * len(v)
    return v[0] + "*" * min(len(v) - 2, 8) + v[-1]


def detect_values(text: str):
    """Yield (kind, matched_string) for each validated hit, avoiding overlaps between detectors."""
    taken = []
    for kind, rx, validator in VALUE_DETECTORS:
        for m in rx.finditer(text):
            s, e = m.span()
            if any(s < te and e > ts for ts, te in taken):
                continue
            if validator and not validator(m.group(0)):
                continue
            taken.append((s, e))
            yield kind, m.group(0)

# ---------------------------------------------------------------- scanners

def scan_tabular(path: str, delimiter: str, max_rows: int, n_samples: int):
    csv.field_size_limit(min(sys.maxsize, 2**31 - 1))
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as fh:
        sample = fh.read(65536)
        fh.seek(0)
        try:
            delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
        except csv.Error:
            pass
        reader = csv.reader(fh, delimiter=delimiter)
        header = next(reader, None)
        if not header:
            return {"type": "tabular", "rows_scanned": 0, "columns": []}
        counts = [defaultdict(int) for _ in header]
        samples = [defaultdict(list) for _ in header]
        non_empty = [0] * len(header)
        rows = 0
        for row in reader:
            if rows >= max_rows:
                break
            rows += 1
            for i, cell in enumerate(row[: len(header)]):
                if not cell:
                    continue
                non_empty[i] += 1
                seen = set()
                for kind, hit in detect_values(cell):
                    if kind in seen:
                        continue
                    seen.add(kind)
                    counts[i][kind] += 1
                    if len(samples[i][kind]) < n_samples:
                        samples[i][kind].append(mask(kind, hit))
    columns = []
    for i, col in enumerate(header):
        hint = name_hint(col)
        detected = {k: {"count": c, "share_of_non_empty": round(c / non_empty[i], 4) if non_empty[i] else 0.0,
                        "masked_samples": samples[i][k]} for k, c in sorted(counts[i].items(), key=lambda kv: -kv[1])}
        if hint or detected:
            columns.append({"column": col, "name_hint": hint, "non_empty": non_empty[i], "detected": detected})
    return {"type": "tabular", "rows_scanned": rows, "columns": columns}


def scan_text(path: str, max_rows: int, n_samples: int):
    counts = defaultdict(int)
    samples = defaultdict(list)
    lines = 0
    with open(path, encoding="utf-8", errors="replace") as fh:
        for lineno, line in enumerate(fh, 1):
            if lines >= max_rows:
                break
            lines += 1
            for kind, hit in detect_values(line):
                counts[kind] += 1
                if len(samples[kind]) < n_samples:
                    samples[kind].append(f"line {lineno}: {mask(kind, hit)}")
    patterns = {k: {"count": c, "masked_samples": samples[k]} for k, c in sorted(counts.items(), key=lambda kv: -kv[1])}
    return {"type": "text", "lines_scanned": lines, "patterns": patterns}


def iter_paths(paths):
    for p in paths:
        if os.path.isdir(p):
            for dirpath, dirnames, filenames in os.walk(p):
                dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in ("node_modules", "__pycache__")]
                for f in sorted(filenames):
                    ext = os.path.splitext(f)[1].lower()
                    if ext in TABULAR_EXT or ext in TEXT_EXT:
                        yield os.path.join(dirpath, f)
        else:
            yield p


def scan(paths, max_rows=10000, n_samples=3):
    results = {}
    for path in iter_paths(paths):
        if not os.path.isfile(path):
            results[path] = {"error": "not found"}
            continue
        ext = os.path.splitext(path)[1].lower()
        try:
            if ext in TABULAR_EXT:
                results[path] = scan_tabular(path, TABULAR_EXT[ext], max_rows, n_samples)
            else:
                results[path] = scan_text(path, max_rows, n_samples)
        except OSError as exc:
            results[path] = {"error": str(exc)}
    return results


def has_findings(results) -> bool:
    for r in results.values():
        if r.get("columns") or r.get("patterns"):
            return True
    return False


def render_markdown(results) -> str:
    out = ["# PII scan (heuristic — masked samples only)\n"]
    for path, r in results.items():
        out.append(f"## {path}\n")
        if "error" in r:
            out.append(f"Error: {r['error']}\n")
            continue
        if r["type"] == "tabular":
            out.append(f"Rows scanned: {r['rows_scanned']}\n")
            if not r["columns"]:
                out.append("No likely PII detected.\n")
                continue
            out.append("| Column | Name suggests | Values detected (count, % of non-empty) | Masked samples |")
            out.append("|---|---|---|---|")
            for c in r["columns"]:
                det = "; ".join(f"{k} ({v['count']}, {v['share_of_non_empty']:.0%})" for k, v in c["detected"].items()) or "–"
                smp = "; ".join(s for v in c["detected"].values() for s in v["masked_samples"]) or "–"
                out.append(f"| {c['column']} | {c['name_hint'] or '–'} | {det} | {smp} |")
            out.append("")
        else:
            out.append(f"Lines scanned: {r['lines_scanned']}\n")
            if not r["patterns"]:
                out.append("No likely PII detected.\n")
                continue
            out.append("| Pattern | Count | Masked samples |")
            out.append("|---|---:|---|")
            for k, v in r["patterns"].items():
                out.append(f"| {k} | {v['count']} | {'; '.join(v['masked_samples'])} |")
            out.append("")
    out.append("> Next steps: drop columns you don't need, aggregate or pseudonymise identifiers, "
               "and never paste raw rows of flagged columns into prompts or reports.")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="files or directories (.csv/.tsv/.psv scanned per column; text files per line)")
    ap.add_argument("--max-rows", type=int, default=10000, help="rows/lines scanned per file (default 10000)")
    ap.add_argument("--samples", type=int, default=3, help="masked samples per finding (default 3, 0 to hide)")
    ap.add_argument("--format", choices=["markdown", "json"], default="markdown")
    ap.add_argument("--fail-on-find", action="store_true", help="exit with status 1 if anything is detected")
    args = ap.parse_args(argv)

    results = scan(args.paths, args.max_rows, args.samples)
    print(json.dumps(results, indent=2) if args.format == "json" else render_markdown(results))
    return 1 if args.fail_on_find and has_findings(results) else 0


if __name__ == "__main__":
    sys.exit(main())
