"""Node 14: group-held predictions, conflict-aware decisions and manual queues."""

import argparse
import json
from pathlib import Path

from separation import (
    HERE,
    FOLD,
    RES,
    PAIR,
    EVENT,
    np,
    pd,
    require,
    datasets,
    original_scores,
    estimates,
    fixed_external,
    automatic,
    optimize,
    digest,
    ranked,
    unlabeled,
    probability,
)
from allocation import verified_replies
from strata_front import VIDEOS

GROUP = ["seq", "old"]
ROLES = ("C", "L", "H")
METHODS = ("low_score", "strict", "node12", "node13", "layer_score", "free", "strata")
SCENARIOS = {"primary": (2, 20), "equal": (1, 20), "small": (2, 10), "large": (2, 30)}
AUTO14 = (
    "fixed2",
    "legacy",
    "fixed_volume",
    "score",
    "node12",
    "split",
    "unit",
    "split_error",
    "score_matched",
    "score_global",
    "risk_global",
    "protected",
    "matched14",
    "global14",
)
PUBLIC = RES / "strata"


def predict(folder, videos=VIDEOS):
    widths = {s: int((folder / s / "width.txt").read_text()) for s in videos}
    keys, geo, x = unlabeled(folder, videos, widths)
    raw, base, full = datasets("SORT30")
    folds = raw.seq.str[:3].map(FOLD).to_numpy(int)
    targets = keys.seq.str[:3].map(FOLD).to_numpy(int)
    cuts = (
        pd.read_csv(HERE.parent / "results/SORT30_result_folds.csv")
        .query("method=='fixed2' and target=='upper10'")
        .set_index("fold")
    )
    decisions = []
    for fold in sorted(set(targets)):
        fit = folds != fold
        dst = targets == fold
        z = keys.loc[dst].reset_index(drop=True)
        src = raw.loc[fit].reset_index(drop=True)
        require(not set(z.seq.str[:3]) & set(src.seq.str[:3]), "Target leakage")
        values = original_scores(src, base[fit], full[fit], z, geo[dst], x[dst])
        risks = estimates(src, full[fit], z, x[dst], True)
        # Match the original fixed-two fold-specific training and calibration.
        cal = int(cuts.loc[fold, "cal_fold"])
        require(cal == (fold + 1) % 5, "Unexpected calibration fold")
        train = fit & (folds != cal)
        g = geo[dst][z.delay.eq(2)]
        values["fold_p"] = probability(
            np.vstack([base[train], g]),
            np.r_[
                raw.loc[train, "audit"].eq("correct").to_numpy(), np.zeros(len(g), bool)
            ],
            np.arange(train.sum() + len(g)) < train.sum(),
            np.arange(train.sum() + len(g)) >= train.sum(),
        )
        values["cut"] = cuts.loc[fold, "q"]
        decisions.append(values.merge(risks, on=PAIR, validate="one_to_one"))
    table = pd.concat(decisions, ignore_index=True)
    require(len(table) == keys.delay.eq(2).sum(), "Lost predictions")
    counts = keys[keys.delay.eq(0)].groupby("seq").new.nunique()
    roster = pd.DataFrame(
        [
            dict(
                seq=s,
                frames=n,
                width=widths[s],
                fold=FOLD[s[:3]],
                events=counts.get(s, 0),
                frames_sha256=(folder / s / "frames.sha256").read_text(),
                **{
                    f + "_sha256": digest(folder / s / (f + ".txt"))
                    for f in ("sort", "detections", "byte")
                }
            )
            for s, n in videos.items()
        ]
    )
    return table, roster


def structure(raw):
    require("audit" not in raw and not raw.duplicated(PAIR).any(), "Invalid candidates")
    ordered = raw.sort_values(
        [*EVENT, "score", "old"], ascending=[True, True, True, False, True]
    )
    p = ranked(ordered.drop_duplicates(EVENT), "score").reset_index(drop=True)
    by = p.groupby(GROUP)
    p["winner"] = by.new.transform("first")
    p["winrisk"] = by.risk.transform("first")
    c = p.new.ne(p.winner)
    p["role"] = np.where(c, "C", np.where(p.score < 0.25, "L", "H"))
    p["value"] = np.where(
        c, (1 - p.risk) * p.winrisk, np.where(p.role.eq("L"), p.issue, p.evidence)
    )
    p["alternatives"] = np.where(c, 1 - p.risk, 0.0)
    p["guard"] = (p.risk + p.groupby(GROUP).alternatives.transform("sum")).clip(upper=1)
    p["eligible"] = ~c & (p.score >= 0.4) & (p.identity >= 0.95)
    p["schedulable"] = ~c
    idx = ranked(p[c], "value").drop_duplicates(GROUP).index
    p.loc[idx, "schedulable"] = True
    return p


