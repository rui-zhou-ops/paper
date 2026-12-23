"""Node 24 fit on existing data only. Weights and observations stay private."""

from argparse import ArgumentParser
from pathlib import Path
from hashlib import sha256
import json, pickle, sys
import numpy as np
import pandas as pd
import sklearn
from threadpoolctl import threadpool_limits
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import GammaRegressor, LogisticRegression
from netcost_data import BATCHES, TIME, cohorts, timing, features
from netcost_model import learner, inputs, context
from netcost_opt import allocate
from proximal_model import VARIANTS, predictors, assign
from proximal_history import require, PAIR
from separation import digest

CAMERAS = (126, 307, 289, 239, 352)
PUBLIC = Path(__file__).parent / "results/holdout"


def fit(base):
    t = cohorts(base)
    history = timing(base, t)
    x = pd.concat([t[i][1] for i in BATCHES], ignore_index=True)
    u = x[x.eligible].copy()
    require(
        len(x) == 7044 and len(u) == 5510 and len(history) == 172,
        "Training population changed",
    )
    f = {}
    with threadpool_limits(limits=1):
        # A score for a calibrating edge must come from a model which did not see its batch.
        for i in BATCHES:
            dev = x[x.node != i]
            test = u.node == i
            require(not set(dev.seq) & set(u.loc[test, "seq"]), "Cross-batch leak")
            u.loc[test, "raw"] = learner(dev).predict_proba(
                u.loc[test, VARIANTS["joint"]]
            )[:, 1]
        for key, cols in VARIANTS.items():
            f[key] = HistGradientBoostingClassifier(
                max_iter=100,
                learning_rate=0.075,
                max_leaf_nodes=9,
                l2_regularization=2,
                min_samples_leaf=15,
                random_state=2201,
                early_stopping=False,
            ).fit(u[cols], u.direct)
        for model in ("platt", "scene"):
            for target in ("strict_ok", "direct"):
                f[model + "_" + target] = make_pipeline(
                    StandardScaler(), LogisticRegression(C=0.2, max_iter=2000)
                ).fit(context(u, model), u[target])
        f["gamma"] = make_pipeline(
            StandardScaler(), GammaRegressor(alpha=1, max_iter=1000)
        ).fit(history[TIME], history.seconds)
        f["mean"] = float(history.seconds.mean())
        f["training"] = tuple(sorted(x.seq.unique()))
    return f


def lock(base, out):
    f = fit(base)
    out.mkdir(parents=True, exist_ok=False)
    manifest = {}
    for k, v in f.items():
        raw = pickle.dumps(v, protocol=5)
        (out / (k + ".pkl")).write_bytes(raw)
        manifest[k] = sha256(raw).hexdigest()
    record = dict(
        cameras=CAMERAS,
        batches=BATCHES,
        weights=digest(base.parent / "node13/yolo11s.pt"),
        estimators=manifest,
        python=sys.version.split()[0],
        numpy=np.__version__,
        sklearn=sklearn.__version__,
        pandas=pd.__version__,
    )
    (out / "model.json").write_text(
        json.dumps(record, sort_keys=True, indent=2) + "\n",
        encoding="ascii",
        newline="\n",
    )


def load_fitted(folder):
    meta = json.loads((PUBLIC / "model.json").read_text(encoding="ascii"))
    require(tuple(meta["cameras"]) == CAMERAS, "Unexpected selection")
    result = {}
    for k, h in meta["estimators"].items():
        raw = (folder / (k + ".pkl")).read_bytes()
        require(sha256(raw).hexdigest() == h, "Changed fitted model " + k)
        result[k] = pickle.loads(raw)
    return result


def predict(t, models):
    x = features(predictors(t))
    require(
        not {"audit", "strict_ok", "skipped", "direct"} & set(x)
        and not set(x.seq) & set(models["training"]),
        "Scoring leakage",
    )
    v = inputs(x[x.eligible])
    require(len(v) > 0, "Empty test cohort")
    p = x[PAIR + ["eligible", "simple_cal", "fixed_cal"]].copy()
    with threadpool_limits(limits=1):
        for key, cols in VARIANTS.items():
            p[key] = 0.0
            p.loc[v.index, key] = models[key].predict_proba(v[cols])[:, 1]
        v["raw"] = p.loc[v.index, "joint"]
        for name in ("platt", "scene"):
            for target in ("direct", "strict_ok"):
                col = name + "_" + target
                v[col] = models[col].predict_proba(context(v, name))[:, 1]
            v[name] = np.minimum(v[name + "_direct"], v[name + "_strict_ok"])
        clock = x[PAIR].copy()
        clock["gamma"] = models["gamma"].predict(x[TIME])
        clock["mean"] = models["mean"]
    return dict(
        probs=p,
        calibrated=v[
            PAIR + ["raw", "platt", "platt_strict_ok", "scene", "scene_strict_ok"]
        ],
        clock=clock,
        choices=allocate(t, v, clock),
        previous=assign(t, p),
    )


if __name__ == "__main__":
    a = ArgumentParser()
    a.add_argument("--base", required=True, type=Path)
    a.add_argument("--out", required=True, type=Path)
    args = a.parse_args()
    lock(args.base, args.out)
