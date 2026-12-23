"""Apply the frozen co-frame decisions in memory, including abstentions in every denominator."""

from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path
from reliability_freeze import frozen, pd, np, require, MODES, PAIR, digest
from reliability_source import Checked
from unify_eval import reference, write, geometry, coeval, load_tracks, tracks, fuse
from unify_diagnosis import changed
from unify_eval import match_frame, exclusive
from reliability_reference import contemporaneous, judge


def alternatives(by, i, j, actions):
    shared = by[i].keys() & by[j].keys()
    require(set(actions.t) == shared and len(actions) == len(shared), "Missing action")
    single = {f: (k, b) for k in (i, j) for f, b in by[k].items() if f not in shared}
    out = {m: single.copy() for m in ("choose", "weight", "adaptive")}
    for r in actions.itertuples():
        require(
            r.pick in (i, j)
            and 0 <= r.weight <= 1
            and r.action in ("choose", "weight", "hold"),
            "Bad action",
        )
        f = r.t
        out["choose"][f] = (r.pick, by[r.pick][f])
        out["weight"][f] = (-1, r.weight * by[i][f] + (1 - r.weight) * by[j][f])
        out["adaptive"][f] = None if r.action == "hold" else out[r.action][f]
    return out


def risk(t):
    d = t["attributes"].merge(
        t["graph"][PAIR + ["live"]], on=PAIR, validate="one_to_one"
    )
    rows = []
    for s, v in d.groupby("seq"):
        q = t["overlap"]
        u = q[q.seq.eq(s) & q.suspect]
        blocked = set(u.a) | set(u.b)
        safe = v[v.live & ~v.old.isin(blocked) & ~v.new.isin(blocked)]
        for m in ("unify", *MODES):
            p = safe[m + "_p"]
            g = safe[m + "_g"]
            rows.append(
                dict(
                    seq=s,
                    method=m,
                    live=v.live.sum(),
                    eligible=len(safe),
                    max_p=p.max(),
                    minimum=g.min(),
                    within_20=g.le(0.20).sum(),
                    within_10=g.le(0.10).sum(),
                )
            )
    return pd.DataFrame(rows)


def evaluate(base, *, snapshots=frozen, open_checked=Checked):
    t = snapshots(base)
    local = []
    scenes = []
    identity = []
    keys = ["seq", "a", "b"]
    actions = t["actions"].groupby(keys)
    with open_checked(base) as z:
        for r in t["roster"].itertuples():
            s = r.seq
            root = base / "front" / s
            require(digest(root / "sort.txt") == r.sort_sha256, "Different tracks")
            raw = load_tracks(root / "sort.txt")
            by, _ = tracks(root)
            gt = reference(z, r)
            owners = {
                (f, k): g
                for f in raw.keys() & gt.keys()
                for g, k in match_frame(gt[f], raw[f], iou_threshold=0.50).items()
            }
            d = t["overlap"].query("seq==@s")
            batch = d[d.batch]
            require(len(set(batch.a) | set(batch.b)) == len(batch) * 2, "Shared track")
            edits = defaultdict(lambda: defaultdict(list))
            for pair in d.itertuples():
                i, j = pair.a, pair.b
                a = actions.get_group((s, i, j))
                paths = alternatives(by, i, j, a)
                left, right = exclusive(by, i, j, owners), exclusive(by, j, i, owners)
                strict = judge(left, right)
                extra = contemporaneous(by, gt, i, j, left, right)[0]
                stratum = (
                    "strict_" + strict if strict != "unknown" else "extra_" + extra
                )
                identity.append(dict(seq=s, a=i, b=j, stratum=stratum))
                rows = list(coeval(by, [i, j], gt, alternatives=paths))
                require(len(rows) == 7 * pair.shared, "Changed denominator")
                local.extend(dict(seq=s, a=i, b=j, **row) for row in rows)
                if not pair.batch:
                    continue
                for m, path in {**fuse(by, [i, j]), **paths}.items():
                    for f in sorted(a.t):
                        tick = edits[m][f]
                        if path[f] is not None:
                            tick.append((i, j, path[f][1]))
            for m, v in edits.items():
                scenes.append(
                    dict(seq=s, method=m, pairs=len(batch), **changed(raw, gt, v))
                )
    outcomes = pd.DataFrame(local)
    summaries = []
    d = t["overlap"].merge(pd.DataFrame(identity), on=keys, validate="one_to_one")
    require(
        len(d) == len(t["overlap"]) and d.shared.sum() == len(t["actions"]),
        "Incomplete pairs",
    )
    groups = [
        ("all", d),
        *((k, d[d[k]]) for k in ("suspect", "strong", "batch")),
        *d.groupby("stratum"),
    ]
    for group, v in groups:
        if v.empty:
            continue
        g = outcomes.merge(v[keys], on=keys, validate="many_to_one")
        w = geometry(g.drop(columns=keys))
        require(w.observations.eq(v.shared.sum()).all(), "Incomplete groups")
        counts = (
            g.groupby(["method", *keys])
            .agg(
                loss=("loss", "sum"),
                gain=("gain", "sum"),
                boxes=("boxes", "sum"),
                n=("observations", "sum"),
            )
            .reset_index()
        )
        stats = counts.groupby("method").agg(
            pairs=("n", "size"),
            any_loss=("loss", lambda x: x.gt(0).sum()),
            any_gain=("gain", lambda x: x.gt(0).sum()),
        )
        stats["touched"] = (counts.boxes < 2 * counts.n).groupby(counts.method).sum()
        stats["fully_merged"] = counts.boxes.eq(counts.n).groupby(counts.method).sum()
        summaries.append(w.join(stats, on="method").assign(group=group))
    scene = pd.DataFrame(scenes)
    total = (
        scene.groupby("method").sum(numeric_only=True).reset_index().assign(seq="total")
    )
    return dict(
        fusion=pd.concat(summaries, ignore_index=True),
        scene=pd.concat([total, scene], ignore_index=True),
        risk_floor=risk(t),
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    write(evaluate(a.base), a.out)
