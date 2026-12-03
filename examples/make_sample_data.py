#!/usr/bin/env python3
"""Generate the small synthetic e-commerce dataset used in examples/README.md.

Deterministic (seeded). Includes deliberate quirks so the skills have something to find:
  * a conversion drop for paid channels (paid_search, paid_social) in EMEA during the last 7 days (W8)
  * ~0.5% duplicated order rows, some NULL channels, one negative revenue (refund)
  * a fake email column so the PII scanner has a target (example.com addresses only)

Usage: python3 examples/make_sample_data.py [--out examples/data]
"""
from __future__ import annotations

import argparse
import csv
import random
from datetime import date, timedelta
from pathlib import Path

REGIONS = {"NA": 1.0, "EMEA": 0.8, "APAC": 0.6}
CHANNELS = {"organic": 0.45, "paid_search": 0.25, "paid_social": 0.2, "email": 0.1}
DEVICES = ["mobile", "desktop", "tablet"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(Path(__file__).parent / "data"))
    ap.add_argument("--days", type=int, default=56)
    args = ap.parse_args(argv)
    rng = random.Random(42)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    start = date(2026, 9, 1)
    end = start + timedelta(days=args.days)
    sessions_rows, order_rows = [], []
    order_id = 100000
    for d in range(args.days):
        day = start + timedelta(days=d)
        weekday_factor = 1.15 if day.weekday() >= 5 else 1.0
        for region, rw in REGIONS.items():
            for channel, cw in CHANNELS.items():
                sessions = int(rng.gauss(400 * rw * cw * 4 * weekday_factor, 15))
                cvr = {"organic": 0.032, "paid_search": 0.041, "paid_social": 0.022, "email": 0.055}[channel]
                if region == "EMEA" and channel in ("paid_social", "paid_search") and day >= end - timedelta(days=7):
                    cvr *= 0.4  # injected incident: broken checkout link on EMEA paid-ad landing pages
                orders = sum(1 for _ in range(sessions) if rng.random() < cvr)
                sessions_rows.append([day.isoformat(), f"W{d // 7 + 1}", region, channel, sessions, orders])
                for _ in range(orders):
                    order_id += 1
                    cust = rng.randint(1, 4000)
                    revenue = round(max(5.0, rng.lognormvariate(3.9, 0.55)), 2)
                    row = [order_id, f"{day.isoformat()}T{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:00Z",
                           f"C{cust:05d}", f"customer{cust}@example.com", region,
                           channel if rng.random() > 0.01 else "", rng.choice(DEVICES), revenue]
                    order_rows.append(row)
                    if rng.random() < 0.005:
                        order_rows.append(list(row))  # duplicate load
    order_rows.append([order_id + 1, f"{(end - timedelta(days=1)).isoformat()}T10:00:00Z", "C00001",
                       "customer1@example.com", "NA", "organic", "desktop", -42.50])
    with open(out / "orders.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["order_id", "ordered_at", "customer_id", "email", "region", "channel", "device", "revenue_usd"])
        w.writerows(order_rows)
    with open(out / "daily_sessions.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "week", "region", "channel", "sessions", "orders"])
        w.writerows(sessions_rows)
    print(f"wrote {len(order_rows)} orders and {len(sessions_rows)} session rows to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
