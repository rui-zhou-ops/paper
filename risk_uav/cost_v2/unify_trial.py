"""Maximum sharing on the residual comparison set. No reference or human input."""

from argparse import ArgumentParser
from itertools import combinations
from pathlib import Path
from collections import defaultdict
from unify_freeze import frozen, read_locked, seal, PUBLIC, require, np, pd
from unify_overlap import packing, tracks, overlap


def assign(base, t):
    jobs = []
    totals = []
    for s in t["roster"].seq:
        by, _ = tracks(base / "front" / s)
        events = t["review"].query("seq==@s")
        conflicts = t["overlap"].query("seq==@s and suspect")
        tasks = defaultdict(list)
        for r in events.itertuples():
            tasks[r.new].append(("link", r.old, r.unify_p, 0, ("link", r.new, r.old)))
        for r in conflicts.itertuples():
            for i, j in [(r.a, r.b), (r.b, r.a)]:
                common = sorted(set(sorted(by[i])[:5]) & by[j].keys())
                if not common:
                    continue
                u = [overlap(by[i][f], by[j][f]) for f in common]
                focus = common[int(np.argmax(u))]
                if max(u) >= 0.50:
                    tasks[i].append(("duplicate", j, max(u), focus, ("dup", r.a, r.b)))
        options = []
        slots = []
        for i, edges in tasks.items():
            for a, b in combinations(edges, 2):
                if a[1] == b[1]:
                    continue
                mix = int(a[0] == "duplicate") + int(b[0] == "duplicate")
                slots.append([a[4], b[4]])
                options.append(
                    dict(
                        seq=s,
                        target=i,
                        a=a[1],
                        b=b[1],
                        af=a[3],
                        bf=b[3],
                        kind=["link", "mixed", "overlap"][mix],
                        value=a[2] + b[2],
                        extra=mix,
                    )
                )
        n = len(options)
        # Lexicographic. Maximize pairs, then prefer overlap and high-scoring alternatives.
        scores = [(n + 1) * 6 + v["value"] + 2 * v["extra"] for v in options]
        picked = packing(slots, np.ones(n), n, scores) if n else []
        require(
            len(set(k for j in picked for k in slots[j])) == 2 * len(picked),
            "Duplicate task",
        )
        jobs.extend(options[j] for j in picked)
        count = len(events) + len(conflicts)
        totals.append(
            dict(
                seq=s,
                links=len(events),
                duplicates=len(conflicts),
                groups=len(picked),
                singletons=count - 2 * len(picked),
                shared_pages=count - len(picked),
                relations=count,
            )
        )
    return pd.DataFrame(jobs), pd.DataFrame(totals)


def design(jobs):
    rng = np.random.default_rng(1801)
    candidates = []
    slots = []
    gains = []
    for (s, kind), g in jobs.groupby(["seq", "kind"]):
        pool = list(g.sort_values(["value", "target", "a", "b"]).itertuples())
        for pos, a in enumerate(pool):
            for b in pool[pos + 1 : pos + 13]:
                ids = {a.target, a.a, a.b, b.target, b.a, b.b}
                if len(ids) != 6:
                    continue
                candidates.append((a, b))
                slots.append([(s, k) for k in sorted(ids)])
                gains.append(
                    10000 + 20 * (kind != "link") + a.extra - abs(a.value - b.value)
                )
    chosen = packing(slots, np.ones(len(gains)), 8, gains)
    require(len(chosen) > 0, "No paired tasks")
    blocks = []
    for pair, z in enumerate(chosen, 1):
        for r, ui in zip(candidates[z], rng.permutation(["shared", "single"])):
            a, b = r.a, r.b
            af, bf = r.af, r.bf
            if rng.integers(2):
                a, b, af, bf = b, a, bf, af
            opts = [(a, af), (b, bf)]
            for page in [opts] if ui == "shared" else [opts[:1], opts[1:]]:
                blocks.append(
                    [
                        dict(
                            pair=pair,
                            ui=ui,
                            kind=r.kind,
                            seq=r.seq,
                            target=r.target,
                            rank=k,
                            other=i,
                            focus=f,
                        )
                        for k, (i, f) in enumerate(page, 1)
                    ]
                )
    order = rng.permutation(len(blocks))
    for _ in range(500):
        if all(
            blocks[i][0]["pair"] != blocks[j][0]["pair"]
            for i, j in zip(order, order[1:])
        ):
            break
        order = rng.permutation(len(blocks))
    return pd.DataFrame(
        [dict(item=k, **row) for k, i in enumerate(order, 1) for row in blocks[i]]
    )


def read_trial(base):
    return read_locked(base / "trial", PUBLIC / "trial")


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    base = p.parse_args().base
    jobs, counts = assign(base, frozen(base))
    d = design(jobs)
    print(counts.to_string(index=False))
    print(d.groupby(["ui", "kind"]).size())
    seal(dict(jobs=jobs, counts=counts, trial=d), base / "trial")
