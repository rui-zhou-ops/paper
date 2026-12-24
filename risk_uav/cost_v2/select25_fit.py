"""25L. Training inputs from K observations only. Three disjoint levels by batch."""

from argparse import ArgumentParser
from hashlib import sha256
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits

from capacity import check
from motion25_fit import features
from scene25_evidence import BATCH, END, MID, PAIR, SCENE, cached
from select25_opt import LIMIT, MODELS, SWITCHES, frozen, witnesses

HASHES = {
    "edges": "13d44eee82c4756e0da7cc05839400a48cca3ab5d13dfbb9f05b2b362d7dbdf6",
    "endpoints": "1fbe791a710ed57f6aca2f103a2c7d4683fd897c638d7c311a8acfc6efe52981",
    "scores": "c29dd88358e39c30a66c808cffff1608824d55aaaff3fcf60d5d22c75ba425b3",
}
KEYS = ["node", *PAIR]
SIDE = [side + "_" + k for side in ("o", "n") for k in END if k != "head"]
SHARED = ["boundary", "weak", "thin", "uncrowded", "in_degree", "out_degree", "v_gap"]
Y = ["strict_ok", "direct", "audit", "skipped"]
INTERACT = ["border_diff", "quality_diff", "size_diff", "density_diff"]


def source(k, name):
    folder = k / ("pred" if name == "scores" else "input")
    check(
        sha256((folder / (name + ".csv")).read_bytes()).hexdigest() == HASHES[name],
        "K digest",
    )
    return cached(folder, name)


def data(k):
    v = source(k, "edges")
    e = source(k, "endpoints")
    check(
        len(v) == 5510
        and not v.duplicated(PAIR).any()
        and v.seq.nunique() == 23
        and v.groupby("seq").node.nunique().max() == 1
        and set(v.node) == set(BATCH),
        "Development roster",
    )
    for head, field, side in [(0, "old", "o"), (1, "new", "n")]:
        d = e[e["head"].eq(head)].set_index(["seq", "track"])
        by = d.loc[pd.MultiIndex.from_frame(v[["seq", field]])].reset_index(drop=True)
        check(by.node.equals(v.node), "Video mismatch")
        v = v.join(by[END[1:]].add_prefix(side + "_"))
        v[side + "_ok"] = by.reason.eq("ok")
    check(
        (v.o_ok & v.n_ok).equals(v.audit.ne("unknown"))
        and v.direct.sum() == 561
        and v.strict_ok.sum() == 696,
        "Reference",
    )
    v["boundary"] = np.minimum(v.o_border, v.n_border)
    v["weak"] = np.minimum(v.o_quality3, v.n_quality3)
    v["thin"] = np.minimum(v.o_density, v.n_density)
    v["uncrowded"] = np.minimum(v.o_byte_unique, v.n_byte_unique)
    v["in_degree"] = v.groupby(["seq", "new"]).old.transform("size")
    v["out_degree"] = v.groupby(["seq", "old"]).new.transform("size")
    v["v_gap"] = abs(v.o_speed - v.n_speed)
    v["border_diff"] = (v.boundary < 0.25).astype(float) - v.s_border
    v["quality_diff"] = v.weak - v.s_quality
    v["size_diff"] = (v.o_size + v.n_size) / 2 - v.s_size
    v["density_diff"] = v.thin - v.s_density
    return v


def parts(ids):
    return [tuple(k for k in ids if k != j) for j in ids]


def model(x, y):
    return HistGradientBoostingClassifier(
        max_iter=110,
        max_leaf_nodes=7,
        learning_rate=0.065,
        min_samples_leaf=18,
        l2_regularization=3,
        early_stopping=False,
        random_state=2512,
    ).fit(x, y)


def logits(p):
    return logit(np.clip(p, 1e-7, 1 - 1e-7))


def base_features(v):
    direct = features(v.columns, "RT") + MID + SIDE + SHARED
    both = (
        SIDE
        + SHARED
        + [
            "gap",
            "score",
            "motion_error",
            "new_conf",
            "old_conf",
            "R_unique",
            "R_third",
            "R_clip",
            "T_middle",
            "T_worst",
            "m_near",
        ]
    )
    return {"plain": direct, "scene": direct + SCENE + INTERACT, "support": both}


def raw(v, ids):
    train = v[v.node.isin(ids)]
    test = v[~v.node.isin(ids)]
    check(not set(train.seq) & set(test.seq), "Outer leakage")
    out = {}
    for name, cols in base_features(v).items():
        check(
            not set(cols) & set(KEYS + Y + ["o_ok", "n_ok"])
            and len(set(cols)) == len(cols),
            "Inputs",
        )
        y = train.audit.ne("unknown") if name == "support" else train.direct
        a = model(train[cols], y)
        out[name] = logits(a.predict_proba(test[cols])[:, 1])
    return pd.DataFrame(out, index=test.index)


def join_inner(v, ids, blocks):
    parts_list = []
    for j, sub in zip(ids, parts(ids), strict=True):
        check(j not in sub and set(sub) < set(ids), "Inner batch leakage")
        parts_list.append(blocks[sub].loc[v.index[v.node.eq(j)]])
    a = pd.concat(parts_list).sort_index()
    check(a.index.equals(v.index[v.node.isin(ids)]), "Incomplete inner calibration")
    return a


