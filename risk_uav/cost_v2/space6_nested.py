"""Rebuild G inside every leave-sites-out split, before fitting any error model."""

from itertools import combinations
import json, sys
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import numpy as np
from space3_motion import (
    DEV,
    KEY,
    HERE,
    read,
    hashed,
    save,
    xy,
    add,
    norm,
    PathSystem,
    threadpool_limits,
)
from space5_fuse import weights as blend_weights, mix, proxy
from space4_fit import inputs, labels
from space2_project import sha, cal, manifest, PREFIX, INF
from space1_apply import project
from space1_model import FEATURES, fit, predict
from space1_front import WORK as S1

S2 = S1.parent / "space2"
CACHE = S1.parent / "space6"
PUBLIC = HERE / "results/space6"
PLAN = HERE / "SPACE6_PLAN.md"
LOCK = HERE / "results/space5/solver.json"
EXTRA = "mass2 mass4 alpha gapRH gapLH gapRL obs_shift seg_time seg_n speed acceleration end med_shift p90_shift med_overlap max_gap".split()
ALL = FEATURES + EXTRA


def name(train):
    return "-".join(sorted(train))


def splits(n):
    return list(combinations(DEV, n))


def cache(train):
    return CACHE / ("cross_" + name(train) + ".pkl")


def sequence_input(src, d, p):
    # Reconstruct the original unaligned geometry from calibration only.
    groups, _ = manifest(src)
    coef = json.loads((S1 / "planes.json").read_bytes())
    rows = []
    with ZipFile(src / (PREFIX + ".zip")) as z:
        for seq, rr in groups.items():
            assert all(v["intersection_loc"][-2:] in DEV for v in rr)
            lookup = {}
            params = {}
            for r in rr:
                key = tuple(
                    z.getinfo(INF + r[c]).CRC
                    for c in (
                        "calib_camera_intrinsic_path",
                        "calib_virtuallidar_to_camera_path",
                        "calib_virtuallidar_to_world_path",
                    )
                )
                if key not in params:
                    params[key] = cal(z, r)
                lookup[int(r["frame_id"])] = key
            g = p[p.seq == seq][KEY + ["u", "v", "w", "h", "overlap"]]
            for tag, h in g.groupby(g.frame.map(lookup), sort=False):
                rows.append(project(h, params[tag], coef[seq]["coef"]))
    t = pd.concat(rows).sort_index()
    assert t[KEY].equals(d[KEY]) and np.isfinite(t[FEATURES].astype(float)).all().all()
    return t


def raw_data(src, fifth):
    assert json.loads(LOCK.read_bytes())["positions"] == hashed(fifth / "positions.csv")
    fields = KEY + ["path", "stamp"]
    d = read(fifth / "positions.csv", usecols=fields)
    assert len(d) == 70232 and set(d.site) == set(DEV) and not d.duplicated(KEY).any()

    def align(a):
        x = d[KEY].merge(a, on=KEY, how="left", validate="one_to_one")
        assert x[KEY].equals(d[KEY]) and x.notna().all().all()
        return x

    feat = json.loads((S2 / "features.json").read_bytes())
    p = {}
    for role in ("P", "S"):
        path = S2 / f"input_{role}.pkl"
        assert sha(path) == feat["files"][role]
        p[role] = align(pd.read_pickle(path))
    p["H"] = sequence_input(src, d, p["P"])
    p["L"] = align(inputs("L"))
    d[FEATURES] = p["P"][FEATURES].astype(float)
    d["mass2"] = p["S"].local_mass
    d["mass4"] = p["L"].mass4
    d["proxy"] = proxy(d.sens, d.perpx)
    d["alpha"], _ = blend_weights(d.mass2.to_numpy(), d.mass4.to_numpy())
    # Only image geometry, not target labels.
    d["axis_x"] = -p["P"].dx / p["P"].sens
    d["axis_y"] = -p["P"].dy / p["P"].sens
    return d, p


def position_targets(p):
    ref = pd.read_pickle(S2 / "cv.pkl")
    a = pd.read_pickle(S1 / "cv.pkl")
    assert len(a) == len(ref) == 58946 and a[KEY].equals(ref[KEY])
    check = ref[KEY].merge(p["H"], on=KEY, how="left", validate="one_to_one")
    assert (
        np.max(abs(check[FEATURES].to_numpy(float) - a[FEATURES].to_numpy(float)))
        < 1e-6
    )
    y = {"H": a[KEY + FEATURES + ["target"]]}
    for role in ("S", "L"):
        y[role] = labels(p[role], ref)
        if role == "S":
            t = y[role]
            t["target"] = -((t.bx - t.tx) * t.dx + (t.by - t.ty) * t.dy) / (
                t.dx * t.dx + t.dy * t.dy
            )
    return y


