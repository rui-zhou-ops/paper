"""Exploratory paired controls. ByteTrack is evidence from the same detections, never ground truth."""

from pathlib import Path
import argparse
from collections import defaultdict

from road_eval import inputs, count, PAIR, EVENT, write, require, roster, pd, np
from road_rules import Camera, geometry, SOLID, segment
from context import load, frames, signals, describe


def paired(d, pools, auto, variant, gate):
    if variant == "all_events":
        v = d.copy()
    else:
        assigned = auto.loc[auto.method.eq(variant), EVENT]
        v = d[~d.set_index(EVENT).index.isin(assigned.set_index(EVENT).index)].copy()
    v = v.merge(
        pools[PAIR].assign(first_choice=True),
        on=PAIR,
        how="left",
        validate="one_to_one",
    )
    v = v.loc[v.first_choice.isna()].copy()
    blocked = v[gate].lt(0)
    v["slots"] = blocked.groupby([v[c] for c in EVENT]).transform("sum")
    v["position"] = v.sort_values([*EVENT, "score", "old"]).groupby(EVENT).cumcount()
    low = v.position.lt(v.slots)
    require(low.sum() == blocked.sum(), "Unmatched counts")
    rows = []
    for method, keep in {
        "map": blocked,
        "low": low,
        "map_only": blocked & ~low,
        "low_only": low & ~blocked,
    }.items():
        sub = v[keep]
        rows.append(
            dict(
                base=variant,
                gate=gate,
                mode=method,
                extra=len(v),
                held=int(keep.sum()),
                affected=sub.groupby(EVENT).ngroups,
                **count(sub.audit),
            )
        )
    return rows


def secondary(root, r, v):
    path = root / f"node{r.node}/front" / r.seq
    byte = load(path / "byte.txt")
    aux = signals(frames(load(path / "sort.txt")), frames(byte), {})
    seen = defaultdict(set)
    for f, k, *_ in byte:
        seen[int(k)].add(int(f))

    def owner(a):
        idx, b = describe(a)
        if len(a) >= 3 and b["support"] >= 2 / 3:
            return int(idx)

    rows = []
    for item in v.itertuples():
        tr = aux[item.old]
        tr = tr[tr[:, 0] < item.start][-5:]
        i = owner(tr)
        j = owner(aux[item.new][:5])
        code = "unresolved"
        if i is not None and j is not None:
            if i == j:
                code = "same_track"
            else:
                common = seen[i] & seen[j]
                n = sum(tr[-1, 0] - 4 <= t <= item.start + 4 for t in common)
                code = "coexisting" if n >= 3 else "different_track"
        rows.append(dict(seq=r.seq, park=item.park, audit=item.audit, auxiliary=code))
    return rows


def interior(item, lines):
    if item is None:
        return False
    a, b, scale, _ = item
    signs = []
    for line in lines:
        val = segment(a, b, line)
        if val is None:
            continue
        _, p, q = val
        if abs(p) > 0.18 * scale:
            vector = np.array(line[2:4]) - line[:2]
            signs.append(
                (
                    np.sign(p),
                    p * q < 0 and abs(q) > 0.18 * scale,
                    vector / np.linalg.norm(vector),
                )
            )
    return any(
        s != t and hit and u @ v > 0.97 for s, hit, u in signs for t, _, v in signs
    )


def run(root, archive, choices, camera):
    refs, auto, pools = inputs(root, archive)
    v = pd.read_csv(choices / "roads.csv", float_precision="round_trip")
    d = v[v["shift"] == "centre"].merge(refs, on=PAIR, validate="one_to_one")
    require(len(d) == len(refs), "Missing candidates")
    parking = []
    narrow = []
    matched = []
    for r in roster().itertuples():
        data = d[d.seq == r.seq]
        park = data[data.zone]
        if len(park):
            parking.extend(secondary(root, r, park))
        iv = data[data.solid.lt(0)]
        if len(iv):
            reg = Camera(camera, r)
            pos = geometry(root / f"node{r.node}/front", reg, r, iv)
            blocked = [interior(p, SOLID[r.seq]) for p in pos]
            narrow.append(
                dict(
                    seq=r.seq,
                    solid=len(iv),
                    between_two=sum(blocked),
                    **count(iv[blocked].audit),
                )
            )
    for group, sub in [
        ("total", d),
        ("without_M0702", d[d.seq != "M0702"]),
        ("node16", d[d.fusion_p.notna()]),
    ]:
        for variant in ("all_events", "fixed2", "score"):
            for gate in ("roads", "all"):
                matched.extend(
                    dict(group=group, **item)
                    for item in paired(sub, pools, auto, variant, gate)
                )
    p = pd.DataFrame(parking)
    table = p.groupby("park").size().rename("n").reset_index()
    for f in ("audit", "auxiliary"):
        table = table.merge(pd.crosstab(p.park, p[f]).reset_index(), on="park")
    return dict(
        posthoc_budget=pd.DataFrame(matched),
        posthoc_parking=table,
        posthoc_two_sides=pd.DataFrame(narrow),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "toolkit-zip", "choices", "camera", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    a = p.parse_args()
    write(run(a.root, a.toolkit_zip, a.choices, a.camera), a.out)
