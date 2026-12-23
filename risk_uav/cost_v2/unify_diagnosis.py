"""Post-score diagnostics, including re-matching the full frame after local merges."""

from argparse import ArgumentParser
from collections import defaultdict, Counter
from pathlib import Path
from zipfile import ZipFile
from unify_eval import (
    frozen,
    reference,
    check,
    write,
    match_frame,
    load_tracks,
    PAIR,
    pd,
    np,
    require,
    tracks,
    fuse,
)
from unify_overlap import schedule


def risk(t):
    x = t["attributes"].merge(
        t["graph"][PAIR + ["live", "g"]], on=PAIR, validate="one_to_one"
    )
    out = []
    for s, v in x.groupby("seq"):
        v = v[v.live]
        w = t["overlap"]
        w = w[(w.seq == s) & w.suspect]
        touched = set(w.a) | set(w.b)
        for name, key in [
            ("path", "g"),
            ("fusion", "fusion_g"),
            ("no_road", "unify_g"),
            ("unify", "unify_g"),
        ]:
            scores = (
                v[key]
                if name != "unify"
                else v.loc[~v.old.isin(touched) & ~v.new.isin(touched), key]
            )
            out.append(
                dict(
                    seq=s,
                    method=name,
                    available=len(scores),
                    minimum=scores.min(),
                    within_20=scores.le(0.2).sum(),
                    within_10=scores.le(0.10).sum(),
                )
            )
    return pd.DataFrame(out)


def changed(raw, gt, edits):
    """Matched counts in touched frames, including all unaffected tracks."""
    totals = Counter()
    for t, pairs in edits.items():
        initial = match_frame(gt.get(t, {}), raw[t], iou_threshold=0.50)
        updated = raw[t].copy()
        for i, j, b in pairs:
            del updated[j]
            x, y, w, h = b
            updated[i] = (x, y, x + w, y + h)
        final = match_frame(gt.get(t, {}), updated, iou_threshold=0.50)
        totals.update(
            dict(
                frames=1,
                removed=len(pairs),
                original=len(initial),
                after=len(final),
                lost_ids=len(initial.keys() - final.keys()),
                gained_ids=len(final.keys() - initial.keys()),
                lost_matches=max(0, len(initial) - len(final)),
                added_matches=max(0, len(final) - len(initial)),
            )
        )
    return totals


def scenes(base, archive, t):
    check(archive)
    output = []
    with ZipFile(archive) as z:
        for r in t["roster"].itertuples():
            s = r.seq
            gt = reference(z, r)
            path = base / "front" / s
            raw = load_tracks(path / "sort.txt")
            by, _ = tracks(path)
            q = t["overlap"]
            q = q[q.seq.eq(s)]
            for name, m in [("first_batch", q[q.batch]), ("strong_only", q[q.strong])]:
                if m.empty:
                    continue
                q0 = schedule(m)
                g = q0[q0.batch]
                require(
                    len(g) * 2 == len(set(g.a) | set(g.b)), "Intersecting decisions"
                )
                modifications = defaultdict(lambda: defaultdict(list))
                for i, j in zip(g.a, g.b):
                    for strategy, path0 in fuse(by, [i, j]).items():
                        for tick in by[i].keys() & by[j].keys():
                            modifications[strategy][tick].append((i, j, path0[tick][1]))
                for strategy, edits in modifications.items():
                    output.append(
                        dict(
                            group=name,
                            method=strategy,
                            seq=s,
                            pairs=len(g),
                            **changed(raw, gt, edits)
                        )
                    )
    d = pd.DataFrame(output)
    totals = (
        d.groupby(["group", "method"])
        .sum(numeric_only=True)
        .reset_index()
        .assign(seq="total")
    )
    result = pd.concat([totals, d], ignore_index=True)
    require(
        (result.original - result.after == result.lost_ids - result.gained_ids).all(),
        "Count mismatch",
    )
    return result


def run(base, archive):
    t = frozen(base)
    return dict(posthoc_risk=risk(t), posthoc_scenes=scenes(base, archive, t))


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "archive", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    write(run(a.base, a.archive), a.out)
