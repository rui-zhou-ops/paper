"""Finite population decision and workload curves. Uses no case labels or human records."""

import argparse
import csv
from fractions import Fraction
from functools import lru_cache
from math import comb
from pathlib import Path

from blind_audit import LOOKS, N, action, upper_count

TOTAL = 3356
FIXED2 = 2859
PRIMARY = "two_look"
FUTURE = "future_66"
DESIGNS = {PRIMARY: LOOKS, FUTURE: (36, 66)}
CONTROLS = {"one_30": (30, 0), "one_63": (63, 2), "one_73": (73, 2)}
HERE = Path(__file__).resolve().parent


@lru_cache(None)
def mass(n_pop, k, n, x):
    """An impossible conditional branch contributes exactly zero."""
    if not (
        0 <= k <= n_pop
        and 0 <= n <= n_pop
        and 0 <= x <= min(n, k)
        and n - x <= n_pop - k
    ):
        return Fraction(0)
    return Fraction(comb(k, x) * comb(n_pop - k, n - x), comb(n_pop, n))


def routes(k, method):
    if not 0 <= k <= N:
        raise ValueError("Count outside the cohort")
    if method in CONTROLS:
        n, c = CONTROLS[method]
        return {(n, x): mass(N, k, n, x) for x in range(c + 1)}, Fraction(0)
    if method not in DESIGNS:
        raise ValueError("Unknown method")
    a, b = DESIGNS[method]
    success = {(a, 0): mass(N, k, a, 0)}
    cont = Fraction(0)
    for first in (1, 2):
        p = mass(N, k, a, first)
        cont += p
        for x in range(first, 3):
            prob = p * mass(N - a, k - first, b - a, x - first)
            success[b, x] = success.get((b, x), Fraction(0)) + prob
    return success, cont


def evaluate(k, method=PRIMARY):
    win, go = routes(k, method)
    p = sum(win.values())
    reviewed = (
        DESIGNS[method][0] + (DESIGNS[method][1] - DESIGNS[method][0]) * go
        if method in DESIGNS
        else CONTROLS[method][0]
    )
    retained = sum((N - n) * v for (n, x), v in win.items())
    # All events charged once on failure. Sampled cases are never charged twice.
    fallback = N - reviewed - retained
    bad = sum((v for (n, x), v in win.items() if 10 * (k - x) > N - n), Fraction(0))
    if not (0 <= bad <= p <= 1 and 0 <= go <= 1 and fallback >= 0):
        raise ValueError("Invalid probability or workload")
    return {
        "method": method,
        "K": k,
        "population_rate": k / N,
        "p_continue": float(go),
        "p_pass": float(p),
        "p_inconclusive": float(1 - p),
        "p_unsafe_pass": float(bad),
        "expected_audit": float(reviewed),
        "expected_fallback": float(fallback),
        "expected_auto": float(retained),
        "expected_manual": float(TOTAL - retained),
        "expected_saved": float(FIXED2 - TOTAL + retained),
    }


def verify_rules():
    # Cost equations must describe the actual registered decision, including early stops.
    if (N, LOOKS) != (657, (36, 73)):
        raise ValueError("Protocol changed")
    for n in LOOKS:
        for x in range(n + 1):
            expected = (
                "stop_pass"
                if (x == 0 or (n == 73 and x <= 2))
                else "continue"
                if n == 36 and x <= 2
                else "stop_inconclusive"
            )
            if action(n, x)["action"] != expected:
                raise ValueError("Unexpected stopping rule")
    for n, c in CONTROLS.values():
        if not (
            10 * upper_count(N, n, c, 0.05)
            <= N - n
            < 10 * upper_count(N, n, c + 1, 0.05)
        ):
            raise ValueError("Invalid one-look comparator")


def joint_paths(k, a, b):
    # Given x failures in the first b positions, their x positions are uniform.
    # If x=1 or 2, we reach the second look precisely when at least one is in
    # the first a positions. This expression is independent of routes().
    return {
        (a, 0): mass(N, k, a, 0),
        **{
            (b, x): mass(N, k, b, x) * (1 - Fraction(comb(b - a, x), comb(b, x)))
            for x in (1, 2)
        },
    }


def optimize():
    """For future batches only. The original draw and action() are untouched."""
    a = LOOKS[0]
    table = []
    for b in range(a + 1, LOOKS[1] + 1):
        worst = Fraction(-1)
        for k in range(N + 1):
            error = sum(
                (
                    p
                    for (n, x), p in joint_paths(k, a, b).items()
                    if (k - x) * 10 > N - n
                ),
                Fraction(),
            )
            if error > worst:
                worst = error
                worst_k = k
        table.append(
            {
                "first": a,
                "total": b,
                "additional": b - a,
                "max_unsafe_pass": float(worst),
                "K_at_max": worst_k,
                "within_5pct": worst <= Fraction(1, 20),
            }
        )
    return table


def assess():
    rows = []
    summary = []
    for method in (*DESIGNS, *CONTROLS):
        series = [evaluate(k, method) for k in range(N + 1)]
        rows.extend(series)
        last = max(r["K"] for r in series if r["expected_saved"] > 0)
        peak = max(series, key=lambda r: r["p_unsafe_pass"])
        summary.append(
            {
                "method": method,
                "max_unsafe_pass": peak["p_unsafe_pass"],
                "K_at_max": peak["K"],
                "last_K_saving": last,
                "saving_at_last": series[last]["expected_saved"],
                "saving_next": series[last + 1]["expected_saved"],
                "max_mean_audit": max(r["expected_audit"] for r in series),
            }
        )
    return rows, summary


def write(path, rows):
    with path.open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        w.writeheader()
        for row in rows:
            w.writerow(
                {
                    k: format(v, ".10g") if isinstance(v, float) else v
                    for k, v in row.items()
                }
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE / "results")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    verify_rules()
    grid = optimize()
    if min(row["total"] for row in grid if row["within_5pct"]) != DESIGNS[FUTURE][1]:
        raise ValueError("Recheck prospective design")
    write(args.out / "audit_look_grid.csv", grid)
    rows, summary = assess()
    write(args.out / "audit_all_counts.csv", rows)
    write(
        args.out / "audit_scenarios.csv",
        [
            r
            for r in rows
            if r["K"] in [0, 3, 7, 10, 13, 14, 15, 20, 33, 60, 63, 66, 112, 657]
        ],
    )
    write(args.out / "audit_designs.csv", summary)
    for item in summary:
        print(item)
