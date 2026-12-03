#!/usr/bin/env python3
"""A/B test calculator — standard library only (exact t and chi-square via
incomplete beta/gamma functions; no scipy needed).

Subcommands
  sample-size          users per arm for a proportion or mean metric
  analyze-proportions  conversion-rate test: lift, CI, two-proportion z-test
  analyze-means        Welch t-test from summary stats (mean, sd, n per arm)
  srm                  sample ratio mismatch chi-square test

Examples
  python3 ab_test.py sample-size --baseline 0.10 --mde 0.02
  python3 ab_test.py sample-size --baseline 0.10 --mde 0.10 --relative --daily-traffic 12000
  python3 ab_test.py sample-size --metric mean --sd 45 --mde 2.5
  python3 ab_test.py analyze-proportions --control 1000 10000 --treatment 1100 10000
  python3 ab_test.py analyze-means --control 25.1 40.2 5000 --treatment 26.3 41.0 5000
  python3 ab_test.py srm --counts 50123 49210 --expected 0.5 0.5
Add --json to any subcommand for machine-readable output.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from statistics import NormalDist

N = NormalDist()


# --------------------------------------------------------------------------- special functions
def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for the incomplete beta function (Numerical Recipes)."""
    max_iter, eps, fpmin = 300, 3e-14, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > fpmin else fpmin)
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > fpmin else fpmin)
        c = 1.0 + aa / c
        c = c if abs(c) > fpmin else fpmin
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > fpmin else fpmin)
        c = 1.0 + aa / c
        c = c if abs(c) > fpmin else fpmin
        de = d * c
        h *= de
        if abs(de - 1.0) < eps:
            break
    return h


def betainc(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta I_x(a, b)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)
    front = math.exp(lbeta)
    if x < (a + 1) / (a + b + 2):
        return front * _betacf(a, b, x) / a
    return 1.0 - front * _betacf(b, a, 1 - x) / b


def gammaincc(a: float, x: float) -> float:
    """Regularized upper incomplete gamma Q(a, x)."""
    if x <= 0:
        return 1.0
    gln = math.lgamma(a)
    if x < a + 1:  # series for P, return 1 - P
        ap, s, delta = a, 1.0 / a, 1.0 / a
        for _ in range(1000):
            ap += 1
            delta *= x / ap
            s += delta
            if abs(delta) < abs(s) * 1e-15:
                break
        return max(0.0, 1.0 - s * math.exp(-x + a * math.log(x) - gln))
    b, c, d = x + 1 - a, 1.0 / 1e-300, 1.0 / (x + 1 - a)
    h = d
    for i in range(1, 1000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
        c = b + an / c
        c = c if abs(c) > 1e-300 else 1e-300
        de = d * c
        h *= de
        if abs(de - 1) < 1e-15:
            break
    return math.exp(-x + a * math.log(x) - gln) * h


def t_sf_two_sided(t: float, df: float) -> float:
    """Two-sided p-value for Student's t."""
    if math.isinf(df):
        return 2 * (1 - N.cdf(abs(t)))
    return betainc(df / 2, 0.5, df / (df + t * t))


def t_ppf(q: float, df: float) -> float:
    """Quantile of Student's t (q in (0.5, 1)) by bisection on the CDF."""
    if math.isinf(df) or df > 1e7:
        return N.inv_cdf(q)
    target = 2 * (1 - q)  # two-sided tail mass
    lo, hi = 0.0, 1000.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if t_sf_two_sided(mid, df) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def chi2_sf(x: float, df: int) -> float:
    return gammaincc(df / 2, x / 2)


# --------------------------------------------------------------------------- core calculations
def z_crit(alpha: float, one_sided: bool) -> float:
    return N.inv_cdf(1 - alpha if one_sided else 1 - alpha / 2)


def sample_size_proportion(baseline, mde, alpha=0.05, power=0.8, relative=False, ratio=1.0,
                           one_sided=False, variants=1):
    """Users in control (treatment = ratio * control). mde absolute unless relative=True."""
    p1 = baseline
    delta = baseline * mde if relative else mde
    p2 = p1 + delta
    if not (0 < p1 < 1 and 0 < p2 < 1):
        raise ValueError("baseline and baseline+MDE must be within (0, 1)")
    a = alpha / variants  # Bonferroni across treatment arms
    za, zb = z_crit(a, one_sided), N.inv_cdf(power)
    k = ratio
    pbar = (p1 + k * p2) / (1 + k)
    n_c = (za * math.sqrt(pbar * (1 - pbar) * (1 + 1 / k)) +
           zb * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2) / k)) ** 2 / delta ** 2
    n_c = math.ceil(n_c)
    return {"metric": "proportion", "baseline": p1, "target": p2, "mde_abs": delta,
            "mde_rel": delta / p1, "alpha": alpha, "alpha_per_comparison": a, "power": power,
            "one_sided": one_sided, "n_control": n_c, "n_treatment": math.ceil(n_c * k),
            "n_total": n_c + math.ceil(n_c * k) * variants}


