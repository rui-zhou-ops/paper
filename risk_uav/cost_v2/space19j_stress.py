"""19J. Exact order oracles, altered certificates, and strict boundary cases.
The default run reads only local public examples. Python 3.10+ with assertions on.
"""

import ast, csv, sys, json, copy, itertools
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
from space19j_order import search
from space19i_verify import check, equation, T
from space19i_cross import audit

here = Path(__file__).resolve().parent


def sources():
    def functions(src):
        text = (here / (src + ".py")).read_text(encoding="utf8")
        return {
            x.name: ast.dump(x)
            for x in ast.parse(text).body
            if isinstance(x, ast.FunctionDef)
        }

    if (here / "space19f_algo.py").exists():
        snapshot = functions("space19j_order")
        for src in ("space19f_algo", "space19f_global", "space19h_algo"):
            for name, body in functions(src).items():
                if name in snapshot:
                    assert snapshot.pop(name) == body
        assert not snapshot


def antichains(pool):
    yield ()
    for i, b in enumerate(pool):
        for rest in antichains([k for k in pool[i + 1 :] if (k & b) not in (b, k)]):
            yield (b,) + rest


def oracle(n):
    counts = Counter()
    N = tuple(range(n))
    masks = {tuple(j for j in N if b >> j & 1): b for b in range(1 << n)}
    spans = {K: (max(K) - min(K) + 1 if K else 0) for K in masks}
    pool = [b for K, b in masks.items() if len(K) >= 2]
    # Every admissible upward-closed family either contains the empty set
    # or has an antichain of minimal members of size at least two.
    for base in itertools.chain([(0,)], antichains(pool)):
        if not base:
            continue
        counts["families"] += 1
        good = {K for K, b in masks.items() if any(b & a == a for a in base)}

        def ok(S):
            return S in good

        target = min(map(len, good))
        opts = {K for K in good if len(K) == target}
        J = min(spans[K] for K in opts)
        W = min(spans[K] for K in good)
        counts["conflicts"] += int(J > W)

        # Never claim pair exclusion when a pair is feasible.
        def no_pair():
            return target > 2

        for S in sorted(good):
            best, w, route, _ = search("H2", N, S, ok, no_pair, lambda _: None)
            counts["seeds"] += 1
            assert best in opts and spans[best] == J and w == W, (
                n,
                base,
                S,
                best,
                w,
                J,
                W,
            )
        K, w, _, found = search("H1", N, N, ok, no_pair, lambda _: None)
        assert K in opts and w == W and spans[K] == J and set(found) == opts
    return counts


def tamper():
    data = json.loads((here / "results/space19i/examples.json").read_bytes())
    counts = Counter()
    for r in data:
        for verifier in (check, audit):
            assert verifier(r["y"], r["h"], r["cert"]) == r["size"]
            for fault in [
                "contact",
                "row",
                "lambda",
                "coordinate",
                "gap",
                "norm",
                "extension",
                "sign",
                "repeat",
            ]:
                d = copy.deepcopy(r)
                c = d["cert"]
                n = max(c["S"]) - min(c["S"]) + 1
                if fault == "contact":
                    c["S"].pop()
                if fault == "row":
                    c["act"].pop()
                if fault == "lambda":
                    c["Z"][-1] = 0
                if fault == "coordinate":
                    d["y"][c["S"][0]][0] += 1
                if fault == "gap":
                    d["h"][c["S"][0]] = 0
                if fault == "norm":
                    c["Z"][2 * n] = 0
                if fault == "extension":
                    if not c["outer"]:
                        continue
                    c["outer"][0][1] += 10**42
                if fault == "sign":
                    c["B"][0] = [-x for x in c["B"][0]]
                if fault == "repeat":
                    c["S"].append(c["S"][-1])
                try:
                    verifier(d["y"], d["h"], c)
                except AssertionError:
                    counts[fault] += 1
                else:
                    raise ValueError(("accepted", fault, verifier.__name__))
    return counts


def degeneracy():
    # x=(0,3,6,9), y=(-1,4,5,10), planar with second component zero.
    # z_l=x_i-y_i and squared rows. Speed multipliers (2,1,2)/18.
    y = [(F(i), F(0)) for i in [-1, 4, 5, 10]]
    h = [100000] * 3
    # Verify exact stationarity for two positive and two sparse systems.
    for b in [
        (F(1, 3), F(1, 6), F(1, 3)),
        (F(3, 8), F(1, 4), F(3, 8)),
        (F(1, 2), 0, 0),
        (0, 0, F(1, 2)),
    ]:
        g = [r - s for r, s in zip((0,) + b, b + (0,))]
        assert sum(map(abs, g)) == 1
        assert all(
            gi == (yi[0] - 3 * i) * abs(gi) for i, (gi, yi) in enumerate(zip(g, y))
        )
    # A single pair has an invertible local Jacobian.
    Q, L, evalF = equation(y[:2], h[:1], [0, 1, 2])
    _, raw = evalF([0, 0, 3 * T, 0, T, T // 2, T // 2, T // 6])
    # Replace the rounded motion multiplier in the position Hessian by 1/6.
    J = [[F(t, Q * T) for t in row] for row in raw]
    for a in range(2):
        for i, j in itertools.product((0, 1), repeat=2):
            J[2 * i + a][2 * j + a] += (-1) ** (i + j) * (F(1, 6) - F(T // 6, T))
    for i in range(len(J)):
        k = next(k for k in range(i, len(J)) if J[k][i])
        J[i], J[k] = J[k], J[i]
        for j in range(i + 1, len(J)):
            r = J[j][i] / J[i][i]
            J[j] = [u - r * v for u, v in zip(J[j], J[i])]
    # Exact threshold test on a pair: E=(3.002-3)/2 = 1mm.
    e = (F(3002, 1000) - 3) / 2
    assert e == F(1, 1000) and not e < F(1, 1000)


def main():
    sources()
    degeneracy()
    out = []
    for n in range(1, 6):
        counts = oracle(n)
        print(n, counts, flush=True)
        out.extend(
            ("oracle", str(n), k, counts[k]) for k in ("families", "seeds", "conflicts")
        )
    bad = tamper()
    print("rejected", sum(bad.values()), bad)
    out.extend(("fault", "both_verifiers", k, v) for k, v in sorted(bad.items()))
    if len(sys.argv) > 1:
        with Path(sys.argv[1]).open("w", newline="", encoding="utf8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["test", "scope", "event", "count"])
            w.writerows(out)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    main()