def decompose(plain, scene, seq):
    offset = (scene - plain).groupby(seq).transform("mean")
    return pd.DataFrame(
        {"base": plain, "R": scene - offset, "S": plain + offset, "RS": scene}
    )


def preliminary(v, ids, raw_blocks):
    train = join_inner(v, ids, raw_blocks)
    test = raw_blocks[ids]
    check(not set(train.index) & set(test.index), "Calibration overlap")

    def learn(cols, y):
        fit = LogisticRegression(C=0.25, max_iter=1500).fit(
            train[cols], y.loc[train.index]
        )
        return pd.Series(fit.decision_function(test[cols]), index=test.index)

    a = learn(["plain", "support"], v.direct)
    b = learn(["scene", "support"], v.direct)
    q = learn(["support", "plain"], v.audit.ne("unknown"))
    z = decompose(a, b, v.loc[test.index, "seq"])
    return z.assign(q=expit(q))


def first_pass(inputs):
    check(set(inputs) == set(PAIR + list(SWITCHES) + ["q"]), "Selection inputs")
    out = pd.DataFrame(False, index=inputs.index, columns=list(SWITCHES))
    for _, g in inputs.groupby("seq"):
        by = {(a.old, a.new): a.Index for a in g.itertuples()}
        for name in SWITCHES:
            w = frozen({e: expit(g.at[i, name]) for e, i in by.items()})
            route = ()
            for k, path in enumerate(witnesses(w)):
                if sum(w[e] for e in path) > k * LIMIT:
                    break
                route = path
            out.loc[[by[e] for e in route], name] = True
    return out


def post_inputs(x, mode):
    check(set(x) == {"seq", "new", "boundary", "q", "z"}, "Post inputs")
    p = expit(x.z)
    rival = p.groupby([x.seq, x.new]).transform("sum") - p
    a = pd.DataFrame({"constant": np.ones(len(x))}, index=x.index)
    if mode == "P":
        a["confidence"] = np.clip(x.z - 2, -3, 3)
        a["support"] = 3 * (x.q - 0.9)
        a["rival"] = rival.clip(0, 1)
        a["border"] = x.boundary.lt(0.25).astype(float)
    return a


def residual(a, z, y):
    # Fixed ridge prior centered at no update, including intercept.
    def loss(beta):
        t = z + a @ beta
        return np.logaddexp(0, t).sum() - y @ t + beta @ beta, a.T @ (
            expit(t) - y
        ) + 2 * beta

    fit = minimize(
        loss,
        np.zeros(a.shape[1]),
        method="L-BFGS-B",
        jac=True,
        options={"gtol": 1e-8, "ftol": 1e-13, "maxiter": 1000},
    )
    check(fit.success and np.max(abs(fit.jac)) < 1e-4, "Residual calibration")
    return fit.x


def fit(v):
    raw_blocks = {
        sub: raw(v, sub) for size in (1, 2, 3) for sub in combinations(BATCH, size)
    }
    pre = {
        sub: preliminary(v, sub, raw_blocks)
        for size in (2, 3)
        for sub in combinations(BATCH, size)
    }
    selections = {
        ids: first_pass(v.loc[z.index, PAIR].join(z))
        for ids, z in pre.items()
        if len(ids) == 2
    }
    final = []
    stats = []
    for held, ids in zip(BATCH, parts(BATCH), strict=True):
        train = join_inner(v, ids, pre)
        selected = join_inner(v, ids, selections)
        outer = pre[ids]
        check(
            held not in ids
            and set(v.loc[outer.index, "node"]) == {held}
            and not set(v.loc[train.index, "seq"]) & set(v.loc[outer.index, "seq"]),
            "Outer leakage",
        )
        result = outer.copy()
        for name in SWITCHES:
            ix = selected.index[selected[name]]
            for mode in ["P", "I"] if name == "RS" else ["P"]:

                def design(z, name=name, mode=mode):
                    return post_inputs(
                        v.loc[z.index, ["seq", "new", "boundary"]].assign(
                            z=z[name], q=z.q
                        ),
                        mode,
                    )

                x = design(train).loc[ix]
                y = v.loc[ix, "direct"].astype(float).to_numpy()
                adj = residual(x.to_numpy(), train.loc[ix, name].to_numpy(), y)
                m = ("" if name == "base" else name) + mode
                result[m] = outer[name] + design(outer) @ adj
                stats.append(
                    dict(
                        held=held,
                        model=m,
                        train_selected=len(ix),
                        train_direct=int(y.sum()),
                        **dict(zip(x.columns, adj, strict=True)),
                    )
                )
        final.append(result)
        print(
            "Held",
            held,
            len(outer),
            "training selected",
            selected.sum().tolist(),
            flush=True,
        )
    scores = pd.concat(final).sort_index()
    check(
        scores.index.equals(v.index)
        and set(scores) == set(MODELS) | {"q"}
        and np.isfinite(scores).all().all(),
        "Scores",
    )
    return v[KEYS].join(scores), pd.DataFrame(stats)


if __name__ == "__main__":
    p = ArgumentParser()
    for key in ("k", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    args = p.parse_args()
    with threadpool_limits(1):
        scores, stats = fit(data(args.k))
    args.out.mkdir(parents=True, exist_ok=False)
    for name, table in (("scores", scores), ("calibrators", stats)):
        f = args.out / (name + ".csv")
        table.to_csv(f, index=False, lineterminator="\n")
        f.with_suffix(".sha256").write_text(sha256(f.read_bytes()).hexdigest())
