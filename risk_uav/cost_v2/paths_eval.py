"""Evaluate node 15 choices after publication of the decision receipt."""

from argparse import ArgumentParser
from pathlib import Path
from itertools import product

from paths_freeze import locked
from paths_front import VIDEOS
from paths_structure import structural, dual_summary, supported
from paths_opt import PATHS, POLICIES, SCENARIOS, prices, members
from strata import AUTO14, PAIR, require, pd, np
from strata_eval import evaluate
from separation_eval import held_reference


def automatic(t, labels, ends, extra=()):
    idx = supported(ends)
    graph = t["graph"].merge(labels, on=PAIR, validate="one_to_one")
    d = t["automatic"].merge(graph, on=PAIR, validate="many_to_one", how="left")
    require(
        len(graph) == len(labels) == len(t["graph"]) and d.audit.notna().all(),
        "Missing outcome",
    )
    rows = []
    for m, r in product(
        (*AUTO14, *PATHS, "vol_id", "vol_path", *extra), t["roster"].itertuples()
    ):
        v = d[(d.method == m) & (d.seq == r.seq)]
        loss = (1 - v.p) if m in ("identity_only", "vol_id") else v.g
        if m in ("path", "identity_only", "greedy") and len(v):
            require(
                v.live.all() and loss.max() <= 0.20000001 and loss.mean() <= 0.10000001,
                "Risk constraint failed",
            )
        rows.append(
            dict(
                method=m,
                seq=r.seq,
                events=r.events,
                auto=len(v),
                manual=r.events - len(v),
                predicted=loss.sum(),
                **{
                    s: int(v.audit.eq(s).sum())
                    for s in ("correct", "unknown", "wrong", "returns")
                },
                **structural(v, r.seq, ends, idx)
            )
        )
    by = pd.DataFrame(rows)
    agg = by.groupby("method", sort=False).sum(numeric_only=True).reset_index()
    for q in (by, agg):
        require(
            q.auto.eq(q.correct + q.unknown + q.wrong + q.returns).all(),
            "Outcome mismatch",
        )
        n = q.auto.replace(0, np.nan)
        q["strict"] = 1 - q.correct / n
        q["wrong_known"] = q.wrong / (q.wrong + q.correct).replace(0, np.nan)
        q["direct_supported"] = q.correct - q.skip
        q["mean_loss"] = q.pop("predicted") / n
        for base in ("fixed2", "score", "protected"):
            ref = q[q.method == base]
            count = (
                q.seq.map(ref.set_index("seq").manual)
                if "seq" in q
                else ref.manual.iloc[0]
            )
            q["saved_vs_" + base] = count - q.manual
        q["both"] = (q.auto > 0) & (q.strict <= 0.10) & (q.saved_vs_fixed2 > 0)
    return agg, by


def audit_jobs(jobs, labels, ends):
    index = {(r.seq, r.old, r.new): r.audit for r in labels.itertuples()}

    def count(r):
        a = index[r.seq, r.old, r.a]
        b = index[r.seq, r.old, r.b] if r.b != -1 else None
        wrong = sum(k in ("wrong", "returns") for k in (a, b))
        dual = int(a == b == "correct")
        order = dual and index.get((r.seq, r.a, r.b)) == "correct"
        uncertain = int("unknown" in (a, b))
        return wrong, dual, int(order), uncertain

    data = jobs.copy()
    data[["wrong", "both", "bridge", "uncertain"]] = [
        count(r) for r in jobs.itertuples()
    ]
    data["hits"] = data.wrong + data.both
    return data


def priorities(t, labels, ends):
    jobs = audit_jobs(t["jobs"], labels, ends)
    plan = t["plan"]
    keys = ["seq", "old", "a", "b", "role"]
    selected = plan.merge(
        jobs[keys + ["wrong", "both", "bridge", "uncertain", "hits"]],
        on=keys,
        validate="many_to_one",
        how="left",
    )
    require(selected.hits.notna().all(), "Out of pool")
    rows = []
    for r, scenario, m in product(t["roster"].itertuples(), SCENARIOS, POLICIES):
        z = selected[
            (selected.seq == r.seq)
            & (selected.scenario == scenario)
            & (selected.method == m)
        ]
        used = [k for row in z.itertuples() for k in members(row)]
        require(len(set(used)) == len(used), "Repeated track")
        arm, budget = SCENARIOS[scenario]
        price = prices(arm)
        sub = jobs[jobs.seq == r.seq]
        singles = sub[sub.b == -1]
        full = singles.role.map(price).sum()
        cap = full * budget // 100
        cost = z.role.map(price)
        require(
            z.cap.eq(cap).all() and z.cost.eq(cost).all() and cost.sum() <= cap,
            "Budget mismatch",
        )
        n_auto = (
            (t["automatic"].method == "path") & (t["automatic"].seq == r.seq)
        ).sum()
        rows.append(
            dict(
                seq=r.seq,
                scenario=scenario,
                method=m,
                manual=r.events - n_auto,
                unpriced=r.events - n_auto - len(singles),
                all_single_s=full / 12000,
                cap_s=cap / 12000,
                spent_s=cost.sum() / 12000,
                questions=len(z),
                relations=len(z) + (z.role == "C").sum(),
                deferred=r.events - n_auto - len(z) - (z.role == "C").sum(),
                expected=(z.issue + z.dual).sum(),
                **{k: z.role.eq(k).sum() for k in "CLH"},
                **{
                    k: z[k].sum()
                    for k in ["wrong", "both", "bridge", "hits", "uncertain"]
                }
            )
        )
    by = pd.DataFrame(rows)
    agg = (
        by.groupby(["scenario", "method"], sort=False)
        .sum(numeric_only=True)
        .reset_index()
    )
    for a in (by, agg):
        a["s_per_hit"] = a.spent_s / a.hits.replace(0, np.nan)
    return agg, by


def run(t, tracks, archive):
    ends = {}
    labels = held_reference(t["roster"], tracks, archive, VIDEOS, endpoints=ends)
    old = evaluate(t, labels)
    auto, by = automatic(t, labels, ends)
    for k in ("auto", "manual", "correct", "unknown", "wrong", "returns"):
        require(
            auto.set_index("method").loc[list(AUTO14), k].tolist()
            == old["automatic"][k].tolist(),
            "Changed legacy comparator",
        )
    dual = dual_summary(
        t["pool"], labels, ends, t["automatic"][t["automatic"].method == "path"]
    )
    prior, per = priorities(t, labels, ends)
    return dict(
        automatic=auto,
        auto_by_video=by,
        dual_by_video=dual,
        priority=prior,
        priority_by_video=per,
        legacy_priority=old["priority"],
    )


def write(results, out):
    out.mkdir(parents=True, exist_ok=False)
    for name, d in results.items():
        d.to_csv(
            out / (name + ".csv"),
            mode="x",
            lineterminator="\n",
            index=False,
            float_format="%.10g",
        )


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for key in ("locked", "tracks", "toolkit-zip", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    a = parser.parse_args()
    write(run(locked(a.locked), a.tracks, a.toolkit_zip), a.out)
