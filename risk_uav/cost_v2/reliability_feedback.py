"""Exploratory diagnostics after real node 19 judgments. No new automatic decisions."""

from argparse import ArgumentParser
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from reliability_observed import verify, frozen, Checked, np, pd, write, require, assess
from reliability_fusion import alternatives
from reliability_tasks import budget, prices
from reliability_eval import policy
from unify_identity import resolve
from unify_eval import reference, geometry, coeval, tracks, fuse, load_tracks
from unify_diagnosis import changed


def timing(v):
    rows = []
    good = v.groupby("pair").valid.agg(lambda s: s.eq("vehicle").all())
    for cohort, q in [
        ("all", v),
        ("valid_only", v[v.pair.isin(good.index[good])]),
        *v.groupby("kind"),
    ]:
        if q.empty:
            continue
        z = q.pivot(index="pair", columns=["ui", "position"], values="active")
        require(z.notna().all(axis=None), "Incomplete design")
        first = z["reuse", 1] - z["repeat", 1]
        last = z["reuse", 2] - z["repeat", 2]
        delta = last - first
        swaps = np.array(list(product([-1, 1], repeat=len(delta)))) @ delta.to_numpy()
        by = q.groupby(["seq", "ui"]).active.sum().unstack()
        rows.append(
            dict(
                cohort=cohort,
                pairs=len(z),
                videos=len(by),
                faster_videos=(by.reuse < by.repeat).sum(),
                repeat_position=q[q.ui.eq("repeat")].item.mean(),
                reuse_position=q[q.ui.eq("reuse")].item.mean(),
                both_s=(first + last).sum() / 1000,
                first_s=first.sum() / 1000,
                second_s=last.sum() / 1000,
                interaction_s=delta.sum() / 1000,
                interaction_mean_s=delta.mean() / 1000,
                interaction_faster=(delta < 0).sum(),
                interaction_swap_p=(abs(swaps) >= abs(delta.sum())).mean(),
            )
        )
    return pd.DataFrame(rows)


def retime(base, v, t):
    # Use only the repeated single-task UI. Carryover is confounded with task order.
    d = v[v.ui.eq("repeat")]
    rate = d.groupby("role").active.agg(["size", "sum", "mean"])
    require(set(rate.index) == {"link", "overlap"}, "Missing cost class")
    link = rate.loc["link", "mean"] / 1000
    dup = rate.loc["overlap", "mean"] / 1000
    unit = int(np.lcm.reduce(rate["size"].to_numpy()))
    pool, allocation = budget(
        t, (link, dup, prices(base, aggregate=True)[2]), ticks_per_ms=unit
    )
    ref, _, _, pairs, _ = assess(base, t, base, open_checked=Checked)
    return rate.reset_index().rename(
        columns={"sum": "total_ms", "mean": "mean_ms"}
    ), policy(dict(pool=pool, allocation=allocation), ref, pairs)


def summarize(base, page, answers):
    v = verify(base, page, answers)
    t = frozen(base)
    counts = Counter()
    rows = []
    scenes = []
    with Checked(base) as z:
        for s, d in v.groupby("seq"):
            r = next(r for r in t["roster"].itertuples() if r.seq == s)
            path = base / "front" / s
            gt = reference(z, r)
            by, _ = tracks(path)
            raw = load_tracks(path / "sort.txt")
            edges = set(
                map(tuple, t["attributes"].query("seq==@s")[["old", "new"]].to_numpy())
            )
            edits = defaultdict(lambda: defaultdict(list))
            for _, g in d.groupby(["pair", "ui"]):
                counts["groups"] += 1
                yes = g[g.human.eq("same")]
                no = g[g.human.eq("different")]
                counts["two_yes"] += int(len(yes) == 2)
                for state, blocks, links in resolve(
                    by,
                    list(zip(yes.target, yes.other)),
                    list(zip(no.target, no.other)),
                    edges,
                ):
                    counts[state] += 1
                    counts["adjacent"] += len(links)
                for item in yes[yes.focus.gt(0)].itertuples():
                    i, j = sorted((item.target, item.other))
                    a = t["actions"].query("seq==@s and a==@i and b==@j")
                    require(len(a) > 0, "No frozen coframes")
                    counts["approved_overlaps"] += 1
                    choices = alternatives(by, i, j, a)
                    counts["partial_or_held"] += int(a.action.eq("hold").any())
                    rows.extend(coeval(by, [i, j], gt, alternatives=choices))
                    for m, p in {**fuse(by, [i, j]), **choices}.items():
                        for f in sorted(a.t):
                            tick = edits[m][f]
                            if p[f] is not None:
                                tick.append((i, j, p[f][1]))
            for m, changes in edits.items():
                scenes.append(dict(method=m, **changed(raw, gt, changes)))
    fields = "groups two_yes proposed spatial_conflict missing_edge contradiction adjacent approved_overlaps partial_or_held".split()
    rate, allocation = retime(base, v, t)
    return dict(
        sensitivity=timing(v),
        identity=pd.DataFrame([{k: counts[k] for k in fields}]),
        geometry=geometry(pd.DataFrame(rows)),
        scene=pd.DataFrame(scenes).groupby("method", as_index=False).sum(),
        rates=rate,
        repriced=allocation,
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "page", "answers", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    write(summarize(a.base, a.page, a.answers), a.out)
