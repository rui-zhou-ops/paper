"""25N. Whole-batch cross-fitting, score residual ranking and precision estimates."""

from argparse import ArgumentParser
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.ensemble import HistGradientBoostingClassifier
from threadpoolctl import threadpool_limits

from capacity import check
from evid25_core import ARMS, HEADS, project, soft_weights
from nest25_fit import columns
from select25_fit import BATCH, KEYS, data, join_inner, logits, parts, source
from select25_freeze import save

REL = [
    "size",
    "quality3",
    "border",
    "density",
    "stability",
    "speed",
    "byte3",
    "byte_unique",
    "det3",
    "duration",
]
INPUTS = [
    "known",
    "same",
    "direct",
    "border",
    "weak",
    "byte",
    "density",
    "in_comp",
    "out_comp",
    "middle",
]


def evidence(v, ends):
    # Each endpoint contributes once to the empirical CDF, regardless of degree.
    out = {}
    for h, side, key in [(0, "o", "old"), (1, "n", "new")]:
        e = ends[ends["head"].eq(h)]
        r = e.groupby("seq")[REL].rank(method="average", pct=True)
        r.index = pd.MultiIndex.from_frame(e[["seq", "track"]])
        check(r.index.is_unique, "Endpoint key")
        selected = r.loc[pd.MultiIndex.from_frame(v[["seq", key]])].set_axis(v.index)
        for name in REL:
            out[side + "_pct_" + name] = selected[name]
    for name in REL:
        out["delta_" + name] = (out["o_pct_" + name] - out["n_pct_" + name]).abs()
    for key in ("new", "old"):
        groups = v.groupby(["seq", key])
        for field in ("score", "motion_error", "T_worst"):
            out[key + "_rel_" + field] = v[field] - groups[field].transform("mean")
    return pd.DataFrame(out, index=v.index)


def targets(v):
    return pd.DataFrame(
        {"known": v.audit.ne("unknown"), "same": v.strict_ok, "direct": v.direct},
        index=v.index,
    )


def raw(v, x, ids):
    train = v.node.isin(ids)
    check(not set(v.loc[train, "seq"]) & set(v.loc[~train, "seq"]), "Batch overlap")
    out = {}
    for head, y in targets(v.loc[train]).items():
        clf = HistGradientBoostingClassifier(
            max_iter=120,
            max_leaf_nodes=10,
            learning_rate=0.06,
            min_samples_leaf=16,
            l2_regularization=4,
            random_state=2514,
            early_stopping=False,
        )
        clf.fit(x.loc[train], y)
        out[head] = clf.predict_proba(x.loc[~train])[:, 1]
    return pd.DataFrame(out, index=x.index[~train])


def cells(v, z):
    return pd.DataFrame(
        {
            "band": np.searchsorted([0.5, 0.9], z.direct, side="right"),
            "fragile": (
                (v.loc[z.index, "boundary"] < 0.25) | (v.loc[z.index, "weak"] < 0.5)
            ).astype(int),
        },
        index=z.index,
    )


def reliability(v, train, test, held, mode, rows):
    ix = cells(v, train)
    to = cells(v, test)
    mse = (train - targets(v.loc[train.index]).astype(float)) ** 2
    out = pd.DataFrame(index=test.index, columns=HEADS, dtype=float)
    for band in range(3):
        parent = mse[ix.band.eq(band)]
        if parent.empty:
            parent = mse
        for fragile in (0, 1):
            local = mse[ix.band.eq(band) & ix.fragile.eq(fragile)]
            w = soft_weights(local.sum(), len(local), parent.mean())
            chosen = to.band.eq(band) & to.fragile.eq(fragile)
            out.loc[chosen, :] = w
            for j, key in enumerate(HEADS):
                rows.append(
                    {
                        "held": held,
                        "features": mode,
                        "band": band,
                        "fragile": fragile,
                        "head": key,
                        "n": len(local),
                        "sse": local[key].sum(),
                        "parent_n": len(parent),
                        "parent_sse": parent[key].sum(),
                        "weight": w[j],
                        "apply": int(chosen.sum()),
                    }
                )
    check(np.isfinite(out.values).all(), "Uncovered cells")
    return out


def design(v, z):
    x = v.loc[z.index]
    d = z.copy()
    d["border"] = x.boundary.clip(-1, 2)
    d["weak"] = x.weak
    d["byte"] = x.uncrowded / 5
    d["density"] = x.thin
    d["in_comp"] = np.log(x.in_degree)
    d["out_comp"] = np.log(x.out_degree)
    d["middle"] = np.log1p(x.m_near)
    check(list(d) == INPUTS and np.isfinite(d.values).all(), "Ranking columns")
    return d