def decide(raw, p, n):
    fixed, _ = fixed_external(raw, n)
    legacy = automatic(p[p.role == "H"], fixed, n).replace(
        {"method": {"fixed2": "legacy"}}
    )
    r = raw.sort_values(
        [*EVENT, "fold_p", "old"], ascending=[True, True, True, False, True]
    ).drop_duplicates(EVENT)
    original = (
        r[r.fold_p >= r.cut]
        .sort_values(
            ["seq", "start", "fold_p", "new"], ascending=[True, True, False, True]
        )
        .drop_duplicates(GROUP)
    )
    q = p[p.eligible]
    picks = []
    for _, v in q.groupby("seq"):
        mask = optimize(v.guard, v.issue + 0.1 * v.evidence, 10, 0.1)
        picks.extend(v.index[mask])
    t = q.loc[picks]
    quotas = t.seq.value_counts()
    matched = q[q.groupby("seq").cumcount() < q.seq.map(quotas).fillna(0)]
    selected = {
        "fixed2": original,
        "protected": t,
        "matched14": matched,
        "global14": q.head(len(t)),
    }
    return pd.concat(
        [legacy] + [d[PAIR].assign(method=m) for m, d in selected.items()],
        ignore_index=True,
    )


def manual(p, auto):
    a = auto[auto.method.eq("protected")]
    chosen = pd.MultiIndex.from_frame(p[PAIR]).isin(pd.MultiIndex.from_frame(a[PAIR]))
    require(
        chosen.sum() == len(a) and p.loc[chosen, "eligible"].all(),
        "Unexpected acceptance",
    )
    return p[~chosen].copy()


def utilities(v):
    # Baselines get exactly the same triage options and budget.
    w = np.maximum(v.issue, v.evidence)
    old = np.maximum(v.old_issue, v.old_risk - v.old_issue)
    signal = np.where(v.role.eq("C"), v.score, -v.score)
    pct = (
        pd.Series(signal, index=v.index).groupby(v.role).rank(pct=True, method="first")
    )
    return {
        "low_score": 1 - v.score,
        "strict": v.risk,
        "node12": old,
        "node13": w,
        "layer_score": pct,
        "free": v.value,
        "strata": v.value,
    }