def track_features(t, run=True):
    # Does not receive any pairing, reference coordinates, kinds or IDs.
    assert not set(["tx", "ty", "obj", "kind", "X", "matched"]).intersection(t.columns)
    op = PathSystem(t)
    a, b, c = [xy(t, m) for m in ("H", "S", "L")]
    w = t.mass2.to_numpy()
    r = mix(a, b, w / (1 + w))
    y = mix(r, c, t.alpha)
    if run:
        g, state = op.fit(y, t.proxy, 0, 3, True)
        assert state["converged"]
        add(t, "G", g)
    else:
        g = xy(t, "G")
    add(t, "R", r)
    add(t, "Y", y)
    for label, diff in [
        ("gapRH", r - a),
        ("gapLH", c - a),
        ("gapRL", r - c),
        ("obs_shift", y - g),
    ]:
        t[label] = norm(diff)
    rel = g - g[op.start]
    i, j = op.i, op.j
    v = np.zeros_like(g)
    v[i + 1] = op.diff(rel, op.D1)
    first = i[i == op.start[i]]
    v[first] = v[first + 1]
    acc = np.zeros_like(g)
    acc[j + 1] = op.diff(rel, op.D2)
    t["speed"] = norm(v)
    t["acceleration"] = norm(acc)
    t["radial_v"] = (v * xy(t, "axis")).sum(axis=1)
    t["signed_shift"] = ((y - g) * xy(t, "axis")).sum(axis=1)
    t["radial_gap"] = ((r - c) * xy(t, "axis")).sum(axis=1)
    group = t.groupby("path")
    t["seg_time"] = (group.stamp.transform("max") - group.stamp.transform("min")) / 1e6
    t["seg_n"] = group.frame.transform("size")
    t["end"] = (
        (group.frame.transform("min") == t.frame)
        | (group.frame.transform("max") == t.frame)
    ).astype(int)
    t["med_shift"] = group.obs_shift.transform("median")
    t["p90_shift"] = group.obs_shift.transform("quantile", q=0.9)
    t["med_overlap"] = group.overlap.transform("median")
    t["max_gap"] = group.gapRL.transform("max")
    assert np.isfinite(t[ALL].to_numpy(float)).all()
    return t


def estimate(train, d, p, ref):
    held = set(DEV) - set(train)
    test = d.site.isin(held)
    t = d.loc[test].copy()
    assert set(t.site) == held
    for role in ("H", "S", "L"):
        a = ref[role]
        x = a[a.site.isin(train)]
        assert set(x.site) == set(train) and not set(x.site).intersection(t.site)
        model = fit(x, FEATURES)
        h = p[role].loc[test]
        assert h[KEY].equals(t[KEY])
        delta = predict(model, h, FEATURES)
        for k in "xy":
            t[role + "_" + k] = h["b" + k] + h["d" + k] * delta
    return track_features(t), len(x)


def run(src, fifth):
    CACHE.mkdir(exist_ok=True)
    d, p = raw_data(src, fifth)
    ref = position_targets(p)
    meta = {}
    saved = read(
        fifth / "positions.csv",
        usecols=KEY
        + [m + "_" + c for m in ["H", "S", "L", "R", "Y", "G"] for c in "xy"],
    )
    assert saved[KEY].equals(d[KEY])
    print("Positions only, no pairing or truth supplied to track features.", flush=True)
    for n in [3, 2, 1]:
        for train in splits(n):
            if n == 3:
                t = d[~d.site.isin(train)].copy()
                for m in ("H", "S", "L"):
                    add(t, m, xy(saved.loc[t.index], m))
                t = track_features(t)
                for m in ("R", "Y", "G"):
                    diff = norm(xy(t, m) - xy(saved.loc[t.index], m)).max()
                    assert diff < 1e-5, (m, diff)
                count = ref["H"].site.isin(train).sum()
            else:
                t, count = estimate(train, d, p, ref)
            path = cache(train)
            t.to_pickle(path)
            meta[name(train)] = dict(
                train=list(train),
                predict=sorted(set(t.site)),
                fit=int(count),
                rows=len(t),
                paths=t.path.nunique(),
                sha=sha(path),
                reused=(n == 3),
            )
            print(name(train), "->", meta[name(train)]["predict"], len(t), flush=True)
    save(
        PUBLIC / "nested.json",
        dict(plan=hashed(PLAN), lock=hashed(LOCK), features=ALL, folds=meta),
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        run(*map(Path, sys.argv[1:]))
