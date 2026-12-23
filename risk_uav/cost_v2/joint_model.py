"""Fixed odds corrections to conditional identity; do not promote visibility."""

from collections import defaultdict
from context import load, frames, signals, describe
from joint_map import measure
from joint_front import VIDEOS
from paths_opt import prepare, choose, packing
from attributes_freeze import pd, np, require, PAIR, EVENT

MODES = (
    "joint",
    "no_road",
    "no_aux",
    "no_parking",
    "no_lane",
    "no_flow",
    "no_appearance",
)
VOLUMES = ("vol_joint", "vol_no_road", "vol_no_aux")


def continuity(folder, attr, videos=VIDEOS):
    out = pd.Series(0, index=attr.index, dtype=int)
    for s in videos:
        path = folder / "front" / s
        byte = load(path / "byte.txt")
        data = signals(frames(load(path / "sort.txt")), frames(byte), {})
        seen = defaultdict(set)
        for t, k, *_ in byte:
            seen[int(k)].add(int(t))

        def owner(a):
            idx, d = describe(a)
            return int(idx) if len(a) >= 3 and d["support"] >= 2 / 3 else None

        for r in attr[attr.seq == s].itertuples():
            tr = data[r.old]
            tr = tr[tr[:, 0] < r.start][-5:]
            i, j = owner(tr), owner(data[r.new][:5])
            if i is None or j is None:
                continue
            if i == j:
                out.loc[r.Index] = 1
            elif sum(tr[-1, 0] - 4 <= u <= r.start + 4 for u in seen[i] & seen[j]) >= 3:
                out.loc[r.Index] = -1
    return out


def odds(x, mode):
    road = mode != "no_road"
    flow = x.reverse & road & (mode != "no_flow")
    lane = (x.solid | x["median"] | x.lateral) & road & (mode != "no_lane")
    park = x.parking if road and mode != "no_parking" else x.parking * 0
    aux = x.aux if mode != "no_aux" else x.aux * 0
    app = x.conflict & (mode != "no_appearance")
    negative = flow | lane | park.lt(0) | app
    # Correlated road cues count once. A conflict overrides any positive evidence.
    return np.select(
        [aux.lt(0), negative, park.gt(0) & aux.gt(0), aux.gt(0), park.gt(0)],
        [1 / 16, 1 / 4, 4.0, 2.0, 1.5],
        default=1.0,
    )


def posterior(p, ratio):
    return p * ratio / (1 - p + p * ratio)


def extend(base, folder, t, graphs, x):
    cues, quality = measure(base, folder, x)
    x = pd.concat([x, cues], axis=1)
    x["aux"] = continuity(folder, x)
    x["road_conflict"] = x[["solid", "median", "reverse", "lateral"]].any(
        axis=1
    ) | x.parking.lt(0)
    x["oldroad"] = x[["solid", "median", "reverse"]].any(axis=1) | x.parking.lt(0)
    x["legacy_road_rank"] = np.where(
        x.oldroad,
        x.fusion_p * 0.25,
        np.where(x.parking.gt(0), 0.75 + x.fusion_p * 0.25, x.fusion_p),
    )
    for m in MODES:
        g = graphs["base16" if m == "no_appearance" else "fusion"]
        require(g[PAIR].equals(x[PAIR]), "Inconsistent scoring order")
        obs = (g.p + g.bad).where(g.live, 0)
        ident = (g.p / obs.where(obs > 0)).fillna(0)
        adjusted = posterior(ident, odds(x, m))
        if m == "joint":
            x["observable"] = obs
            x["id_before"] = ident
            x["id_after"] = adjusted
        d = prepare(
            x[PAIR].assign(p=obs * adjusted, bad=obs * (1 - adjusted)), t["spans"]
        )
        graphs[m] = d
        x[m + "_p"] = d.p
        x[m + "_g"] = d.g
    decisions = []
    for m in (*MODES, *VOLUMES):
        for s, v in graphs[m.removeprefix("vol_")].groupby("seq"):
            if m in VOLUMES:
                v = v[v.live]
                cap = int(
                    (
                        (t["automatic"].seq == s) & (t["automatic"].method == "score")
                    ).sum()
                )
                slots = [(("from", r.old), ("to", r.new)) for r in v.itertuples()]
                z = v.iloc[
                    packing(slots, np.ones(len(v)), cap, len(v) + 1 - v.g.to_numpy())
                ]
            else:
                z = choose(v, "path")
            decisions.append(z[PAIR].assign(method=m))
    t["automatic"] = pd.concat([t["automatic"], *decisions], ignore_index=True)
    t["registration"] = quality
    x = x.merge(t["scores"], on=PAIR, validate="one_to_one")
    x["original"] = x.set_index(PAIR).index.isin(t["pool"].set_index(PAIR).index)
    x["first"] = ~x.sort_values(
        [*EVENT, "joint_p", "old"], ascending=[True] * 3 + [False, True]
    ).duplicated(EVENT)
    x["manual"] = ~x.set_index(EVENT).index.isin(
        t["automatic"].query("method=='joint'").set_index(EVENT).index
    )
    # Only collapse secondary comparisons, never delete them. Keep both first choices.
    extra = x.manual & ~x.original & ~x["first"]
    x["foldable"] = (
        extra & (x.road_conflict | x.conflict | x.aux.lt(0)) & x.id_after.le(0.20)
    )
    x["low"] = False
    for _, v in x[extra].groupby(EVENT):
        x.loc[v.sort_values(["score", "old"]).index[: int(v.foldable.sum())], "low"] = (
            True
        )
    t["attributes"] = x
    return x