def sample_size_mean(sd, mde, alpha=0.05, power=0.8, ratio=1.0, one_sided=False, variants=1,
                     baseline=None, relative=False):
    delta = (baseline * mde) if relative else mde
    if relative and baseline is None:
        raise ValueError("--relative for means needs --baseline (the control mean)")
    a = alpha / variants
    za, zb = z_crit(a, one_sided), N.inv_cdf(power)
    k = ratio
    n_c = math.ceil((za + zb) ** 2 * sd ** 2 * (1 + 1 / k) / delta ** 2)
    return {"metric": "mean", "sd": sd, "mde_abs": delta, "alpha": alpha, "alpha_per_comparison": a,
            "power": power, "one_sided": one_sided, "n_control": n_c,
            "n_treatment": math.ceil(n_c * k), "n_total": n_c + math.ceil(n_c * k) * variants}


def analyze_proportions(conv_c, n_c, conv_t, n_t, alpha=0.05):
    if not (0 <= conv_c <= n_c and 0 <= conv_t <= n_t) or n_c == 0 or n_t == 0:
        raise ValueError("conversions must be between 0 and n, n > 0")
    pc, pt = conv_c / n_c, conv_t / n_t
    diff = pt - pc
    pooled = (conv_c + conv_t) / (n_c + n_t)
    se_pooled = math.sqrt(pooled * (1 - pooled) * (1 / n_c + 1 / n_t))
    z = diff / se_pooled if se_pooled > 0 else 0.0
    p = 2 * (1 - N.cdf(abs(z)))
    se = math.sqrt(pc * (1 - pc) / n_c + pt * (1 - pt) / n_t)
    zc = z_crit(alpha, False)
    out = {"control_rate": pc, "treatment_rate": pt, "abs_diff": diff,
           "abs_ci": [diff - zc * se, diff + zc * se], "z": z, "p_value": p,
           "significant": p < alpha, "alpha": alpha}
    if pc > 0 and pt > 0:
        # CI for relative lift via delta method on log(pt/pc)
        se_log = math.sqrt((1 - pc) / (pc * n_c) + (1 - pt) / (pt * n_t))
        lr = math.log(pt / pc)
        out["rel_lift"] = pt / pc - 1
        out["rel_ci"] = [math.exp(lr - zc * se_log) - 1, math.exp(lr + zc * se_log) - 1]
    return out


def analyze_means(m_c, sd_c, n_c, m_t, sd_t, n_t, alpha=0.05):
    if n_c < 2 or n_t < 2:
        raise ValueError("need n >= 2 per arm")
    vc, vt = sd_c ** 2 / n_c, sd_t ** 2 / n_t
    se = math.sqrt(vc + vt)
    diff = m_t - m_c
    df = (vc + vt) ** 2 / (vc ** 2 / (n_c - 1) + vt ** 2 / (n_t - 1)) if (vc + vt) > 0 else float("inf")
    t = diff / se if se > 0 else 0.0
    p = t_sf_two_sided(t, df)
    tc = t_ppf(1 - alpha / 2, df)
    pooled_sd = math.sqrt(((n_c - 1) * sd_c ** 2 + (n_t - 1) * sd_t ** 2) / (n_c + n_t - 2))
    out = {"control_mean": m_c, "treatment_mean": m_t, "abs_diff": diff,
           "abs_ci": [diff - tc * se, diff + tc * se], "t": t, "df": df, "p_value": p,
           "significant": p < alpha, "alpha": alpha,
           "cohens_d": diff / pooled_sd if pooled_sd > 0 else None}
    if m_c != 0:
        out["rel_lift"] = diff / m_c
        out["rel_ci"] = [out["abs_ci"][0] / m_c, out["abs_ci"][1] / m_c]  # treats control mean as fixed
    return out


