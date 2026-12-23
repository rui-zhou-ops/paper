"""Supplement sparse endpoint evidence without rewriting any strict judgment."""

from collections import Counter
from unify_eval import match_frame, reference, load_tracks, exclusive
from unify_overlap import np, pd, overlap, tracks, require
from reliability_box import boxes
from reliability_source import Checked


def unanimous(v, n):
    return v[0] if len(v) >= n and len(set(v)) == 1 else None


def judge(a, b):
    if a is None or b is None:
        return "unknown"
    return "correct" if a == b else "wrong"


def extend(by, owners, k, head):
    times = sorted(by[k], reverse=not head)[:15]
    old = [owners[t, k] for t in times[:5] if (t, k) in owners]
    new = [owners[t, k] for t in times[5:] if (t, k) in owners]
    strict = unanimous(old, 3)
    longer = unanimous(old + new, 3 if strict is not None else 5)
    return strict, longer, unanimous(new, 3), len(set(old + new)) > 1


def contemporaneous(by, gt, i, j, a, b):
    together = []
    distinct = []
    for t in sorted(by[i].keys() & by[j].keys()):
        scores = overlap(
            np.stack([by[i][t], by[j][t]])[:, None, :], boxes(gt, t)[None, :, :]
        )
        ids = list(gt.get(t, {}))
        x, y = [[ids[k] for k in np.flatnonzero(row >= 0.5)] for row in scores]
        if len(x) == len(y) == 1:
            if x == y:
                together.append(x[0])
            else:
                distinct.append((x[0], y[0]))
    mixed = bool(
        (together and distinct) or len(set(together)) > 1 or len(set(distinct)) > 1
    )
    if mixed:
        return "unknown", "unknown", True
    common = unanimous(together, 3)
    pair = unanimous(distinct, 3)
    if common is not None:
        anchors = [k for k in (a, b) if k is not None]
        agree = bool(anchors) and all(k == common for k in anchors)
        return "correct" if agree else "unknown", "correct", bool(anchors) and not agree
    if pair is not None:
        agree = all(k is None or k == y for k, y in zip((a, b), pair))
        return "wrong" if agree else "unknown", "wrong", not agree
    return "unknown", "unknown", False


def supplemental(base, t, ref, dup, *, open_checked=Checked):
    pairs = []
    with open_checked(base) as z:
        for r in t["roster"].itertuples():
            s = r.seq
            folder = base / "front" / s
            raw = load_tracks(folder / "sort.txt")
            by, _ = tracks(folder)
            gt = reference(z, r)
            owners = {
                (f, k): identity
                for f in raw.keys() & gt.keys()
                for identity, k in match_frame(gt[f], raw[f], iou_threshold=0.5).items()
            }
            for d in ref[ref.seq.eq(s)].itertuples():
                if d.audit == "returns":
                    continue
                a, x, c, fa = extend(by, owners, d.old, False)
                b, y, e, fb = extend(by, owners, d.new, True)
                require(judge(a, b) == d.audit, "Strict label mismatch")
                pairs.append(
                    dict(
                        seq=s,
                        role="link",
                        i=d.new,
                        j=d.old,
                        original=d.audit,
                        extra=judge(x, y),
                        secondary=judge(c, e),
                        conflict=fa or fb,
                    )
                )
            for d in dup[dup.seq.eq(s)].itertuples():
                a = exclusive(by, d.a, d.b, owners)
                b = exclusive(by, d.b, d.a, owners)
                result, check, conflict = contemporaneous(by, gt, d.a, d.b, a, b)
                require(judge(a, b) == d.audit, "Duplicate mismatch")
                pairs.append(
                    dict(
                        seq=s,
                        role="overlap",
                        i=d.a,
                        j=d.b,
                        original=d.audit,
                        extra=result,
                        secondary=check,
                        conflict=conflict,
                    )
                )
    return pd.DataFrame(pairs)


def coverage(v):
    result = []
    for role, d in v.groupby("role"):
        for s, x in [("total", d), *d.groupby("seq")]:
            known = x.original.ne("unknown")
            new = ~known & x.extra.ne("unknown")
            test = known & x.secondary.ne("unknown")
            result.append(
                dict(
                    role=role,
                    seq=s,
                    n=len(x),
                    original=known.sum(),
                    added_same=(new & x.extra.eq("correct")).sum(),
                    added_different=(new & x.extra.eq("wrong")).sum(),
                    after=(known | new).sum(),
                    unresolved=(~known & ~new).sum(),
                    conflicts=x.conflict.sum(),
                    testable=test.sum(),
                    secondary_disagree=(test & x.secondary.ne(x.original)).sum(),
                )
            )
    return pd.DataFrame(result)
