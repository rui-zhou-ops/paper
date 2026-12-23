"""Node 25 pre-specified blocked factorial. Allocation uses predictions only."""

from itertools import product
from holdout_trial import pool, np, pd, require, read_locked
from expanded_source import PUBLIC

CELLS = tuple(product(("score", "joint"), ("full", "stop"), ("single", "batch")))


def trial(base):
    return read_locked(base / "trial", PUBLIC / "trial")["trial"]


def possible(g):
    return g["p"] >= 0.35 and all(
        min(g["last"].values()) < g["last"][g[col][0]] for col in ["score", "joint"]
    )


def matched(groups, rng):
    """Alternating enrichment, no outcome labels. Disjoint endpoints even across sessions."""
    used = set()
    order = rng.permutation(len(groups))
    shuffled = [groups[i] for i in order]
    for i in range(12):
        available = [g for g in shuffled if used.isdisjoint(g["keys"])]
        chosen = None
        for flag in [i % 2 == 0, i % 2 != 0]:
            for a in available:
                if possible(a) != flag:
                    continue
                close = [
                    v
                    for v in available
                    if v["width"] == a["width"] and possible(v) == flag
                ]
                if len(close) < 8:
                    continue

                def distance(g):
                    return (
                        0.6 * (g["seq"] != a["seq"])
                        + 0.35 * (g["changed"] != a["changed"])
                        + abs(g["p"] - a["p"])
                        + 0.16 * abs(g["size"] - a["size"])
                    )

                keys = set(a["keys"])
                block = [a]
                for g in sorted(close, key=distance):
                    if keys.isdisjoint(g["keys"]):
                        keys.update(g["keys"])
                        block.append(g)
                        if len(block) == 8:
                            chosen = block
                            break
                if chosen is not None:
                    break
            if chosen is not None:
                break
        if chosen is None:
            return
        used.update(keys)
        yield chosen


def select(t, pred):
    available = list(pool(t, pred))
    rng = np.random.default_rng(2502)
    blocks = list(matched(available, rng))
    assignment = np.random.default_rng(2503)
    rows = []
    for start in range(0, len(blocks), 4):
        session = start // 4 + 1
        batch = blocks[start : start + 4]
        n = 8 * len(batch)
        initial = rng.permutation(n) + 1
        qa = rng.permutation(n) + 1
        for j, block in enumerate(batch):
            treatments = assignment.permutation(8)
            for k, g in enumerate(block):
                rank, review, check = CELLS[treatments[k]]
                cards = rng.permutation(sorted(g["score"])).tolist()
                for pos, old in enumerate(g[rank], 1):
                    rows.append(
                        dict(
                            session=session,
                            group=int(initial[8 * j + k]),
                            block=start + j + 1,
                            arm=rank + "_" + review,
                            check=check,
                            seq=g["seq"],
                            target=g["target"],
                            other=old,
                            position=pos,
                            qa=int(qa[8 * j + k]),
                            card=cards.index(old) + 1,
                            last=g["last"][old],
                            changed=g["changed"],
                            potential=int(possible(g)),
                        )
                    )
    require(len(rows) > 0, "No complete allocation")
    return pd.DataFrame(rows).sort_values(["session", "group", "position"]).reset_index(
        drop=True
    ), len(available)


def exact(deltas):
    """Two-sided sharp-null randomization test via subset sums of integer milliseconds."""
    d = np.asarray(deltas)
    require(
        0 < len(d) <= 48 and np.issubdtype(d.dtype, np.integer), "Unexpected contrasts"
    )
    # Both signs have the same distribution after taking absolute values.
    total = int(d.sum())
    distances = [abs(int(x)) for x in d]
    limit = (sum(distances) - abs(total)) // 2
    paths = 1 << len(d)
    if total == 0:
        return paths, paths
    # Only one tail is needed by symmetry. Omit subset sums above its cutoff.
    ways = np.zeros(limit + 1, dtype=np.int64)
    ways[0] = 1
    reached = 0
    for delta in distances:
        if delta <= limit:
            m = min(reached + 1, limit + 1 - delta)
            ways[delta : delta + m] += ways[:m].copy()
            reached = min(limit, reached + delta)
    return 2 * int(ways.sum()), paths
