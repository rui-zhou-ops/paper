"""Paired timing protocol. The reference answers are never fed to the methods."""

from space16_data import paths, read, save, guard, Path, sys, pd, DEV
from space18_speed import *
import time, hashlib, gc, json, platform
from threadpoolctl import threadpool_limits

SITES = tuple(sorted(DEV))
KEYS = (
    "calls single affine quadratic pair triple whole solves retry local witness".split()
)
TH = (10000000, 20000000, 5000000, 9227000, 15000000)


def windows(n):
    lengths = {max(2, n * j // k) for j, k in ((1, 4), (1, 2), (3, 4), (9, 10))}
    return sorted(
        {
            (i, i + l)
            for l in lengths
            if l < n
            for i in [j * (n - l) // 3 for j in range(4)]
        }
    )


def prepare(root):
    cached = read(root / "space17/support.csv").set_index("path")
    groups = {s: [] for s in SITES}
    for p, s, _, y, h in paths(root):
        rec = cached.loc[p]
        assert rec.site == s and rec.n == len(y)
        groups[s].append((p, y, h, int(rec.lo), int(rec.hi)))
    assert sum(len(g) for g in groups.values()) == 1141
    assert sum(len(windows(len(y))) for g in groups.values() for _, y, *_ in g) == 15114
    assert sum(lo > 10000 for g in groups.values() for _, y, h, lo, hi in g) == 1015
    return groups


def suite(groups, name):
    jobs = {}
    for s, arr in groups.items():
        if name == "cuts":
            for T in TH:
                jobs[str(T), s] = [(y, h, T) for p, y, h, lo, hi in arr]
        if name == "fixed":
            for T in TH[:2]:
                jobs[str(T), s] = [
                    (y[i:j], h[i : j - 1], T)
                    for p, y, h, lo, hi in arr
                    for i, j in windows(len(y))
                ]
        if name == "tight":
            for tag, sign in [("minus", -1), ("plus", 1)]:
                jobs[tag, s] = [
                    (y, h, (lo if sign < 0 else hi) + sign * 10000)
                    for p, y, h, lo, hi in arr
                    if lo > 10000
                ]
    return jobs


def timed(mode, work, is_cut):
    t = time.perf_counter_ns()
    e = Engine(mode)
    if is_cut:
        result = [e.cuts(*z) for z in work]
    else:
        result = [e.decide(*z) for z in work]
    stats = e.stats
    del e
    ns = time.perf_counter_ns() - t
    assert stats["calls"] == sum(
        stats[k]
        for k in ["single", "affine", "quadratic", "pair", "triple", "whole", "witness"]
    )
    assert stats["witness"] <= stats["local"]
    total = sum(map(len, result)) if is_cut else sum(not k for k in result)
    digest = hashlib.sha256(repr(result).encode()).hexdigest()
    return result, dict(
        ns=ns,
        digest=digest,
        items=len(work),
        answer=total,
        **{k: stats[k] for k in KEYS},
    )


def order(i):
    # A full cycle of cyclic shifts and their reverses, balancing first and last.
    off = i // 2 % len(MODES)
    z = MODES[off:] + MODES[:off]
    return z if i % 2 == 0 else z[::-1]


def run(root, dest, name, rounds=10):
    tic = time.perf_counter()
    guard(dest)
    assert name in ("cuts", "tight", "fixed")
    print("bench", name, rounds, time.strftime("%Y-%m-%d %H:%M:%S"), flush=True)
    groups = prepare(root)
    jobs = suite(groups, name)
    with threadpool_limits(limits=1):
        for m in MODES:
            warm = [x for w in jobs.values() for x in w[:4]]
            timed(m, warm, name == "cuts")
        ref = {}
        for it in range(rounds):
            rows = []
            file = dest / f"{name}_{it:02d}.csv"
            if file.exists():
                for row in pd.read_csv(file, dtype=str).itertuples():
                    key = (row.threshold, row.site)
                    assert ref.setdefault(key, row.digest) == row.digest
                continue
            for tag, site in list(jobs) if it % 2 == 0 else list(jobs)[::-1]:
                work = jobs[tag, site]
                expected = None
                for rank, mode in enumerate(order(it)):
                    gc.collect()
                    answer, stats = timed(mode, work, name == "cuts")
                    if expected is None:
                        expected = answer
                    assert expected == answer, (name, site, tag, mode, "mismatch")
                    assert (
                        ref.setdefault((tag, site), stats["digest"]) == stats["digest"]
                    )
                    rows.append(
                        dict(
                            suite=name,
                            rep=it,
                            rank=rank,
                            mode=mode,
                            site=site,
                            threshold=tag,
                            **stats,
                        )
                    )
            frame = pd.DataFrame(rows)
            save(file, frame)
            print(
                name,
                it,
                (frame.groupby("mode").ns.sum() / 1e9).round(4).to_dict(),
                round(time.perf_counter() - tic, 2),
                flush=True,
            )


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        sys.argv[3],
        int(sys.argv[4]) if len(sys.argv) > 4 else 10,
    )
