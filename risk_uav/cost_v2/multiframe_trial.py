"""Reference-enriched human validation after the automated benchmark lock."""

from pathlib import Path
from argparse import ArgumentParser
from itertools import combinations
from collections import defaultdict
from multiframe_freeze import frozen, read_locked, PUBLIC, np, pd, require, seal
from multiframe_reference import Checked, Evidence
from multiframe_eval import evidence

TARGETS = {"contrast": 4, "short": 4, "offset": 2, "background": 2}


def read_trial(base):
    return read_locked(base / "trial", PUBLIC / "trial")


def candidates(base, t, a):
    pool = []
    keys = {(r.seq, r.i, r.j): r for r in a[a.role == "link"].itertuples()}
    with Checked(base) as z:
        for r in t["roster"].itertuples():
            s = r.seq
            scene = Evidence(base, z, r)
            for k, g in t["review"].query("seq==@s").groupby("new"):
                if len(g) < 2:
                    continue
                times = sorted(scene.by[k])[:5]
                scores = [scene.votes(k, f)[2] for f in times]
                rough = np.sum(
                    (np.asarray(scores) >= 0.15) & (np.asarray(scores) < 0.50)
                )
                shift = rough >= 2 and np.median(scores) < 0.5
                empty = max(scores) < 0.10 and len(times) >= 2
                short = len(times) < 5
                best = {}
                for x, y in combinations(g.itertuples(), 2):
                    if x.old == y.old:
                        continue
                    d, e = keys[s, k, x.old], keys[s, k, y.old]
                    if "returns" in [d.original, e.original]:
                        continue
                    types = {d.original, e.original}
                    known = sum(v.original != "unknown" for v in [d, e])
                    extra = sum(v.enhanced != "unknown" for v in [d, e])
                    mixed = types == {"correct", "wrong"}
                    for layer, ok in [
                        ("contrast", "wrong" in types),
                        ("short", short),
                        ("offset", shift),
                        ("background", empty),
                    ]:
                        if not ok:
                            continue
                        score = (
                            known * 2
                            + extra
                            + 4 * int(mixed)
                            + x.calibrated_p
                            + y.calibrated_p
                        )
                        if layer == "short":
                            score += 10 * int(len(times) == 2) + 4 * int(
                                max(scores) >= 0.50
                            )
                        elif layer == "offset":
                            score += rough
                        elif layer == "background":
                            score += len(times)
                        if layer not in best or score > best[layer]["value"]:
                            best[layer] = dict(
                                seq=s,
                                target=int(k),
                                a=x.old,
                                b=y.old,
                                value=score,
                                layer=layer,
                                n=len(times),
                                mixed=mixed,
                            )
                pool.extend(best.values())
    return (
        pd.DataFrame(pool)
        .sort_values(["layer", "seq", "target"])
        .reset_index(drop=True)
    )


