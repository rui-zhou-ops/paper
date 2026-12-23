"""Additional evidence, never a replacement for strict labels or independent ground truth."""

from collections import defaultdict
from functools import lru_cache
from context import load, frames
from multiframe_source import Checked
from reliability_reference import extend, judge, unanimous, supplemental
from reliability_box import boxes
from unify_eval import (
    reference,
    match_frame,
    load_tracks,
    tracks,
    overlap,
    require,
    np,
    pd,
)


def unique(box, targets, threshold):
    if not targets:
        return None
    keys = list(targets)
    high = np.flatnonzero(overlap(box, np.stack(list(targets.values()))) >= threshold)
    return keys[high[0]] if len(high) == 1 else None


class Evidence:
    def __init__(self, base, z, r):
        self.seq = r.seq
        path = base / "front" / r.seq
        self.by, _ = tracks(path)
        raw = load_tracks(path / "sort.txt")
        gt = reference(z, r)
        self.gt = {f: dict(zip(gt[f], boxes(gt, f))) for f in gt}
        self.owners = {
            (f, k): g
            for f in raw.keys() & gt.keys()
            for g, k in match_frame(gt[f], raw[f], iou_threshold=0.5).items()
        }
        stream = path / "byte.txt"
        self.aux = (
            {
                f: {int(x[1]): x[2:6] for x in rows}
                for f, rows in frames(load(stream)).items()
            }
            if stream.stat().st_size
            else {}
        )
        self.cache = {}

    def votes(self, k, f):
        if (k, f) in self.cache:
            return self.cache[k, f]
        box = self.by[k][f]
        refs = self.gt.get(f, {})
        i = unique(box, refs, 0.30)
        byte = self.aux.get(f, {})
        j = unique(box, byte, 0.30)
        hit = unique(byte[j], refs, 0.50) if j is not None else None
        uid = self.owners.get((f, k))
        conflict = len({x for x in [uid, i, hit] if x is not None}) > 1
        peak = overlap(box, np.stack(list(refs.values()))).max() if refs else 0.0
        self.cache[k, f] = (
            i if i is not None and i == hit else None,
            j,
            peak,
            conflict,
        )
        return self.cache[k, f]

    def certify(self, k, times, blocked=()):
        # No extrapolation from a single box. Only frames outside the entire original
        # fragment qualify as new votes. Guard both the other endpoint and mixed IDs.
        if len(times) < 2:
            return None, "single"
        votes = [self.votes(k, f) for f in times]
        strong = [(i, j, p) for i, j, p, _ in votes if i is not None]
        all_ids = {self.owners[f, k] for f in times if (f, k) in self.owners} | {
            a[0] for a in strong
        }
        if any(v[3] for v in votes) or len(all_ids) > 1:
            return None, "conflict"
        key = unanimous([(i, j) for i, j, p in strong], 2)
        if key is None:
            return None, "weak"
        gt, aux = key
        if len(times) <= 4:
            if not all(v[0] == gt and v[1] == aux and v[2] >= 0.50 for v in votes):
                return None, "weak"
            valid = False
            for end, step in ((min(times), -1), (max(times), 1)):
                extra = [end + step * u for u in (1, 2, 3)]
                if set(extra).intersection(blocked):
                    continue
                hits = []
                for f in extra:
                    box = self.aux.get(f, {}).get(aux)
                    hits.append(
                        unique(box, self.gt.get(f, {}), 0.50)
                        if box is not None
                        else None
                    )
                if any(x is not None and x != gt for x in hits):
                    return None, "conflict"
                valid |= all(x == gt for x in hits)
            if valid:
                return gt, "outside"
        elif len(strong) >= 5 and sum(p < 0.50 for i, j, p in strong) >= 2:
            return gt, "offset"
        return None, "weak"

    def endpoint(self, k, head, other):
        strict, longer, _, bad = extend(self.by, self.owners, k, head)
        if bad:
            return None, "conflict"
        if longer is not None:
            return longer, "original" if strict is not None else "window"
        times = sorted(self.by[k], reverse=not head)[:15]
        return self.certify(k, times, self.by[other])

    def hidden(self, k, head):
        # Natural long fragments with two observations revealed; disjoint late window.
        times = sorted(self.by[k], reverse=not head)
        if len(times) < 8:
            return None
        truth = unanimous(
            [self.owners[f, k] for f in times[5:15] if (f, k) in self.owners], 3
        )
        if truth is None:
            return None
        chosen, why = self.certify(k, times[:2], times[5:])
        return dict(
            seq=self.seq,
            side="head" if head else "tail",
            eligible=1,
            supported=int(chosen is not None),
            disagree=int(chosen is not None and chosen != truth),
        )