def srm(counts, expected=None, threshold=0.001):
    k = len(counts)
    if k < 2:
        raise ValueError("need at least two arms")
    if expected is None:
        expected = [1.0 / k] * k
    if len(expected) != k:
        raise ValueError("--expected must have one share per count")
    s = sum(expected)
    shares = [e / s for e in expected]
    total = sum(counts)
    exp_counts = [total * sh for sh in shares]
    chi2 = sum((o - e) ** 2 / e for o, e in zip(counts, exp_counts))
    p = chi2_sf(chi2, k - 1)
    return {"counts": counts, "expected_counts": exp_counts,
            "observed_shares": [c / total for c in counts], "expected_shares": shares,
            "chi2": chi2, "df": k - 1, "p_value": p, "srm_detected": p < threshold,
            "threshold": threshold}


# --------------------------------------------------------------------------- CLI
def pct(x):
    return f"{x * 100:.2f}%"


def print_result(kind, r, args):
    if args.json:
        print(json.dumps(r, indent=2))
        return
    if kind == "sample-size":
        if r["metric"] == "proportion":
            print(f"Baseline {pct(r['baseline'])} → target {pct(r['target'])} "
                  f"(MDE {r['mde_abs'] * 100:.2f} pp absolute, {pct(r['mde_rel'])} relative)")
        else:
            print(f"Mean metric, sd {r['sd']}, MDE {r['mde_abs']} (absolute)")
        tail = "one-sided" if r["one_sided"] else "two-sided"
        print(f"alpha {r['alpha']} ({tail}, per comparison {r['alpha_per_comparison']:.4g}), power {r['power']}")
        print(f"Users needed: control {r['n_control']:,} · each treatment {r['n_treatment']:,} · "
              f"total {r['n_total']:,}")
        if "days" in r:
            print(f"At {args.daily_traffic:,.0f} eligible users/day: {r['days']} days → run "
                  f"{r['weeks']} full week(s)")
    elif kind == "analyze-proportions":
        print(f"Control {pct(r['control_rate'])} · Treatment {pct(r['treatment_rate'])}")
        lo, hi = r["abs_ci"]
        print(f"Absolute diff {r['abs_diff'] * 100:+.2f} pp (95% CI {lo * 100:+.2f} to {hi * 100:+.2f} pp)"
              if r["alpha"] == 0.05 else
              f"Absolute diff {r['abs_diff'] * 100:+.2f} pp (CI {lo * 100:+.2f} to {hi * 100:+.2f} pp)")
        if "rel_lift" in r:
            print(f"Relative lift {r['rel_lift'] * 100:+.2f}% (CI {r['rel_ci'][0] * 100:+.2f}% to "
                  f"{r['rel_ci'][1] * 100:+.2f}%)")
        print(f"z = {r['z']:.3f}, p = {r['p_value']:.4g} → "
              f"{'significant' if r['significant'] else 'not significant'} at alpha {r['alpha']}")
        print("Reminder: check SRM and guardrails before acting.")
    elif kind == "analyze-means":
        print(f"Control {r['control_mean']:.4g} · Treatment {r['treatment_mean']:.4g}")
        lo, hi = r["abs_ci"]
        print(f"Difference {r['abs_diff']:+.4g} (CI {lo:+.4g} to {hi:+.4g})")
        if "rel_lift" in r:
            print(f"Relative lift {r['rel_lift'] * 100:+.2f}% (CI {r['rel_ci'][0] * 100:+.2f}% to "
                  f"{r['rel_ci'][1] * 100:+.2f}%, control mean treated as fixed)")
        print(f"Welch t = {r['t']:.3f}, df = {r['df']:.1f}, p = {r['p_value']:.4g} → "
              f"{'significant' if r['significant'] else 'not significant'} at alpha {r['alpha']}"
              + (f"; Cohen's d = {r['cohens_d']:.3f}" if r["cohens_d"] is not None else ""))
    elif kind == "srm":
        obs = ", ".join(f"{c:,} ({pct(s)})" for c, s in zip(r["counts"], r["observed_shares"]))
        exp = ", ".join(pct(s) for s in r["expected_shares"])
        print(f"Observed: {obs} · expected shares: {exp}")
        print(f"chi2 = {r['chi2']:.3f}, df = {r['df']}, p = {r['p_value']:.4g}")
        print("⚠️  SRM DETECTED — assignment or logging is broken; do not trust results until fixed."
              if r["srm_detected"] else f"No SRM (p ≥ {r['threshold']}).")


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("sample-size", help="users per arm")
    s.add_argument("--metric", choices=["proportion", "mean"], default="proportion")
    s.add_argument("--baseline", type=float, help="baseline rate (proportion) or control mean (mean + --relative)")
    s.add_argument("--mde", type=float, required=True, help="minimum detectable effect (absolute unless --relative)")
    s.add_argument("--relative", action="store_true", help="interpret --mde as relative (0.10 = +10%%)")
    s.add_argument("--sd", type=float, help="standard deviation (mean metric)")
    s.add_argument("--alpha", type=float, default=0.05)
    s.add_argument("--power", type=float, default=0.8)
    s.add_argument("--ratio", type=float, default=1.0, help="treatment:control allocation ratio")
    s.add_argument("--variants", type=int, default=1, help="number of treatment arms (Bonferroni)")
    s.add_argument("--one-sided", action="store_true")
    s.add_argument("--daily-traffic", type=float, help="eligible users per day (all arms) → duration")
    s.add_argument("--json", action="store_true")

    p = sub.add_parser("analyze-proportions", help="conversion test")
    p.add_argument("--control", nargs=2, type=int, metavar=("CONV", "N"), required=True)
    p.add_argument("--treatment", nargs=2, type=int, metavar=("CONV", "N"), required=True)
    p.add_argument("--alpha", type=float, default=0.05)
    p.add_argument("--json", action="store_true")

    m = sub.add_parser("analyze-means", help="Welch t-test from summary stats")
    m.add_argument("--control", nargs=3, type=float, metavar=("MEAN", "SD", "N"), required=True)
    m.add_argument("--treatment", nargs=3, type=float, metavar=("MEAN", "SD", "N"), required=True)
    m.add_argument("--alpha", type=float, default=0.05)
    m.add_argument("--json", action="store_true")

    r = sub.add_parser("srm", help="sample ratio mismatch check")
    r.add_argument("--counts", nargs="+", type=int, required=True)
    r.add_argument("--expected", nargs="+", type=float, help="expected shares (default equal)")
    r.add_argument("--threshold", type=float, default=0.001)
    r.add_argument("--json", action="store_true")
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "sample-size":
            if args.metric == "proportion":
                if args.baseline is None:
                    raise ValueError("--baseline is required for proportion metrics")
                r = sample_size_proportion(args.baseline, args.mde, args.alpha, args.power, args.relative,
                                           args.ratio, args.one_sided, args.variants)
            else:
                if args.sd is None:
                    raise ValueError("--sd is required for mean metrics")
                r = sample_size_mean(args.sd, args.mde, args.alpha, args.power, args.ratio, args.one_sided,
                                     args.variants, args.baseline, args.relative)
            if args.daily_traffic:
                days = math.ceil(r["n_total"] / args.daily_traffic)
                r["days"], r["weeks"] = days, max(1, math.ceil(days / 7))
        elif args.cmd == "analyze-proportions":
            r = analyze_proportions(*args.control, *args.treatment, alpha=args.alpha)
        elif args.cmd == "analyze-means":
            mc, sc, nc = args.control
            mt, st, nt = args.treatment
            r = analyze_means(mc, sc, int(nc), mt, st, int(nt), alpha=args.alpha)
        else:
            r = srm(args.counts, args.expected, args.threshold)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print_result(args.cmd, r, args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