def allocate(v, utility, weight, percent, protect=True):
    """Exact binary knapsack by one enumeration over the number of cheap jobs.

    Reserve the top lower-bound prefix per role, then for a fixed number of L
    tasks take the best remaining C/H tasks. All utilities are nonnegative.
    """
    require(
        "audit" not in v and v.index.is_unique and v.role.isin(ROLES).all(),
        "Invalid priority pool",
    )
    gain = np.asarray(utility, float)
    require(np.isfinite(gain).all() and (gain >= 0).all() and weight >= 1, "Bad gain")
    order = np.argsort(-gain, kind="stable")
    roles = v.role.to_numpy()
    cost = np.where(roles == "L", 1, weight)
    cap = int(cost.sum()) * percent // 100
    reserved = np.zeros(len(v), bool)
    if protect:
        for role in ROLES:
            items = order[roles[order] == role]
            reserved[items[: len(items) // 10]] = True
    left = cap - int(cost[reserved].sum())
    require(left >= 0, "Floor exceeds budget")
    order = order[~reserved[order]]
    cheap = order[roles[order] == "L"]
    other = order[roles[order] != "L"]
    i = np.arange(min(left, len(cheap)) + 1)
    j = np.minimum(len(other), (left - i) // weight)
    g = np.r_[0, gain[cheap].cumsum()][i] + np.r_[0, gain[other].cumsum()][j]
    b = np.argmax(g)
    take = np.r_[np.flatnonzero(reserved), cheap[: i[b]], other[: j[b]]]
    require(cost[take].sum() <= cap, "Budget exceeded")
    return v.index[take], cap


def queues(m):
    out = []
    for _, v in m[m.schedulable].groupby("seq"):
        for method, u in utilities(v).items():
            for scenario, (w, b) in SCENARIOS.items():
                ix, cap = allocate(v, u, w, b, method != "free")
                sub = v.loc[ix, PAIR + ["role"]]
                out.append(
                    sub.assign(
                        scenario=scenario,
                        method=method,
                        cap=cap,
                        units=np.where(sub.role.eq("L"), 1, w),
                    )
                )
    return pd.concat(out, ignore_index=True)


def pilot(m):
    """Pair within video by expected utility without sharing a track in the pilot."""
    rng = np.random.default_rng(1406)
    used = set()
    rows = []
    for role in ROLES:
        cohort = m[m.schedulable & m.role.eq(role)]
        count = 0
        while count < 6:
            before = count
            for seq in rng.permutation(sorted(cohort.seq.unique())):
                v = ranked(cohort[cohort.seq.eq(seq)], "value")

                def tracks(r):
                    return {(seq, k) for k in [r.old, r.new, r.winner]}

                live = [r for r in v.itertuples() if not tracks(r) & used]
                options = [
                    (a, b)
                    for i, a in enumerate(live)
                    for b in live[i + 1 :]
                    if not tracks(a) & tracks(b)
                ]
                if not options:
                    continue
                a, b = min(options, key=lambda pair: abs(pair[0].value - pair[1].value))
                arms = rng.permutation(["full", "staged"])
                for r, arm in zip([a, b], arms):
                    used.update(tracks(r))
                    rows.append(
                        dict(
                            seq=seq,
                            old=r.old,
                            new=r.new,
                            start=r.start,
                            winner=r.winner,
                            role=role,
                            pair=role + str(count + 1),
                            arm=arm,
                            swap=int(rng.integers(2)) if role == "C" else 0,
                        )
                    )
                count += 1
                if count == 6:
                    break
            if count == before:
                break
    q = pd.DataFrame(rows).iloc[rng.permutation(len(rows))].reset_index(drop=True)
    q.insert(0, "item", np.arange(len(q)) + 1)
    return q


def history(review):
    top = pd.read_csv(RES / "SORT30_top.csv.gz")
    verified_replies(review, top)
    q = pd.read_csv(review, encoding="utf-8-sig", keep_default_na=False)
    q = q[q.status == "queried"].rename(columns={"sequence": "seq"})
    raw, _, x = datasets("SORT30")
    source = top.loc[top.delay == 2, PAIR + ["score", "identity"]]
    risk = estimates(raw, x, raw.drop(columns="audit"), x, False)
    p = structure(source.merge(risk, on=PAIR, validate="one_to_one"))
    z = q[PAIR + ["answer", "view_ms"]].merge(p, on=PAIR, validate="one_to_one")
    require(len(z) == 400 and z.view_ms.gt(0).all(), "Incomplete historical data")
    records = []
    for role, t in [(r, z[z.role == r]) for r in ROLES] + [
        ("H_high_U", z[(z.role == "H") & (z.evidence >= 0.5)])
    ]:
        records.append(
            dict(
                role=role,
                n=len(t),
                same=t.answer.eq("same").sum(),
                different=t.answer.eq("different").sum(),
                uncertain=t.answer.eq("uncertain").sum(),
                time_share=t.view_ms.sum() / z.view_ms.sum(),
            )
        )
    return pd.DataFrame(records)


def freeze(tracks, out):
    raw, roster = predict(tracks)
    p = structure(raw)
    auto = decide(raw, p, int(roster.events.sum()))
    m = manual(p, auto)
    tables = dict(
        roster=roster, pool=p, automatic=auto, queues=queues(m), pilot=pilot(m)
    )
    out.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for key, d in tables.items():
        require("audit" not in d, "Unexpected reference")
        f = out / (key + ".csv")
        d.to_csv(f, index=False, lineterminator="\n", float_format="%.16g", mode="x")
        hashes[key] = digest(f)
    (out / "lock.json").write_text(
        json.dumps(hashes, indent=2) + "\n", encoding="ascii"
    )
    print(roster[["seq", "frames", "events", "width", "fold"]].to_string(index=False))
    print(
        auto.method.value_counts(),
        m.role.value_counts(),
        tables["pilot"].role.value_counts(),
    )


def locked(folder):
    ref = json.loads((PUBLIC / "lock.json").read_text())
    require(
        ref == json.loads((folder / "lock.json").read_text()),
        "Not the published decision set",
    )
    result = {}
    for key, expected in ref.items():
        f = folder / (key + ".csv")
        require(digest(f) == expected, "Changed decision file")
        result[key] = pd.read_csv(f)
        require("audit" not in result[key], "Labels in decisions")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tracks", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    freeze(a.tracks, a.out)