def contact(base, pool, dest):
    # Private inspection sheet, no inference or synthetic boxes. Coordinates are SORT output.
    import cv2
    from unify_eval import tracks

    d = pool[pool.layer.eq("background")]
    by = {s: tracks(base / "front" / s)[0] for s in d.seq.unique()}
    for number, first in enumerate(range(0, len(d), 60)):
        page = d.iloc[first : first + 60]
        image = np.zeros((124 * ((len(page) + 5) // 6), 6 * 188, 3), np.uint8)
        for idx, (code, r) in enumerate(page.iterrows()):
            boxes = by[r.seq][r.target]
            f = sorted(boxes)[min(2, len(boxes) - 1)]
            x, y, w, h = boxes[f]
            scale = min(5, 158 / max(w, 1), 86 / max(h, 1))
            frame = cv2.imread(str(base / "frames" / r.seq / f"img{f:06d}.jpg"))
            m = np.array(
                [
                    [scale, 0, 94 - (x + w / 2) * scale],
                    [0, scale, 51 - (y + h / 2) * scale],
                ]
            )
            part = cv2.warpAffine(frame, m, (188, 104))
            dx, dy = int(w * scale / 2) + 2, int(h * scale / 2) + 2
            cv2.rectangle(
                part, (94 - dx, 51 - dy), (94 + dx, 51 + dy), (0, 200, 255), 1
            )
            y0, x0 = (idx // 6) * 124, (idx % 6) * 188
            image[y0 : y0 + 104, x0 : x0 + 188] = part
            cv2.putText(
                image,
                str(code),
                (x0 + 4, y0 + 120),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 255, 255),
                1,
            )
        require(cv2.imwrite(str(dest / f"sheet{number}.jpg"), image), "Sheet failed")


def select(pool, screen):
    # Enumerate matched groups and solve the disjoint packing problem exactly.
    from scipy.optimize import milp, LinearConstraint, Bounds
    from scipy.sparse import csc_matrix

    choices = []
    values = []
    codes = {}
    rr, cc = [], []
    for layer, g in pool.groupby("layer"):
        # Restrict majority strata to high-information targets per video for tractability.
        if layer != "background":
            g = (
                g.sort_values("value", ascending=False, kind="stable")
                .groupby("seq")
                .head(10)
            )
        for x, y in combinations(g.itertuples(), 2):
            tracks = [(v.seq, i) for v in [x, y] for i in [v.target, v.a, v.b]]
            if len(set(tracks)) != 6:
                continue
            for slot in tracks:
                rr.append(codes.setdefault(slot, len(codes)))
                cc.append(len(choices))
            choices.append((x, y))
            bonus = (
                sum(v.Index in screen for v in (x, y)) if layer == "background" else 0
            )
            values.append(
                1e5
                + 1000 * bonus
                + 8 * (x.seq == y.seq)
                + 2 * min(x.value, y.value)
                - abs(x.n - y.n)
            )
    require(len(choices) > 0, "No feasible tasks")
    for j, (x, y) in enumerate(choices):
        rr.append(codes.setdefault(x.layer, len(codes)))
        cc.append(j)
    mat = csc_matrix((np.ones(len(rr)), (rr, cc)), shape=(len(codes), len(choices)))
    caps = np.array([TARGETS.get(k, 1) for k in codes])
    sol = milp(
        -np.asarray(values),
        integrality=1,
        bounds=Bounds(0, 1),
        constraints=LinearConstraint(mat, -np.inf, caps),
        options={"mip_rel_gap": 0},
    )
    require(sol.success and (mat @ np.rint(sol.x) <= caps).all(), "No solution")
    return [choices[j] for j in np.flatnonzero(sol.x > 0.5)]


def design(pairs):
    rng = np.random.default_rng(2001)
    require(len(pairs) == 12, "Incomplete strata")
    order = rng.permutation(len(pairs))
    first = np.concatenate(
        [rng.permutation([True] * 3 + [False] * 3) for _ in range(2)]
    )
    rows = []
    for p, j in enumerate(order):
        x, y = pairs[j]
        tasks = [x, y] if rng.integers(2) else [y, x]
        for i, task in enumerate(tasks):
            ui = "reuse" if bool(first[p]) == (i == 0) else "repeat"
            for pos, k in enumerate(rng.permutation([task.a, task.b]), 1):
                rows.append(
                    dict(
                        item=len(rows) + 1,
                        pair=p + 1,
                        ui=ui,
                        position=pos,
                        seq=task.seq,
                        kind=task.layer,
                        target=task.target,
                        other=k,
                        focus=0,
                        rank=1,
                    )
                )
    v = pd.DataFrame(rows)
    require(v.groupby("ui").item.mean().eq(24.5).all(), "Order imbalance")
    require(
        len(set(zip(v.seq, v.target)) | set(zip(v.seq, v.other))) == 72,
        "Shared fragments",
    )
    return v


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--screen", type=Path)
    a = p.parse_args()
    if a.screen is None:
        pool = candidates(a.base, frozen(a.base), evidence(a.base)[0])
        pool.to_csv(a.base / "pool.csv", index=False, mode="x")
        print(pool.layer.value_counts())
        contact(a.base, pool, a.base)
    else:
        pool = pd.read_csv(a.base / "pool.csv")
        marked = set(map(int, a.screen.read_text(encoding="utf-8-sig").split()))
        require(
            marked.issubset(pool[pool.layer == "background"].index),
            "Not an unmatched target",
        )
        v = design(select(pool, marked))
        print(v.groupby(["kind", "ui"]).size(), v.seq.nunique())
        seal(dict(trial=v), a.base / "trial")
