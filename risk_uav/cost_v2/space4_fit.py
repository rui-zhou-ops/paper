"""Absolute geometry and motion. Each fit uses only other sites' supervision."""

import sys, json
from pathlib import Path

import pandas as pd
import numpy as np
import joblib
from space3_motion import (
    DEV,
    HERE,
    KEY,
    read,
    save,
    hashed,
    xy,
    add,
    norm,
    scale,
    PathSystem,
    guard,
    threadpool_limits,
)
from space4_surface import PUBLIC, LOCK, CACHE, LEVELS, WORK, sha
from space1_model import FEATURES, fit, predict


def inputs(role):
    meta = json.loads((PUBLIC / "terrain.json").read_bytes())
    assert hashed(LOCK) == meta["plan"]
    path = CACHE / f"input_{role}.pkl"
    assert sha(path) == meta["features"][role]
    t = pd.read_pickle(path)
    assert set(t.site) == set(DEV) and len(t) == 70232
    return t


def labels(t, ref):
    data = ref[KEY + ["tx", "ty"]].merge(t, on=KEY, how="left", validate="one_to_one")
    assert len(data) == len(ref) and data[KEY].equals(ref[KEY])
    data["target"] = (
        -((data.bx - data.tx) * data.dx + (data.by - data.ty) * data.dy) / data.sens**2
    )
    assert np.isfinite(data.target).all()
    return data


def fit_site(d, role):
    t = inputs(role)
    q = pd.read_pickle(WORK / "cv.pkl")
    assert len(q) == 58946 and set(q.site) == set(DEV)
    allpred = []
    audit = []
    for site in DEV:
        train = sorted(set(DEV) - {site})
        tr = labels(
            t[t.site.isin(train)], q.loc[q.site.isin(train)].reset_index(drop=True)
        )
        test = t[t.site == site].copy()
        assert set(tr.site) == set(train) and set(test.site) == {site}
        model = fit(tr, FEATURES)
        joblib.dump(model, CACHE / f"{role}_{site}.joblib")
        delta = predict(model, test, FEATURES)
        for c in ["x", "y"]:
            test[role + "_" + c] = test["b" + c] + test["d" + c] * delta
        test[role + "_height"] = delta + 0.8
        allpred.append(test)
        audit.append(
            dict(role=role, held=site, training=train, fit=len(tr), predict=len(test))
        )
    a = d[KEY].merge(pd.concat(allpred), on=KEY, how="left", validate="one_to_one")
    assert a[KEY].equals(d[KEY]) and a.notna().all().all()
    if role == "L":
        for c in ["mass4", "offset4"]:
            d[c] = a[c]
        d["Lfix_x"], d["Lfix_y"] = a.bx, a.by
    d[role + "_height"] = a[role + "_height"]
    add(d, role, xy(a, role))
    return audit


def run(third, out):
    guard(out)
    lock = HERE / "results/space3/solver.json"
    assert hashed(third / "positions.csv") == json.loads(lock.read_bytes())["positions"]
    d = read(third / "positions.csv")
    assert len(d) == 70232 and set(d.site) == set(DEV)
    folds = []
    for role in LEVELS:
        folds.extend(fit_site(d, role))
    op = PathSystem(d)
    add(d, "HL", 0.5 * (xy(d, "H") + xy(d, "L")))
    logs = {}
    for name, input_name, v, weighted in [
        ("J", "L", 0, True),
        ("J25", "L25", 0, True),
        ("J50", "L50", 0, True),
        ("Ju", "L", 0, False),
        ("Jv", "L", 20, True),
        ("Jm", "HL", 0, True),
        ("Ps", "P", 0, True),
        ("Ss", "S", 0, True),
    ]:
        p, lg = op.fit(xy(d, input_name), scale(d) if weighted else 1.0, v, 3, weighted)
        logs[name] = dict(**lg, source=input_name, weighted=weighted)
        assert lg["converged"]
        add(d, name, p)
        print(name, lg["iterations"], flush=True)
    save(out / "positions.csv", d)
    save(
        PUBLIC / "solver.json",
        dict(
            positions=hashed(out / "positions.csv"),
            prior=hashed(lock),
            features=FEATURES,
            terrain=hashed(PUBLIC / "terrain.json"),
            solver=logs,
            folds=folds,
            source=hashed(third / "positions.csv"),
        ),
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        run(*map(Path, sys.argv[1:]))
