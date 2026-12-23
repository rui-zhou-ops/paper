"""Four-condition blocked factorial experiment. Selection never sees the references."""

from itertools import product
from holdout_model import PUBLIC, PAIR, pd, np, require
from proximal_freeze import read_locked
from proximal_history import raw

ARMS = ("score_full", "joint_full", "score_stop", "joint_stop")
TARGET = {"vehicle", "shift", "other", "uncertain"}
LABEL = {"same", "different", "other", "uncertain", "same_shift", "different_shift"}


def trial(base):
    return read_locked(base / "trial", PUBLIC / "trial")["trial"]


def pool(t, pred):
    x = raw(t).merge(pred["probs"][PAIR + ["joint"]], on=PAIR, validate="one_to_one")
    require("audit" not in x, "Scoring leakage")
    auto = pred["choices"].query("method=='net'")
    exclude = set(zip(auto.seq, auto.new))
    ends = t["spans"].set_index(["seq", "track"])["last"]
    for (s, k), d in x.groupby(["seq", "new"]):
        if (s, k) in exclude or not 2 <= len(d) <= 5 or not d.eligible.all():
            continue
        a, b = [
            d.sort_values([m, "old"], ascending=[False, True])
            for m in ["score", "joint"]
        ]
        last = {j: ends[s, j] for j in a.old}
        gap = sum(h < last[b.old.iloc[0]] for h in last.values())
        yield dict(
            seq=s,
            target=k,
            keys={(s, j) for j in [k, *a.old]},
            score=a.old.tolist(),
            joint=b.old.tolist(),
            changed=int(a.old.iloc[0] != b.old.iloc[0]),
            p=d.joint.max(),
            size=d.new_size.iloc[0],
            last=last,
            width=len(d),
            gain=d.joint.max() * gap,
        )


def blocks(candidates):
    chosen = []
    used = set()
    history = {}
    for prefer in [1, 0, 0, 1, 0, 1, 0, 0]:
        available = [v for v in candidates if v["keys"].isdisjoint(used)]
        best = None
        for a in available:

            def distance(g):
                return (
                    0.65 * (g["seq"] != a["seq"])
                    + 0.75 * (g["changed"] != a["changed"])
                    + abs(g["p"] - a["p"])
                    + 0.16 * abs(g["size"] - a["size"])
                    + 0.12 * history.get(g["seq"], 0)
                    - 0.2 * g["gain"]
                )

            match = [a]
            seen = a["keys"].copy()
            for v in sorted(
                (g for g in available if g["width"] == a["width"]), key=distance
            ):
                if seen.isdisjoint(v["keys"]):
                    match.append(v)
                    seen.update(v["keys"])
                    if len(match) == 4:
                        break
            if len(match) < 4:
                continue
            cost = (
                int(a["width"] > 4),
                sum(g["changed"] != prefer for g in match),
                sum(distance(g) for g in match),
            )
            if best is None or cost < best[0]:
                best = (cost, match, seen)
        if best is None:
            break
        _, group, keys = best
        chosen.append(group)
        used.update(keys)
        for v in group:
            history[v["seq"]] = history.get(v["seq"], 0) + 1
    return chosen


def select(t, pred):
    available = list(pool(t, pred))
    groups = blocks(available)
    rng = np.random.default_rng(2401)
    events = []
    for i in rng.permutation(len(groups)):
        events.extend(groups[i][j] for j in rng.permutation(4))
    order = rng.permutation(len(events))
    cards = [rng.permutation(sorted(g["score"])).tolist() for g in events]
    # Assignment is independent of page order and QA card positions.
    trial_rng = np.random.default_rng(2424)
    arms = [arm for _ in groups for arm in trial_rng.permutation(ARMS)]
    rows = []
    keys = set()
    for j, (g, arm) in enumerate(zip(events, arms, strict=True)):
        require(g["keys"].isdisjoint(keys), "Non-independent tasks")
        keys.update(g["keys"])
        for pos, k in enumerate(g[arm.split("_")[0]]):
            rows.append(
                dict(
                    group=j + 1,
                    block=j // 4 + 1,
                    arm=arm,
                    seq=g["seq"],
                    target=g["target"],
                    other=k,
                    position=pos + 1,
                    qa=int(order[j]) + 1,
                    card=cards[j].index(k) + 1,
                    last=g["last"][k],
                    changed=g["changed"],
                )
            )
    cols = "group block arm seq target other position qa card last changed".split()
    return pd.DataFrame(rows, columns=cols), len(available)


def decision(t, r, initial):
    a, y = r["target"], r["labels"]
    require(a in TARGET and len(y) == len(t), "Invalid disposition")
    if a in ("other", "uncertain"):
        require(all(j is None for j in y), "Invalid response")
        return None, a == "uncertain"
    require(all(j is None or j in LABEL for j in y), "Unexpected label")
    ends = t["last"].tolist()
    hits = [j for j, v in enumerate(y) if v in ("same", "same_shift")]
    last = max((ends[j] for j in hits), default=-1)
    first = [j for j in hits if ends[j] == last]
    missed = [j for j, v in enumerate(y) if v is None]
    if missed:
        require(
            initial
            and t.arm.iloc[0].endswith("_stop")
            and not r["all"]
            and a == "vehicle"
            and hits
            and "uncertain" not in y
            and "same_shift" not in y
            and all(ends[j] < last for j in missed),
            "Invalid stopping",
        )
    blocked = len(first) > 1 or any(
        ends[j] >= last and v == "uncertain" for j, v in enumerate(y)
    )
    return (first[0] if first and not blocked else None), blocked


def disagree(a, b):
    return a["target"] != b["target"] or any(
        x is not None and y is not None and x != y
        for x, y in zip(a["labels"], b["labels"], strict=True)
    )


def outstanding(t, r):
    _, blocked = decision(t, r, False)
    return (
        blocked
        or r["target"] == "shift"
        or any(y in ("same_shift", "different_shift", "uncertain") for y in r["labels"])
    )


def effects(t):
    # Conditional on one factor, the other swaps independently in each pair, twice per block.
    a = t.pivot(index="block", columns="arm", values="ms")[list(ARMS)]
    require(0 < len(a) <= 8 and a.notna().all(axis=None), "Incomplete factorial")
    rows = []
    for factor, pairs in [
        ("ranking", [(1, 0), (3, 2)]),
        ("stopping", [(2, 0), (3, 1)]),
        ("rank_full", [(1, 0)]),
        ("rank_stop", [(3, 2)]),
        ("stop_score", [(2, 0)]),
        ("stop_joint", [(3, 1)]),
        ("combined", [(3, 0)]),
    ]:
        d = np.concatenate(
            [(a.iloc[:, i] - a.iloc[:, j]).to_numpy(dtype=np.int64) for i, j in pairs]
        )
        paths = 2 ** len(d)
        signs = 1 - 2 * ((np.arange(paths)[:, None] >> np.arange(len(d))) & 1)
        tail = (abs(signs @ d) >= abs(d.sum())).sum()
        rows.append(
            dict(
                factor=factor,
                pairs=len(d),
                delta_s=d.mean() / 1000,
                median_s=np.median(d) / 1000,
                faster=(d < 0).sum(),
                tail=tail,
                paths=paths,
                p=tail / paths,
                holm=np.nan,
            )
        )
    ix = sorted([0, 1], key=lambda i: rows[i]["p"])
    rows[ix[0]]["holm"] = min(1, 2 * rows[ix[0]]["p"])
    rows[ix[1]]["holm"] = max(rows[ix[0]]["holm"], rows[ix[1]]["p"])
    return pd.DataFrame(rows)
