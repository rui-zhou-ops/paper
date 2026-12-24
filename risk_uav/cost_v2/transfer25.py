"""25C. Deterministic feasibility calculations on public aggregate tables only."""

import argparse
import csv
import io
from fractions import Fraction
from itertools import combinations
from math import comb
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "results"
CAP = RESULTS / "capacity" / "analysis"
OUT = RESULTS / "transfer25"
BATCHES = {24: "holdout", 25: "expanded"}


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def check(value):
    if not value:
        raise ValueError("Historical totals or calculation inconsistent")


def fmt(x):
    return f"{float(x):.10f}"


def needed(k, good, bad):
    """Necessary changes at exactly k selected links. Ignores matching conflicts."""
    check(k > 0 and good >= 0 and bad >= 0)
    allowable = k // 10
    demand = k - allowable
    return dict(
        k=k,
        fail_limit=allowable,
        strict_needed=demand,
        min_new_strict=max(0, demand - good),
        min_drop_bad=max(0, bad - allowable),
        min_drop_total=max(0, good + bad - k, bad - allowable),
        min_new_total=max(0, k - good - bad, demand - good),
    )


def release(m, n, r, d):
    # m remain after n uniformly sampled items. d is a fixed failure count.
    check(m >= 1 and n >= 0 and 0 <= r <= n and 0 <= d <= m + n)
    return Fraction(
        sum(comb(n, x) * comb(m, d - x) for x in range(min(r, d) + 1)), comb(m + n, d)
    )


