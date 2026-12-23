"""Lock tasks and both pre-task forecasts. There is no treatment sequence in this file."""

from argparse import ArgumentParser
from pathlib import Path
from itertools import combinations
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import csc_matrix
from effort_freeze import PUBLIC, read_locked, seal, frozen, evidence, np, pd, require
from effort_model import history, features, forecast
from unify_overlap import tracks

TARGETS = {"contrast": 10, "short": 6, "weak": 4, "other": 4}


def read_trial(base):
    return read_locked(base / "trial", PUBLIC / "trial")


def select(base, t, labels):
    lookup = {(r.seq, r.i, r.j): r for r in labels[labels.role == "link"].itertuples()}
    rel = (
        t["boxes"]
        .sort_values("t")
        .groupby(["seq", "track"])
        .reliable.apply(lambda x: x.iloc[:5].mean())
    )
    rows = []
    for s, g in t["review"].groupby("seq"):
        by, _ = tracks(base / "front" / s)
        for i, v in g.groupby("new"):
            n = len(by[i])
            if n < 2:
                continue
            for a, b in combinations(v.itertuples(), 2):
                x, y = lookup[s, i, a.old], lookup[s, i, b.old]
                if "returns" in [x.original, y.original]:
                    continue
                strict = {x.original, y.original} == {"correct", "wrong"}
                known = sum(r.original != "unknown" for r in [x, y])
                extra = sum(r.enhanced != "unknown" for r in [x, y])
                kind = (
                    "contrast"
                    if strict
                    else (
                        "short"
                        if n < 5
                        else ("weak" if rel.loc[s, i] < 0.6 else "other")
                    )
                )
                score = (
                    3 * known + extra + a.calibrated_p + b.calibrated_p + int(n == 2)
                )
                rows.append((s, i, a.old, b.old, kind, score))
    # Disjoint triples. Reward filling the requested counts and the first two groups
    # of each available video, without throwing away the trial if a stratum is scarce.
    videos = sorted({z[0] for z in rows})
    bonus = list(TARGETS) + videos
    keys = sorted({(s, k) for s, i, j, h, _, _ in rows for k in [i, j, h]})
    ids = {name: index for index, name in enumerate(keys)}
    n = len(rows)
    a = np.zeros((len(keys) + 1 + len(bonus), n + len(bonus)))
    for j, (s, i, l, h, kind, score) in enumerate(rows):
        a[[ids[s, k] for k in [i, l, h]], j] = 1
        a[len(keys), j] = 1
        for slot in [s, kind]:
            a[len(keys) + 1 + bonus.index(slot), j] = -1
    for pos in range(len(bonus)):
        a[len(keys) + 1 + pos, n + pos] = 1
    cap = np.r_[np.ones(len(keys)), 24, np.zeros(len(bonus))]
    upper = np.r_[np.ones(n), [TARGETS.get(k, 2) for k in bonus]]
    value = np.r_[
        [100000 + v[-1] for v in rows], [1000 if k in TARGETS else 50 for k in bonus]
    ]
    solution = milp(
        -value,
        integrality=1,
        bounds=Bounds(0, upper),
        constraints=LinearConstraint(csc_matrix(a), -np.inf, cap),
        options={"mip_rel_gap": 0},
    )
    require(
        solution.success and (a @ np.rint(solution.x) <= cap).all(), "No allocation"
    )
    groups = [rows[k] for k in np.flatnonzero(solution.x[:n] > 0.5)]
    require(len(groups) == 24, "Not enough distinct tasks")
    rng = np.random.default_rng(2101)
    output = []
    for p, idx in enumerate(rng.permutation(len(groups)), 1):
        s, i, l, h, kind, _ = groups[idx]
        for pos, k in enumerate(rng.permutation([l, h]), 1):
            output.append(
                dict(
                    item=len(output) + 1,
                    pair=p,
                    position=pos,
                    kind=kind,
                    seq=s,
                    target=i,
                    other=k,
                    ui="pending",
                    focus=0,
                    rank=1,
                )
            )
    return pd.DataFrame(output)


def trial(base):
    t = frozen(base)
    v = select(base, t, evidence(base)[0])
    data = features(base, t, v)
    training = history(base)
    offers = []
    for arm in ["repeat", "reuse"]:
        x = data.copy()
        x["assigned"] = x.second * int(arm == "reuse")
        offers.append(forecast(training, x, online=False).assign(option=arm))
    print(
        "groups",
        v[v.position == 1].kind.value_counts().to_dict(),
        "videos",
        v.seq.nunique(),
    )
    return dict(trial=v, potential=pd.concat(offers, ignore_index=True))


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    a = p.parse_args()
    seal(trial(a.base), a.base / "trial")
