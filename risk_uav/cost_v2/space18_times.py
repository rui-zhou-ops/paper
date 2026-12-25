"""Export only reference-free counts/times. Independently replay all summary tables."""

from collections import defaultdict, Counter
import csv, io, sys
from statistics import median
from pathlib import Path
from space18_triangle import P

MODES = ("direct", "reuse", "line", "screen", "four")
SITES = ("08", "09", "10", "13")
REQUESTS = {
    "cuts": ["10000000", "20000000", "5000000", "9227000", "15000000"],
    "tight": ["minus", "plus"],
    "fixed": ["10000000", "20000000"],
}
COUNTS = "items answer calls single affine quadratic pair triple whole solves retry local witness".split()
GOLD = [75, 13, 162, 89, 29]


def rows(path):
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def encode(z):
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, fieldnames=list(z[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(z)
    return out.getvalue()


def clean(folder):
    # Equality was checked per decision in the runner. Check digests across orders too.
    result = []
    refs = {}
    for suite in REQUESTS:
        for rep in range(10):
            for x in rows(folder / f"{suite}_{rep:02d}.csv"):
                assert x["suite"] == suite and int(x["rep"]) == rep
                k = suite, x["threshold"], x["site"]
                d = x.pop("digest")
                assert len(d) == 64 and refs.setdefault(k, d) == d
                result.append(x)
    return result


THIN = ("reuse", "line", "screen", "adjacent", "thin")


def summarize(data, requests=REQUESTS, MODES=MODES):
    g = defaultdict(list)
    assert len(data) == sum(len(v) for v in requests.values()) * 4 * 5 * 10
    for x in data:
        name, tag, site, mode = x["suite"], x["threshold"], x["site"], x["mode"]
        assert tag in requests[name] and site in SITES and mode in MODES
        rep, rank = int(x["rep"]), int(x["rank"])
        assert 0 <= rep < 10 and 0 <= rank < 5 and int(x["ns"]) > 0
        assert MODES[(rep // 2 + (4 - rank if rep % 2 else rank)) % 5] == mode
        g[name, tag, site, mode].append(x)
    result = []
    for name, tags in requests.items():
        for tag in tags:
            for site in ("all",) + SITES:
                metrics = {}
                times = {}
                for m in MODES:
                    counts = Counter({k: 0 for k in COUNTS})
                    ns = [0] * 10
                    for s in SITES if site == "all" else (site,):
                        records = g[name, tag, s, m]
                        assert sorted(int(x["rep"]) for x in records) == list(range(10))
                        assert sorted(int(x["rank"]) for x in records) == sorted(
                            list(range(5)) * 2
                        )
                        for x in records:
                            ns[int(x["rep"])] += int(x["ns"])
                        for k in COUNTS:
                            a = {int(x[k]) for x in records}
                            assert len(a) == 1 and min(a) >= 0
                            counts[k] += a.pop()
                    assert counts["calls"] == sum(
                        counts[k]
                        for k in "single affine quadratic pair triple whole witness".split()
                    )
                    assert counts["local"] >= counts["witness"]
                    assert (
                        counts["solves"]
                        <= counts["whole"]
                        + counts["local"]
                        + counts["retry"]
                        + 3 * counts["whole"]
                    )
                    if m == "screen":
                        assert counts["local"] == counts["witness"] == 0
                    metrics[m] = counts
                    times[m] = ns
                for k in ("items", "answer", "calls", "single"):
                    assert len({metrics[m][k] for m in MODES}) == 1
                if site == "all":
                    assert (
                        counts["items"]
                        == dict(cuts=1141, fixed=15114, tight=1015)[name]
                    )
                    if name == "cuts":
                        assert counts["answer"] == GOLD[tags.index(tag)]
                    if name == "tight":
                        assert counts["answer"] == (1015 if tag == "minus" else 0)
                if name != "cuts":
                    assert counts["calls"] == counts["items"]
                for m in MODES:
                    v = times[m]
                    z = sorted(v)
                    line = dict(
                        suite=name, threshold=tag, site=site, mode=m, **metrics[m]
                    )
                    assert median(v) > 0
                    for key, stat in [
                        ("median", median(v)),
                        ("min", min(v)),
                        ("max", max(v)),
                        ("q1", z[2]),
                        ("q3", z[7]),
                    ]:
                        line[key + "_ms"] = f"{stat/1e6:.6f}"
                    for baseline in (
                        MODES[:-1]
                        if MODES == THIN
                        else ("direct", "reuse", "line", "screen")
                    ):
                        y = times[baseline]
                        line[baseline + "_ratio"] = f"{median(y)/median(v):.5f}"
                        line[baseline + "_paired"] = (
                            f"{median(x/b for x,b in zip(y,v)):.5f}"
                        )
                        line[baseline + "_faster"] = sum(a < b for a, b in zip(v, y))
                    result.append(line)
    return result


def show(res):
    print("time, solves, whole, local, rejects and current wins over screen")
    for x in res:
        if x["site"] != "all":
            continue
        print(
            *(
                x[k]
                for k in "suite threshold mode answer median_ms solves whole local witness screen_faster".split()
            )
        )


def write(dest, name, table):
    with (dest / name).open("x", encoding="utf8", newline="") as f:
        f.write(encode(table))


if __name__ == "__main__":
    data = clean(Path(sys.argv[1]))
    thin = "--thin" in sys.argv
    res = summarize(data, MODES=THIN if thin else MODES)
    show(res)
    dest = Path(sys.argv[2])
    prefix = "thin_" if thin else ""
    write(dest, prefix + "times.csv", data)
    write(dest, prefix + "summary.csv", res)