def worst(m, n, r):
    return release(m, n, r, m // 10 + 1 + r)


def sample(m, r):
    # At fixed remainder, enlarging the audit dilutes a fixed number of bad items
    # among more positions. The chance of at least h remaining falls.
    lo, hi = r, max(1, r + 1)
    while 20 * worst(m, hi, r) > 1:
        hi *= 2
    while hi - lo > 1:
        mid = (hi + lo) // 2
        if 20 * worst(m, mid, r) <= 1:
            hi = mid
        else:
            lo = mid
    check(20 * worst(m, hi, r) <= 1 < 20 * worst(m, hi - 1, r))
    return hi


def audit(node, baseline, m, r):
    n = sample(m, r)
    N = m + n
    # Expected workload only. Never include a bad release as a quality success.
    max_d = max(d for d in range(m // 10 + 1) if m * release(m, n, r, d) > baseline)
    row = dict(
        node=node,
        baseline=baseline,
        remain=m,
        r=r,
        audit=n,
        pool=N,
        critical_d=m // 10 + 1 + r,
        false_release_max=fmt(worst(m, n, r)),
        one_less=fmt(worst(m, n - 1, r)),
        required_release_gt=fmt(Fraction(baseline, m)),
        max_d_in_sure_risk_range_with_expected_gain=max_d,
    )
    for d in (1, 3, 5, m // 10):
        tag = "at_limit" if d == m // 10 else f"d{d}"
        p = release(m, n, r, d)
        row["release_" + tag] = fmt(p)
        row["expected_net_" + tag] = fmt(m * p - baseline)
    return row


def spread(node, layer):
    """Upper bounds with at most j videos escaping the old score capacity."""
    stats = [v for v in read(CAP / "video.csv") if int(v["node"]) == node]
    # Unchanged videos cannot exceed k. Count every such prediction as a
    # possible pass, even though some may have to fail.
    old = [int(v["k"]) for v in stats]
    zero = [int(v["strict_zero"]) for v in stats]
    slots = [int(v["matching"]) for v in stats]
    check(
        (sum(old), sum(zero), sum(slots))
        == tuple(int(layer[key]) for key in ("pred_k", "strict_zero", "matching"))
    )
    base = [min(x, y) for x, y in zip(old, zero, strict=True)]
    gains = sorted((z - b for z, b in zip(zero, base, strict=True)), reverse=True)
    out = []
    for j in range(len(stats) + 1):
        # Maximise the minimum jointly, not each term on a different subset.
        def upper(changed):
            possible = sum(
                slots[i] if i in changed else old[i] for i in range(len(stats))
            )
            passed = sum(
                zero[i] if i in changed else base[i] for i in range(len(stats))
            )
            return min(possible, 10 * passed // 9)

        bounds = [upper(s) for s in combinations(range(len(stats)), j)]
        out.append(
            dict(
                node=node,
                at_most_videos=j,
                max_strict_possible_upper=sum(base) + sum(gains[:j]),
                auto_upper=max(bounds),
                subsets_exact_j=len(bounds),
                subsets_not_ruled_out_at_one=sum(
                    x > int(layer["target"]) - 1 for x in bounds
                ),
            )
        )
    return out


def compute():
    frontier = {(int(t["node"]), int(t["k"])): t for t in read(CAP / "frontier.csv")}
    layers = {
        int(t["node"]): t for t in read(CAP / "summary.csv") if t["stage"] == "frozen"
    }
    history = {int(t["node"]): t for t in read(CAP / "history.csv")}
    edits, scenarios, audits, spans = [], [], [], []
    for node, batch in BATCHES.items():
        spans.extend(spread(node, layers[node]))
        h = history[node]
        e, b = int(h["events"]), int(h["fixed2"])
        totals = read(RESULTS / batch / "analysis" / "summary.csv")
        data = {t["method"]: t for t in totals}
        check(len(totals) == len(data) == 23 and int(data["fixed2"]["auto"]) == b)
        for method, t in data.items():
            good = int(t["correct"])
            bad = sum(int(t[name]) for name in ("unknown", "returns", "wrong"))
            check(
                t["seq"] == "total"
                and int(t["events"]) == e
                and good + bad == int(t["auto"]) == e - int(t["manual"])
                and good == int(t["direct"]) + int(t["skips"])
            )
            if method in ("fixed2", "net", "score", "count"):
                check((good + bad, bad) == (int(h[method]), int(h[method + "_fail"])))
        for goal, saved in [
            ("one", 1),
            ("five_pct", (e - b + 19) // 20),
            ("ten_pct", (e - b + 9) // 10),
        ]:
            k = b + saved
            check(k <= int(layers[node]["matching"]))
            row = frontier[node, k]
            required = k - k // 10
            scenarios.append(
                dict(
                    node=node,
                    goal=goal,
                    baseline=b,
                    manual_base=e - b,
                    manual_saved=saved,
                    auto=k,
                    fail_limit=k // 10,
                    strict_needed=required,
                    at_most_extra_checks_for_any_gain=saved - 1,
                    frozen_min_worst=row["min_worst"],
                    frozen_min_pooled=row["min_pooled"],
                    frozen_loss_reduction_lb_approx=fmt(
                        k * (Fraction(row["min_pooled"]) - Fraction(1, 10))
                    ),
                    direct_zero_oracle=int(layers[node]["direct_zero"]),
                )
            )
            for method, t in data.items():
                old, good = int(t["auto"]), int(t["correct"])
                edits.append(
                    dict(
                        node=node,
                        goal=goal,
                        method=method,
                        old=old,
                        good=good,
                        failed=old - good,
                        unknown=int(t["unknown"]),
                        skip=int(t["skips"]),
                        **needed(k, good, old - good),
                    )
                )
            for r in (0, 1, 2):
                audits.append(audit(node, b, k, r))
    return {"targets": scenarios, "exchange": edits, "audit": audits, "spread": spans}


def render(rows):
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--new",
        type=Path,
        help="Write to a new directory only. Default verifies checked-in tables.",
    )
    dest = parser.parse_args().new
    tables = compute()
    if dest is not None:
        dest.mkdir(exist_ok=False)
    for name, rows in tables.items():
        result = render(rows)
        path = (dest or OUT) / (name + ".csv")
        if dest is not None:
            with path.open("x", encoding="utf-8", newline="") as f:
                f.write(result)
        else:
            check(path.read_text(encoding="utf-8") == result)
        print(name, len(rows))


if __name__ == "__main__":
    main()
