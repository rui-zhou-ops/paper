"""Freeze node 16 suggestions, comparison sets and blinded endpoint sample."""

from pathlib import Path
import argparse

from attributes_vision import VIDEOS, TRAIN
from attributes_model import FITS, estimate
from paths_freeze import RES, legacy_tables, seal, locked as read_locked
from paths_opt import choose, packing
from strata import PAIR, EVENT, pd, np, require

PUBLIC = RES / "attributes"
MAIN = "combined"
GATES = ("valid_only", "conflict_only", MAIN)
VOLUME = (
    "vol_base16",
    "vol_fusion",
    "vol_combined",
    "vol_equal_base16",
    "vol_equal_fusion",
)
EXTRA = (*FITS, *GATES, *VOLUME)


def locked(folder):
    return read_locked(folder, PUBLIC)


def mask(attr, m):
    take = np.ones(len(attr), bool)
    if m in ("valid_only", MAIN, "vol_combined"):
        take &= ~(attr.old_weak | attr.new_weak).to_numpy()
    if m in ("conflict_only", MAIN, "vol_combined"):
        take &= ~attr.conflict.to_numpy()
    return take


def choices(graphs, attr, old):
    out = []
    matched = {}
    for m in EXTRA:
        fit = m.removeprefix("vol_").removeprefix("equal_")
        g = graphs[fit if fit in FITS else "fusion"]
        d = g[mask(attr, m)]
        for s, v in d.groupby("seq"):
            if m in VOLUME:
                v = v[v.live]
                cap = int(((old.seq == s) & (old.method == "score")).sum())
                if m.startswith("vol_equal_"):
                    cap = matched.get(s, 0)
                slots = [(("from", r.old), ("to", r.new)) for r in v.itertuples()]
                z = v.iloc[
                    packing(slots, np.ones(len(v)), cap, len(v) + 1 - v.g.to_numpy())
                ]
                if m == "vol_combined":
                    matched[s] = len(z)
            else:
                z = choose(v, "path")
            out.append(z[PAIR].assign(method=m))
    return pd.concat(out, ignore_index=True)


def sample(attr, ends):
    # One randomly chosen endpoint side per distinct fragment, then sample by
    # video and weak/pass status. No identity reference or answers in design.
    rng = np.random.default_rng(1601)
    items = []
    for s, v in attr.groupby("seq"):
        distinct = {}
        for side, col in [("tail", "old"), ("head", "new")]:
            for k in sorted(v[col].unique()):
                distinct.setdefault(k, []).append(side)
        for k, roles in sorted(distinct.items()):
            side = str(rng.choice(roles))
            items.append(dict(seq=s, track=k, side=side, weak=ends[s, k, side].weak))
    d = pd.DataFrame(items)
    ids = []
    for _, v in d.groupby(["seq", "weak"]):
        ids.extend(rng.choice(v.index, min(4, len(v)), replace=False))
    pilot = d.loc[rng.permutation(ids)].reset_index(drop=True)
    pilot.insert(0, "item", np.arange(1, len(pilot) + 1))
    return d, pilot


def freeze(root, cache15, cache, views, out):
    tables = legacy_tables(root / "node16/front", cache15, VIDEOS)
    attr, graphs, spans, ends = estimate(root, views, cache)
    require(
        len(attr) == len(tables["graph"]) == len(attr.merge(tables["graph"], on=PAIR)),
        "Changed candidate pool",
    )
    require(spans.equals(tables["spans"]), "Changed tracks")
    auto = choices(graphs, attr, tables["automatic"])
    tables["automatic"] = pd.concat([tables["automatic"], auto], ignore_index=True)
    tables["attributes"] = attr
    tables["endpoints"], tables["pilot"] = sample(attr, ends)
    print(
        "training",
        len(TRAIN),
        "new",
        len(attr),
        "pilot",
        len(tables["pilot"]),
        flush=True,
    )
    print(tables["automatic"].method.value_counts(), flush=True)
    seal(tables, out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "cache15", "cache", "views", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    a = p.parse_args()
    freeze(a.root, a.cache15, a.cache, a.views, a.out)