def enhance(base, t, ref, dup, *, open_checked=Checked):
    orig = supplemental(base, t, ref, dup, open_checked=open_checked)
    old = orig.set_index(["role", "seq", "i", "j"])
    out = []
    checks = []
    with open_checked(base) as z:
        for r in t["roster"].itertuples():
            s = r.seq
            scene = Evidence(base, z, r)
            seen = set()
            for d in ref[ref.seq.eq(s)].itertuples():
                new, prev = d.new, d.old
                layer = min(len(scene.by[prev]), len(scene.by[new]))
                group = (
                    "one"
                    if layer == 1
                    else (
                        "two" if layer == 2 else ("three_four" if layer < 5 else "long")
                    )
                )
                v = dict(
                    seq=s, role="link", i=new, j=prev, length=group, original=d.audit
                )
                if d.audit == "returns":
                    out.append(
                        dict(
                            **v, window="returns", enhanced="returns", source="returns"
                        )
                    )
                    continue
                for k, head in ((prev, False), (new, True)):
                    if (k, head) not in seen:
                        seen.add((k, head))
                        h = scene.hidden(k, head)
                        if h is not None:
                            checks.append(h)
                w = old.loc[("link", s, new, prev)]
                base_label = d.audit if d.audit != "unknown" else w.extra
                result = base_label
                why = "original" if d.audit != "unknown" else "window"
                if result == "unknown":
                    a, x = scene.endpoint(prev, False, new)
                    b, y = scene.endpoint(new, True, prev)
                    result = judge(a, b)
                    if result == "unknown":
                        why = "conflict" if "conflict" in (x, y) else "unresolved"
                    else:
                        why = "+".join(sorted(set([x, y]) & {"outside", "offset"}))
                        require(why != "", "Unexplained support")
                out.append(dict(**v, window=base_label, enhanced=result, source=why))
    for v in orig[orig.role.eq("overlap")].itertuples():
        w = v.original if v.original != "unknown" else v.extra
        out.append(
            dict(
                seq=v.seq,
                role=v.role,
                i=v.i,
                j=v.j,
                length="overlap",
                original=v.original,
                window=w,
                enhanced=w,
                source="overlap",
            )
        )
    a = pd.DataFrame(out)
    require(
        len(a) == len(ref) + len(dup)
        and not a.duplicated(["seq", "role", "i", "j"]).any(),
        "Wrong evidence population",
    )
    require(
        a.loc[a.original.ne("unknown"), "original"].equals(
            a.loc[a.original.ne("unknown"), "enhanced"]
        ),
        "Strict changed",
    )
    return a, pd.DataFrame(checks)


def summaries(a, checks):
    rows = []
    for s, g in [("total", a), *a.groupby("seq")]:
        link = g[g.role == "link"]
        for k, q in [("links", link), *g.groupby("length")]:
            more = q.window.eq("unknown") & q.enhanced.ne("unknown")
            rows.append(
                dict(
                    seq=s,
                    length=k,
                    n=len(q),
                    strict=q.original.isin(["correct", "wrong"]).sum(),
                    window=q.window.isin(["correct", "wrong"]).sum(),
                    added_same=(more & q.enhanced.eq("correct")).sum(),
                    added_different=(more & q.enhanced.eq("wrong")).sum(),
                    outside=q.source.str.contains("outside").sum(),
                    offset=q.source.str.contains("offset").sum(),
                    conflict=q.source.eq("conflict").sum(),
                    remaining=q.enhanced.eq("unknown").sum(),
                    returns=q.enhanced.eq("returns").sum(),
                )
            )
    return dict(
        enhancement=pd.DataFrame(rows),
        masked=checks.groupby(["seq", "side"], as_index=False).sum(numeric_only=True),
    )
