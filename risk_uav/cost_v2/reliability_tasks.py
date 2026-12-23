"""Frozen pair trial and deadline-constrained manual scheduling with historical prices."""

from argparse import ArgumentParser
from pathlib import Path
from reliability_freeze import (
    PUBLIC,
    BEFORE,
    frozen,
    read_locked,
    seal,
    EVENT,
    PAIR,
    pd,
    np,
    require,
)
from unify_observed import verify
from unify_trial import assign, packing


def prices(base, *, aggregate=False):
    # Group totals (ms) from the 16 single decisions, never per-page times.
    rate = (67090 / 10 / 1000, 39589 / 6 / 1000)
    if not aggregate:
        b = base.parent / "node18"
        old = verify(b, b / "node18-review.html", b / "node18-review.json")
        old = old[old.ui == "single"].copy()
        by = old.groupby(old.focus.gt(0)).active
        require(
            by.size().tolist() == [10, 6] and by.sum().tolist() == [67090, 39589],
            "Wrong timing cohort",
        )
        rate = tuple(by.mean() / 1000)
    ref = (
        pd.read_csv(BEFORE / "overlap.csv")
        .query("group=='suspect' and seq=='total'")
        .iloc[0]
    )
    return *rate, (ref.same + ref.different) / ref.pairs


def budget(t, price, *, ticks_per_ms=30, caps=None):
    link, dup, observability = price
    scale = ticks_per_ms * 1000
    require(
        all(abs(rate * scale - round(rate * scale)) < 1e-7 for rate in (link, dup)),
        "Inexact timer scale",
    )
    x = t["review"].merge(t["scores"], on=PAIR, validate="one_to_one")
    a = x.sort_values(
        [*EVENT, "calibrated_p", "old"], ascending=[True, True, True, False, True]
    ).drop_duplicates(EVENT)
    jobs = []
    for r in a.itertuples():
        q = r.calibrated_known
        jobs.append(
            dict(
                seq=r.seq,
                i=r.new,
                j=r.old,
                role="link",
                price=link,
                score=r.score,
                prob=r.calibrated_p,
                q=q,
            )
        )
    for r in t["overlap"].query("suspect").itertuples():
        jobs.append(
            dict(
                seq=r.seq,
                i=r.a,
                j=r.b,
                role="overlap",
                price=dup,
                score=r.peak,
                prob=observability * r.peak,
                q=observability,
            )
        )
    pool = pd.DataFrame(jobs)
    pool["risk"] = 1 - pool.prob
    pool["uncertainty"] = 4 * pool.prob * (1 - pool.prob)
    pool["value"] = (
        4 * pool.prob * (1 - (pool.prob / pool.q.where(pool.q > 0)).fillna(0))
    )
    pool["low"] = 1 - pool.score
    result = []
    for s, d in pool.groupby("seq"):
        slots = [(r.i, r.j) for r in d.itertuples()]
        for pct in [10, 20, 30]:
            cap = int(d.price.sum() * 1000 * pct / 100)
            if caps is not None:
                cap = caps[s, pct]
            for name in ["low", "risk", "uncertainty", "value", "ratio"]:
                if name == "ratio":
                    ids = []
                    used = set()
                    spent = 0
                    for i in np.argsort(-(d.value / d.price).to_numpy(), kind="stable"):
                        cost = int(round(d.iloc[i].price * scale))
                        if (
                            not set(slots[i]) & used
                            and spent + cost <= ticks_per_ms * cap
                        ):
                            ids.append(i)
                            used.update(slots[i])
                            spent += cost
                else:
                    ids = packing(
                        slots,
                        np.rint(d.price.to_numpy() * scale),
                        ticks_per_ms * cap,
                        d[name].to_numpy(),
                    )
                result.append(d.iloc[ids].assign(pct=pct, method=name, cap_ms=cap))
    return pool, pd.concat(result, ignore_index=True)


def design(jobs):
    rng = np.random.default_rng(1901)
    candidates = []
    slots = []
    weights = []
    for (s, kind), g in jobs.groupby(["seq", "kind"]):
        pool = list(g.sort_values(["value", "target", "a", "b"]).itertuples())
        for k, a in enumerate(pool):
            for b in pool[k + 1 : k + 13]:
                ids = {a.target, a.a, a.b, b.target, b.a, b.b}
                if len(ids) != 6:
                    continue
                candidates.append((a, b))
                slots.append([(s, i) for i in sorted(ids)])
                # Higher joint scores make stable positive controls more likely.
                weights.append(
                    10000
                    + a.value
                    + b.value
                    - abs(a.value - b.value)
                    + 0.5 * (kind != "link")
                )
    take = packing(slots, np.ones(len(slots)), 8, weights)
    require(len(take) > 0, "No matched comparisons")
    blocks = []
    for pair, j in enumerate(take, 1):
        for task, ui in zip(candidates[j], rng.permutation(["repeat", "reuse"])):
            group = []
            for pos, idx in enumerate(rng.permutation([0, 1]), 1):
                other, focus = [(task.a, task.af), (task.b, task.bf)][idx]
                group.append(
                    dict(
                        pair=pair,
                        ui=ui,
                        position=pos,
                        seq=task.seq,
                        kind=task.kind,
                        target=task.target,
                        other=other,
                        focus=focus,
                        rank=1,
                    )
                )
            blocks.append(group)
    rows = []
    for k in rng.permutation(len(blocks)):
        for r in blocks[k]:
            rows.append(dict(item=len(rows) + 1, **r))
    return pd.DataFrame(rows)


def read_trial(base):
    return read_locked(base / "trial", PUBLIC / "trial")


def freeze(base, t, *, aggregate=False):
    jobs, counts = assign(
        base, {**t, "review": t["review"].rename(columns={"calibrated_p": "unify_p"})}
    )
    trial = design(jobs)
    price = prices(base, aggregate=aggregate)
    print("active single prices", price)
    pool, allocation = budget(t, price)
    print(trial.groupby(["kind", "ui"]).size(), len(trial))
    return dict(jobs=jobs, counts=counts, trial=trial, pool=pool, allocation=allocation)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument(
        "--aggregate",
        action="store_true",
        help="Use the published node 18 group totals to replay the allocation",
    )
    a = p.parse_args()
    seal(freeze(a.base, frozen(a.base), aggregate=a.aggregate), a.base / "trial")
