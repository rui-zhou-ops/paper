"""Legacy predictions plus a quota-constrained human queue. No node 20 labels."""

from argparse import ArgumentParser
from pathlib import Path
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import csc_matrix
from multiframe_source import PUBLIC, VIDEOS
from reliability_freeze import read_locked, run, seal, require, np, pd
from reliability_tasks import budget, prices
from unify_trial import assign


def frozen(base):
    return read_locked(base / "locked", PUBLIC)


def read_queue(base):
    return read_locked(base / "queue", PUBLIC / "queue")


def rates():
    prior = pd.read_csv(PUBLIC.parent / "reliability/observed/rates.csv").set_index(
        "role"
    )
    require(
        prior.loc["link", "size"] == 14 and prior.loc["overlap", "size"] == 2,
        "Changed previous prices",
    )
    return tuple(
        prior.loc[k, "total_ms"] / prior.loc[k, "size"] / 1000
        for k in ("link", "overlap")
    ) + (
        prices(None, aggregate=True)[2],
    )


def strata(t, pool):
    meta = {}
    for (s, k), d in t["boxes"].groupby(["seq", "track"]):
        v = d.sort_values("t").reliable
        meta[s, k] = (len(v), v.iloc[:5].mean(), v.iloc[-5:].mean())
    layers = []
    for r in pool.itertuples():
        a, b = meta[r.seq, r.i], meta[r.seq, r.j]
        layers.append(
            "overlap"
            if r.role == "overlap"
            else (
                "short"
                if min(a[0], b[0]) < 5
                else (
                    "weak"
                    if min(a[1], b[2]) < 0.60
                    else "ambiguous" if 0.20 <= r.prob <= 0.80 else "ordinary"
                )
            )
        )
    return pool.assign(layer=layers)


def balanced(d, cap, *, ticks_per_ms=14):
    # Integer slack for attained quotas; gain below one full quota credit in total.
    n = len(d)
    layers = sorted(set(d.layer) - {"ordinary"})
    keys = sorted(set(d.i) | set(d.j))
    k = len(layers)
    cost = np.rint(d.price.to_numpy() * (1000 * ticks_per_ms))
    quota = int(0.15 * cap * ticks_per_ms / max(cost))
    mat = np.zeros((len(keys) + 1 + k, n + k))
    indices = {v: j for j, v in enumerate(keys)}
    for j, r in enumerate(d.itertuples()):
        mat[[indices[r.i], indices[r.j]], j] = 1
    mat[len(keys), :n] = cost
    for j, name in enumerate(layers):
        mat[len(keys) + 1 + j, :n] = -d.layer.eq(name).to_numpy(float)
        mat[len(keys) + 1 + j, n + j] = 1
    upper = np.r_[np.ones(len(keys)), cap * ticks_per_ms, np.zeros(k)]
    value = (d.uncertainty + 0.25 * d.value + 0.001).to_numpy()
    obj = np.r_[value, np.full(k, value.sum() + 1)]
    sol = milp(
        -obj,
        integrality=1,
        bounds=Bounds(0, np.r_[np.ones(n), np.full(k, quota)]),
        constraints=LinearConstraint(csc_matrix(mat), -np.inf, upper),
        options={"mip_rel_gap": 0},
    )
    require(
        sol.success and (mat @ np.rint(sol.x) <= upper + 1e-7).all(), "Bad allocation"
    )
    return np.flatnonzero(sol.x[:n] > 0.5), quota, int(round(sol.x[n:].sum()))


def queue(base, t):
    p, old = budget(t, rates(), ticks_per_ms=14)
    p = strata(t, p)
    key = ["seq", "i", "j", "role"]
    old = old.merge(p[key + ["layer"]], on=key, validate="many_to_one")
    picks = [old]
    quotas = []
    for s, d in p.groupby("seq"):
        for pct in (10, 20, 30):
            cap = int(d.price.sum() * 1000 * pct / 100)
            ids, q, met = balanced(d, cap)
            picks.append(d.iloc[ids].assign(pct=pct, method="stratified", cap_ms=cap))
            quotas.append(
                dict(
                    seq=s,
                    pct=pct,
                    quota=q,
                    requested=q * len(set(d.layer) - {"ordinary"}),
                    met=met,
                )
            )
    jobs, counts = assign(
        base, {**t, "review": t["review"].rename(columns={"calibrated_p": "unify_p"})}
    )
    return dict(
        pool=p,
        allocation=pd.concat(picks, ignore_index=True),
        quotas=pd.DataFrame(quotas),
        counts=counts,
        jobs=jobs,
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    a = p.parse_args()
    seal(run(a.base, VIDEOS), a.base / "locked")
    # Allocation always uses decoded frozen scores.
    t = read_locked(a.base / "locked", a.base / "locked")
    seal(queue(a.base, t), a.base / "queue")
    print("events, candidates", t["roster"].events.sum(), len(t["attributes"]))