def pairwise(x, offset, seq, y):
    pairs = []
    for idx in seq.groupby(seq).groups.values():
        good = y.loc[idx]
        i, j = good[good].index, good[~good].index
        if len(i) and len(j):
            p = np.repeat(i.to_numpy(), len(j))
            n = np.tile(j.to_numpy(), len(i))
            pairs.append(
                (
                    x.loc[p].to_numpy() - x.loc[n].to_numpy(),
                    offset.loc[p].to_numpy() - offset.loc[n].to_numpy(),
                )
            )
    if not pairs:
        return np.zeros(x.shape[1]), 0, 0
    a = np.vstack([p[0] for p in pairs])
    b = np.concatenate([p[1] for p in pairs])
    w = np.concatenate([np.full(len(t), 1 / (len(t) * len(pairs))) for _, t in pairs])

    def fun(beta):
        z = b + a @ beta
        return w @ np.logaddexp(0, -z) + 0.1 * (beta @ beta), 0.2 * beta - a.T @ (
            w * expit(-z)
        )

    sol = minimize(
        fun,
        np.zeros(a.shape[1]),
        jac=True,
        method="L-BFGS-B",
        options={"ftol": 1e-13, "gtol": 1e-8, "maxiter": 500},
    )
    check(sol.success and max(abs(sol.jac)) < 1e-5, "Pairwise objective")
    return sol.x, len(pairs), len(b)


def apply_rank(p, adj, seq):
    check(p.index.equals(adj.index) and p.index.equals(seq.index), "Row alignment")
    result = p.copy()
    u = adj.loc[p.ge(0.5)]
    group = seq.loc[u.index]
    center = u - u.groupby(group).transform("mean")
    change = center / center.abs().groupby(group).transform("max").clip(lower=1)
    check(
        (change.abs() <= 1 + 1e-12).all()
        and (change.groupby(group).sum().abs() < 1e-9).all(),
        "Bounded offsets",
    )
    result.loc[u.index] = expit(logits(p.loc[u.index]) + change)
    return result


def rank(v, train, test, held, mode, rows):
    high = train[train.direct >= 0.5]
    ix = high.index
    d = design(v, high)
    mean = d.mean()
    sd = d.std(ddof=0).clip(lower=0.05)
    beta, n, k = pairwise(
        (d - mean) / sd, logits(high.direct), v.loc[ix, "seq"], v.loc[ix, "direct"]
    )
    for j, c in enumerate(INPUTS):
        rows.append(
            {
                "held": held,
                "features": mode,
                "covariate": c,
                "center": mean[c],
                "scale": sd[c],
                "coefficient": beta[j],
                "n": len(ix),
                "videos": n,
                "pairs": k,
            }
        )
    u = ((design(v, test) - mean) / sd) @ beta
    return apply_rank(test.direct, u, v.loc[test.index, "seq"])


def fit(v, e):
    x = v[columns(v, "")]
    extra = evidence(v, e)
    tables = {"weights": [], "rankers": []}
    result = v[KEYS].copy()
    latent = v[KEYS].copy()
    for enhanced, mode in ((False, "plain"), (True, "relative")):
        obs = x.join(extra) if enhanced else x
        check(obs.shape[1] == 104 + 36 * enhanced and obs.columns.is_unique, "Design")
        blocks = {
            sub: raw(v, obs, sub)
            for size in (2, 3)
            for sub in combinations(BATCH, size)
        }
        for held, ids in zip(BATCH, parts(BATCH), strict=True):
            train = join_inner(v, ids, blocks)
            test = blocks[ids]
            ix = test.index
            check(
                set(v.loc[ix, "node"]) == {held}
                and set(v.loc[train.index, "node"]) == set(ids)
                and not set(v.loc[ix, "seq"]) & set(v.loc[train.index, "seq"]),
                "Out-of-fold",
            )
            w = reliability(v, train, test, held, mode, tables["weights"])
            changed = rank(v, train, test, held, mode, tables["rankers"])
            for head in HEADS:
                latent.loc[ix, mode + "_" + head] = w[head]
            latent.loc[ix, mode + "_rank"] = changed
            for arm in ARMS:
                if ("E" in arm) != enhanced:
                    continue
                z = test.copy()
                if "R" in arm:
                    z.direct = changed
                arr = z.to_numpy()
                if "U" not in arm:
                    weights = w.to_numpy() if "W" in arm else np.ones_like(arr)
                    arr = np.array(
                        [project(t, h) for t, h in zip(arr, weights, strict=True)]
                    )
                for j, head in enumerate(HEADS):
                    result.loc[ix, arm + "_" + head] = arr[:, j]
            print(mode, held, "done", flush=True)
    return {
        "scores": result,
        "latent": latent,
        **{k: pd.DataFrame(a) for k, a in tables.items()},
    }


if __name__ == "__main__":
    p = ArgumentParser()
    for key in ("k", "run"):
        p.add_argument("--" + key, type=Path, required=True)
    a = p.parse_args()
    with threadpool_limits(1):
        save(a.run / "fit", fit(data(a.k), source(a.k, "endpoints")))
