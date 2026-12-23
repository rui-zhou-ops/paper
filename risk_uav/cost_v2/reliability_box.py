"""Node 19. Localization scores from previous videos only. No GT ownership as a feature."""

from zipfile import ZipFile
from threadpoolctl import threadpool_limits
from sklearn.ensemble import (
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
)
from unify_eval import reference, check
from unify_overlap import np, pd, tracks, overlap, require
from context import load, frames

KEY = ["seq", "t", "track"]
FEATURES = [
    "w",
    "h",
    "log_area",
    "ratio",
    "edge",
    "length",
    "motion",
    "det",
    "conf",
    "byte",
    "support",
]


def boxes(gt, t):
    z = np.asarray(list(gt.get(t, {}).values()), dtype=float).reshape(-1, 4)
    z[:, 2:] -= z[:, :2]
    return z


def feature_rows(base, roster, labels=None):
    data = []
    for r in roster.itertuples():
        path = base / "front" / r.seq
        by, _ = tracks(path)
        if not by:
            continue
        gt = reference(labels, r) if labels is not None else {}
        signal = []
        for f in ("detections", "byte"):
            txt = path / (f + ".txt")
            signal.append(frames(load(txt)) if txt.stat().st_size else {})
        prev = {}
        for t, g in frames(load(path / "sort.txt")).items():
            obs = g[:, 2:6]
            best = []
            for other in signal:
                if t not in other:
                    best.extend(
                        [np.zeros(len(g)), np.zeros(len(g)), np.full(len(g), -1)]
                    )
                    continue
                det = other[t]
                iou = overlap(obs[:, None, :], det[None, :, 2:6])
                values = iou.max(axis=1)
                idx = iou.argmax(axis=1)
                best.extend(
                    [values, det[idx, 6] * values, np.where(values >= 0.5, idx, -1)]
                )
            targets = (
                overlap(obs[:, None, :], boxes(gt, t)[None, :, :]).max(
                    axis=1, initial=0
                )
                if labels is not None
                else None
            )
            for j, row in enumerate(g):
                k = int(row[1])
                x, y, w, h = obs[j]
                tail = prev.setdefault(k, [])
                center = obs[j, :2] + obs[j, 2:] / 2
                err = 1.0
                if len(tail) >= 2:
                    (a, i), (b, l) = tail[-2:]
                    err = np.linalg.norm(
                        center - l - (l - i) * (t - b) / (b - a)
                    ) / np.sqrt(w * h)
                tail.append((t, center))
                z = dict(
                    seq=r.seq,
                    t=t,
                    track=k,
                    w=w,
                    h=h,
                    log_area=np.log(w * h),
                    ratio=w / h,
                    edge=min(x, y, r.width - x - w, 540 - y - h) / np.sqrt(w * h),
                    length=min(40, len(by[k])),
                    motion=err,
                    det=best[0][j],
                    conf=best[1][j],
                    det_id=int(best[2][j]),
                    byte=best[3][j],
                    support=best[4][j],
                    byte_id=int(best[5][j]),
                )
                if targets is not None:
                    z["quality"] = targets[j]
                data.append(z)
    return pd.DataFrame(data)


def fit(train, test):
    params = dict(
        max_iter=60,
        max_leaf_nodes=9,
        min_samples_leaf=40,
        learning_rate=0.08,
        l2_regularization=2.0,
        random_state=1901,
        early_stopping=False,
    )
    model = HistGradientBoostingClassifier(**params).fit(
        train[FEATURES], train.quality.ge(0.50)
    )
    reg = HistGradientBoostingRegressor(**params).fit(train[FEATURES], train.quality)
    return model.predict_proba(test[FEATURES])[:, 1], np.clip(
        reg.predict(test[FEATURES]), 0, 1
    )


def compute(dev, base, old, new):
    check(dev / "val.zip")
    with ZipFile(dev / "val.zip") as z:
        source = feature_rows(dev, old, z)
    target = feature_rows(base, new)
    with threadpool_limits(limits=1):
        for s, v in source.groupby("seq"):
            source.loc[v.index, ["reliable", "estimate"]] = np.column_stack(
                fit(source[source.seq != s], v)
            )
        target["reliable"], target["estimate"] = fit(source, target)
    keep = KEY + ["reliable", "estimate", "det", "det_id", "byte_id"]
    require(
        source.reliable.notna().all() and target.estimate.notna().all(),
        "Missing box predictions",
    )
    return source[keep], target[keep]


def endpoints(g, d):
    info = {}
    for (s, k), v in d.groupby(["seq", "track"]):
        info[s, k] = (v.t.to_numpy(), v.reliable.to_numpy(), v.estimate.to_numpy())
    dest = []
    for r in g.itertuples():
        a = info[r.seq, r.old]
        b = info[r.seq, r.new]
        j = np.searchsorted(a[0], r.start)
        require(j >= 5 and b[0][0] == r.start, "Window changed")
        dest.append(
            [
                np.mean(a[1][j - 5 : j]),
                np.mean(b[1][:5]),
                np.mean(a[2][j - 5 : j]),
                np.mean(b[2][:5]),
                min(len(b[0]), 5),
            ]
        )
    return pd.DataFrame(
        dest, columns=["old_rel", "new_rel", "old_iou", "new_iou", "head_n"]
    )


def frame_choices(base, t, quality):
    meta = quality.set_index(KEY)
    out = []
    for s, d in t["overlap"].groupby("seq"):
        by, _ = tracks(base / "front" / s)
        for r in d.itertuples():
            a, b = r.a, r.b
            for f in sorted(by[a].keys() & by[b].keys()):
                i, j = meta.loc[s, f, a], meta.loc[s, f, b]
                w = (i.estimate + 0.01) / (i.estimate + j.estimate + 0.02)
                different = all(
                    i[c] >= 0 and j[c] >= 0 and i[c] != j[c]
                    for c in ["det_id", "byte_id"]
                )
                same_frame = overlap(by[a][f], by[b][f]) >= 0.50
                pick = a if i.estimate >= j.estimate else b
                allowed = bool(
                    same_frame and not different and max(i.reliable, j.reliable) >= 0.80
                )
                action = (
                    ("choose" if abs(i.estimate - j.estimate) >= 0.10 else "weight")
                    if allowed
                    else "hold"
                )
                out.append(
                    dict(
                        seq=s,
                        a=a,
                        b=b,
                        t=f,
                        weight=w,
                        pick=pick,
                        action=action,
                        competition=different,
                    )
                )
    return pd.DataFrame(out)
