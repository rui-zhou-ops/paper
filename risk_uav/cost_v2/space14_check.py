"""Public aggregate replay, exact small covering checks and source integrity. No local data."""

from pathlib import Path
import csv, json, hashlib, random, math, re
from collections import Counter
from itertools import combinations
from space14_bounds import P, rows, render
from space14_prefix import reach
from space14_merge import render as combined
from space14_view import render as html
from space14_retrieve import queries

ROOT = Path(__file__).resolve().parent


def digest(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def brute(n, edges, cap):
    # Independent exhaustive subset/permitted gap search, tiny combinatorial instances.
    best = [n] * (cap + 1)
    for k in range(cap + 1):
        if k:
            best[k] = best[k - 1]
        for C in combinations(range(1, n), k):
            active = [e for e in edges if not any(min(e) < i <= max(e) for i in C)]
            for r in range(best[k]):
                if any(
                    all(set(S).intersection(e) for e in active)
                    for S in combinations(range(n), r)
                ):
                    best[k] = r
                    break
    return best


def toy():
    rng = random.Random(20261225)
    for n in range(2, 9):
        cap = min(3, n - 1)
        for _ in range(16):
            E = [
                e
                for r in (2, 3, 4)
                for e in combinations(range(n), r)
                if rng.random() < 0.13
            ]
            result = reach(n, E, cap, n)
            assert [x[0] for x in result] == brute(n, E, cap)
            for k, (v, parts) in enumerate(result):
                assert parts[0][0] == 0 and parts[-1][1] == n and len(parts) <= k + 1
                assert all(a[1] == b[0] for a, b in zip(parts, parts[1:]))
                assert sum(len(z) for _, _, z in parts) == v
                for i, j, z in parts:
                    assert all(i <= h < j for h in z)
                    assert all(
                        set(z).intersection(e) for e in E if e[0] >= i and e[-1] < j
                    )
    # Sample 0,5,0; both gaps forced, one exempt point suffices.
    assert [a[0] for a in reach(3, [(0, 1), (1, 2)], 2, 1)] == [1, 1, 0]
    h = 3 * math.sqrt(3) / 2
    e = 4 / (h + 1)
    assert (h - 1) / 2 < 1 < e and math.isclose(math.hypot(1.5, h - e), 1 + e)


def check():
    if not __debug__:
        raise ValueError("enable assertions")
    toy()
    for p, v in json.loads((P / "receipt.json").read_bytes()).items():
        assert digest(ROOT / p) == v, p
    assert render() == (P / "bounds.csv").read_text(encoding="utf8")
    assert combined() == (P / "frontier.csv").read_text(encoding="utf8")
    assert html() == (P / "index.html").read_text(encoding="utf8")
    a = rows(P / "bounds.csv")
    b = rows(P / "frontier.csv")
    assert len(a) == len(b) == 90 and sum(int(r["closed"]) for r in a) == 30
    for r, s in zip(a, b):
        k = int(s["budget"])
        T = int(s["threshold"])
        assert r["threshold"] == s["threshold"] and r["budget"] == s["budget"]
        assert s["lower"] == s["upper"] and s["supported"] != "0"
        f = int(s["lower"])
        assert (
            int(r["global_lower"])
            <= int(r["local_lower"])
            <= f
            <= int(r["endpoint_upper"])
        )
        assert f == (
            max(59 - 3 * k, 57 - 2 * k, 52 - k, (76 - k) // 2)
            if T == 10
            else max(11 - 2 * k, 10 - k, (14 - k) // 2)
        )
    c = rows(P.parent / "space7/certificates.csv")[0]
    assert (
        c["site"] == c["kind"] == "all"
        and int(c["paths"]) == 1141
        and int(c["n"]) == 58946
    )
    for t in [10, 20]:
        g = [
            z
            for z in rows(P.parent / "space13/cuts.csv")
            if int(z["threshold"]) == t and z["policy"] == "any"
        ]
        assert set(r["site"] for r in g) == {"08", "09", "10", "13"}
        h = Counter()
        for r in rows(P / "profiles.csv"):
            if int(r["threshold"]) == t:
                assert r["simple"] == r["lower"] == r["upper"]
                v = list(map(int, r["lower"].split()))
                assert v[-1] == 0 and min(v[:-1]) > 0
                h[len(v) - 1, v[0]] += int(r["paths"])
        u = Counter(
            {
                (int(r["cuts"]), int(r["min_bad"])): int(r["paths"])
                for r in rows(P / "endpoints.csv")
                if int(r["threshold"]) == t
            }
        )
        assert sum(u.values()) == 1141
        del u[0, 0]
        assert h == u and sum(h.values()) == int(c[f"forced{t}"])
        assert sum(i * w for (i, j), w in h.items()) == sum(int(r["cuts"]) for r in g)
        assert sum(j * w for (i, j), w in h.items()) == int(c[f"min{t}"])
    for x, y, z in zip(
        rows(P / "work.csv"), rows(P / "audit.csv"), rows(P / "primal.csv")
    ):
        assert x["initial"] == y["verified"] and x["added"] == "0"
        assert y["equal"] == y["compared"] and z["total"] == z["verified"]
    assert sum(int(z["verified"]) for z in rows(P / "primal.csv")) == 2370
    assert sum(int(z["positions"]) for z in rows(P / "primal.csv")) == 122530
    assert sum(int(z["intervals"]) for z in rows(P / "audit.csv")) == 74807
    with (P / "snapshot.tsv").open(encoding="utf8", newline="") as f:
        seen = set()
        for i, z in enumerate(csv.DictReader(f, delimiter="\t")):
            assert int(z["query"]) == i // 20 + 1 and int(z["rank"]) == i % 20 + 1
            doi = z["doi"]
            assert doi.startswith("10.") and int(z["first_seen"]) == int(
                doi not in seen
            )
            seen.add(doi)
    assert len(seen) == 420 and i + 1 == 20 * len(queries) == 440
    assert len((P / "web.tsv").read_text(encoding="utf8").splitlines()) == 100
    refs = (ROOT / "SPACE14_SOURCES.md").read_text(encoding="utf8")
    assert re.findall(r"^\|(\d\d)\|", refs, re.M) == [f"{i:02}" for i in range(1, 33)]
    assert refs.count("](https://") >= 37
    print(
        "SPACE14 OK: 112 exhaustive toys, 90 aggregate budgets, 22 DOI queries, 32 core entries. Private witnesses not loaded."
    )


if __name__ == "__main__":
    check()
