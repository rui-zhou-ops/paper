"""Node 12. Offline assignment, on the original SORT30 event universe."""

import argparse
from pathlib import Path

from study import FOLD, HERE, datasets, np, pd, probability
from scipy.optimize import Bounds, LinearConstraint, milp

from allocation_audit import assess
from neighbor_value import verified_replies
from replay_review import require

EVENT = ["seq", "start", "new"]
PAIR = EVENT + ["old"]
LABELS = ("correct", "wrong", "unknown", "returns")
PRIORITIES = [
    ("issue_first", "bad_late", False),
    ("low_score", "score", True),
    ("issue_early", "bad_early", False),
]
POLICIES = {
    "primary": (10, 0.10, "late"),
    "unit": (0, 0.10, "late"),
    "loss5": (5, 0.10, "late"),
    "loss20": (20, 0.10, "late"),
    "cap05": (10, 0.05, "late"),
    "cap075": (10, 0.075, "late"),
    "early": (10, 0.10, "early"),
}
AUDIT = ("fixed2", "score657", "primary", "cap05", "cap075")


def matrices():
    # datasets() constructs feature arrays by whitelist. Match the *same pair*
    # at 10 extra frames; no reselection and no use of its audit label.
    raw, _, x = datasets("SORT30")
    two = raw.delay.eq(2).to_numpy()
    ten = raw.delay.eq(10).to_numpy()
    keys = raw.loc[two, PAIR + ["audit"]].reset_index(drop=True)
    ix = pd.MultiIndex.from_frame(raw.loc[ten, PAIR])
    matches = ix.get_indexer(pd.MultiIndex.from_frame(keys[PAIR]))
    missing = matches < 0
    future = x[ten][matches].copy()
    future[missing] = 0
    return keys, {"early": x[two], "late": np.column_stack([x[two], future, missing])}


def fit_risks(keys, features):
    """Train with other video groups only. All two-frame pairs are scored."""
    group = keys.seq.str[:3].map(FOLD).to_numpy(int)
    require(set(group) == set(range(5)), "Expected five folds")
    known = keys.audit.isin(["correct", "wrong"]).to_numpy()
    same = keys.audit.eq("correct").to_numpy()
    bad = keys.audit.isin(["wrong", "returns"]).to_numpy()
    scores = keys[PAIR].copy()
    for name, x in features.items():
        r, w = np.full(len(keys), np.nan), np.full(len(keys), np.nan)
        for k in range(5):
            test = group == k
            g = probability(x, known, ~test, test)
            q = probability(x, same, ~test & known, test)
            r[test] = 1 - g * q
            w[test] = np.minimum(r[test], probability(x, bad, ~test, test))
        require(((0 <= w) & (w <= r) & (r <= 1)).all(), "Invalid risks")
        scores["risk_" + name], scores["bad_" + name] = r, w
    return scores


def population(top, scores):
    """Reproduce node 10's candidate restriction, without the 657 truncation."""
    require(
        "audit" not in top and "audit" not in scores, "Policy input contains labels"
    )
    events = top.loc[top.delay == 0, EVENT].copy()
    require(
        len(events) == 3356 and not events.duplicated().any(), "Event roster changed"
    )
    selected = top.loc[top.delay == 2, PAIR + ["score", "identity"]]
    ranked = selected.sort_values(
        ["score", *EVENT], ascending=[False, True, True, True]
    )
    eligible = ranked.drop_duplicates(["seq", "old"]).query(
        "score>=0.4 & identity>=0.95"
    )
    pool = eligible.merge(scores, on=PAIR, validate="one_to_one")
    require(len(pool) == len(eligible) == 1362, "Node 10 candidate set mismatch")
    return events, pool


def optimize(risk, bad, cost, cap):
    """Maximize avoided review minus expected auto-error cost for one video."""
    r, w = np.asarray(risk, float), np.asarray(bad, float)
    require(
        r.shape == w.shape
        and ((0 <= w) & (w <= r) & (r <= 1)).all()
        and 0 <= cap <= 1
        and cost >= 0,
        "Invalid optimization inputs",
    )
    value = 1 - cost * w
    if not len(r) or np.min(r) > cap:
        return np.zeros(len(r), bool)
    if cost == 0:
        # The k safest candidates minimize risk among all sets of size k.
        order = np.argsort(r, kind="stable")
        take = np.zeros(len(r), bool)
        take[order] = np.cumsum(r[order] - cap) <= 1e-12
        return take
    result = milp(
        -value,
        integrality=np.ones(len(r)),
        bounds=Bounds(0, 1),
        constraints=LinearConstraint((r - cap) * 1e5, -np.inf, 0),
        options={"mip_rel_gap": 0.0},
    )
    require(result.success and result.mip_gap <= 1e-7, "MILP optimum not established")
    take = result.x > 0.5
    require(
        np.sum(r[take] - cap) <= 1e-9 and abs(result.fun + value[take].sum()) < 1e-6,
        "Invalid integer solution",
    )
    return take


def assign(pool):
    require("audit" not in pool, "No evaluation labels allowed")
    menus = {"score657": pool.head(657)}
    for name, (cost, cap, stage) in POLICIES.items():
        chosen = []
        for _, video in pool.groupby("seq"):
            take = optimize(video["risk_" + stage], video["bad_" + stage], cost, cap)
            chosen.append(video[take])
        menus[name] = pd.concat(chosen)
    quotas = menus["primary"].seq.value_counts()
    for name, rank in [
        ("score_matched", pool),
        ("risk_matched", pool.sort_values(["risk_late", *EVENT])),
    ]:
        mask = rank.groupby("seq").cumcount() < rank.seq.map(quotas).fillna(0)
        menus[name] = rank[mask]
    return menus


def fixed(scores):
    base = pd.read_csv(
        HERE.parent / "results/SORT30_decisions.csv.gz",
        usecols=PAIR + ["decision", "method"],
    )
    d = base.query("method=='fixed2' and decision=='accept'")[PAIR]
    selected = d.merge(scores, on=PAIR, validate="one_to_one")
    require(len(selected) == len(d) == 497, "Historical fixed-two decision mismatch")
    return selected


def measure(events, chosen, keys, name):
    """Reference outcomes are joined only after selection."""
    require(
        not chosen.duplicated(EVENT).any()
        and not chosen.duplicated(["seq", "old"]).any(),
        "Conflicting assignment",
    )
    stage = POLICIES.get(name, (None, None, "late"))[-1]
    pairs = chosen.merge(keys, on=PAIR, validate="one_to_one")
    require(len(pairs) == len(chosen), "Invalid assignment")
    rows = []
    for seq, n in events.groupby("seq").size().items():
        sub = pairs[pairs.seq == seq]
        rows.append(
            dict(
                strategy=name,
                seq=seq,
                events=n,
                auto=len(sub),
                manual=n - len(sub),
                predicted_failures=sub["risk_" + stage].sum(),
                predicted_issues=sub["bad_" + stage].sum(),
                **{s: int(sub.audit.eq(s).sum()) for s in LABELS},
            )
        )
    table = pd.DataFrame(rows)
    require(
        table.auto.sum() == len(chosen)
        and (table[list(LABELS)].sum(axis=1) == table.auto).all(),
        "Reference accounting mismatch",
    )
    return table


def decorate(frame):
    d = frame.copy()
    den = d.auto.replace(0, np.nan)
    d["strict"] = (d.auto - d.correct) / den
    d["predicted"] = d.predicted_failures / den
    d["wrong_known"] = d.wrong / (d.wrong + d.correct).replace(0, np.nan)
    d["loss10"] = d.manual + 10 * (d.wrong + d.returns)
    d["under10"] = (d.auto > 0) & (d.strict <= 0.10)
    return d


def sensitivity(table):
    data = table[table.strategy.isin(["primary", "fixed2"])].copy()
    data["prefix"] = data.seq.str[:3]
    main = data[data.strategy == "primary"].groupby("prefix").sum(numeric_only=True)
    fixed_counts = data[data.strategy == "fixed2"].groupby("prefix").manual.sum()
    require(main.index.equals(fixed_counts.index) and len(main) == 9, "Prefix mismatch")
    idx = np.random.default_rng(6030).integers(9, size=(5000, 9))

    def sums(v):
        return v.to_numpy()[idx].sum(axis=1)

    den = sums(main.auto)
    ok = den > 0
    risk = (den - sums(main.correct))[ok] / den[ok]
    reduction = 1 - sums(main.manual) / sums(fixed_counts)
    return pd.DataFrame(
        [
            dict(
                metric=k,
                draws=len(v),
                p025=np.quantile(v, 0.025),
                p975=np.quantile(v, 0.975),
            )
            for k, v in [("risk", risk), ("manual_reduction", reduction)]
            if len(v)
        ]
    )


def priority_checks(pool, keys):
    """Post-hoc diagnostic. No human response is inferred on this larger set."""
    rows = []
    for rule, col, ascending in PRIORITIES:
        ranked = pool.sort_values(
            [col, *EVENT], ascending=[ascending, True, True, True]
        )
        for n in (100, 200, len(pool)):
            z = ranked.head(n).merge(keys, on=PAIR, validate="one_to_one")
            issue = z.audit.isin(["wrong", "returns"])
            rows.append(
                dict(
                    priority=rule,
                    n=n,
                    issues=int(issue.sum()),
                    unresolved=int(z.audit.eq("unknown").sum()),
                    strict_fails=int(z.audit.ne("correct").sum()),
                )
            )
    return pd.DataFrame(rows)


def budget_diagnostic(ranked_pool, keys):
    """Post-hoc feasibility: which strict failures leave the 657-item pool?

    The lookup of strict labels below scores a full prefix curve. Never use
    this curve to set a threshold for the videos on which it was evaluated.
    """
    rows = []
    for rule, col, ascending in PRIORITIES + [("strict_first", "risk_late", False)]:
        ranked = ranked_pool.sort_values(
            [col, *EVENT], ascending=[ascending, True, True, True]
        )
        audit = ranked.merge(keys, on=PAIR, validate="one_to_one").audit
        require(len(audit) == 657, "Reference set mismatch")
        for n in range(160):
            kept = audit.iloc[n:]
            failures = int(kept.ne("correct").sum())
            rows.append(
                dict(
                    priority=rule,
                    sent_back=n,
                    manual=2699 + n,
                    remaining=len(kept),
                    strict_fails=failures,
                    issues=int(kept.isin(["wrong", "returns"]).sum()),
                    strict=failures / len(kept),
                    gap_to_target=failures - len(kept) // 10,
                )
            )
    return pd.DataFrame(rows)


def human_review(review, top, scores, keys, pool):
    """Direct evidence only on the historical 400 active queries."""
    replies = verified_replies(review, top)
    unique = pd.read_csv(review, encoding="utf-8-sig", keep_default_na=False)
    q = unique.loc[unique.status.eq("queried")].rename(columns={"sequence": "seq"})
    q = q[PAIR + ["answer", "view_ms"]].merge(scores, on=PAIR, validate="one_to_one")
    q = q.merge(
        top.loc[top.delay.eq(2), PAIR + ["score"]], on=PAIR, validate="one_to_one"
    )
    require(
        len(q) == len(replies) == 400 and q.view_ms.gt(0).all(),
        "Incomplete real timing",
    )
    require(
        all(replies[r.seq, r.new] == r.answer for r in q.itertuples()),
        "Answer mismatch",
    )
    rows, timing = [], []
    for rule, col, ascending in PRIORITIES:
        ranked = q.sort_values([col, *EVENT], ascending=[ascending, True, True, True])
        counts = (100, 200, 400) if rule != "issue_early" else ()
        for n in counts:
            z = ranked.head(n).merge(keys, on=PAIR, validate="one_to_one")
            issue = z.audit.isin(["wrong", "returns"])
            flag = z.answer.ne("same")
            require(len(z) == n, "Missing historical target")
            rows.append(
                dict(
                    priority=rule,
                    n=n,
                    view_share=z.view_ms.sum() / q.view_ms.sum(),
                    **{s: int(z.audit.eq(s).sum()) for s in LABELS},
                    different=z.answer.eq("different").sum(),
                    uncertain=z.answer.eq("uncertain").sum(),
                    flagged_issues=(flag & issue).sum(),
                    approved_issues=(~flag & issue).sum(),
                    flagged_correct=(flag & z.audit.eq("correct")).sum(),
                    flagged_unknown=(flag & z.audit.eq("unknown")).sum(),
                )
            )
        # Charge a complete prefix. No task is skipped to make the next one fit.
        elapsed = ranked.view_ms.cumsum() / ranked.view_ms.sum()
        for budget in (0.10, 0.25, 1 / 3, 0.50, 1.0):
            sample = ranked[elapsed <= budget]
            z = sample.merge(keys, on=PAIR, validate="one_to_one")
            issue = z.audit.isin(["wrong", "returns"])
            timing.append(
                dict(
                    priority=rule,
                    budget=budget,
                    n=len(sample),
                    issues=int(issue.sum()),
                    flagged_issues=int((issue & z.answer.ne("same")).sum()),
                    extra_flags=int((~issue & z.answer.ne("same")).sum()),
                )
            )
    # Check whether detected cases actually belong to the assignment pool.
    full = q.merge(keys, on=PAIR, validate="one_to_one")
    overlap = full.merge(pool[PAIR], on=PAIR, validate="one_to_one")
    # Subtract the historical pairs by full key, without inspecting their answers.
    other = pool.merge(
        q[PAIR], on=PAIR, how="left", indicator=True, validate="one_to_one"
    )
    other = other.loc[other._merge == "left_only", pool.columns]
    require(len(other) + len(overlap) == len(pool), "Incorrect historical overlap")
    bad = full[full.audit.isin(["wrong", "returns"])]
    support = pd.DataFrame(
        [
            dict(
                queries=len(full),
                issue_videos=bad.seq.nunique(),
                issue_prefixes=bad.seq.str[:3].nunique(),
                issue_different=int(bad.answer.eq("different").sum()),
                eligible_queries=len(overlap),
                eligible_issues=int(overlap.audit.isin(["wrong", "returns"]).sum()),
            )
        ]
    )
    return (
        pd.DataFrame(rows),
        pd.DataFrame(timing),
        support,
        priority_checks(other, keys),
    )


def analyze(review=None):
    top = pd.read_csv(HERE / "results/SORT30_top.csv.gz")
    keys, features = matrices()
    scores = fit_risks(keys, features)
    events, pool = population(top.drop(columns="audit"), scores)
    menus = {"fixed2": fixed(scores), **assign(pool)}
    rows = [measure(events, d, keys, k) for k, d in menus.items()]
    table = pd.concat(rows, ignore_index=True)
    summary = decorate(
        table.groupby("strategy", sort=False).sum(numeric_only=True).reset_index()
    )
    table = decorate(table)
    summary["saved_vs_fixed"] = 2859 - summary.manual
    summary["both"] = summary.under10 & summary.manual.lt(2859)
    audit = [
        dict(
            strategy=r.strategy,
            **assess(r.auto, r.predicted_failures, r.auto - r.correct, r.events),
        )
        for r in summary.itertuples()
        if r.strategy in AUDIT
    ]
    outputs = {
        "summary": summary,
        "videos": table,
        "checks": pd.DataFrame(audit),
        "sensitivity": sensitivity(table),
        "priority_posthoc": priority_checks(pool, keys),
        "budget_posthoc": budget_diagnostic(menus["score657"], keys),
    }
    if review:
        (
            outputs["human"],
            outputs["time_posthoc"],
            outputs["support_posthoc"],
            outputs["unasked_posthoc"],
        ) = human_review(review, top, scores, keys, pool)
    return outputs


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--review",
        type=Path,
        help="Optional original private export for human-only table",
    )
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.out.exists():
        p.error("Choose a fresh directory")
    results = analyze(args.review)
    args.out.mkdir(parents=True, exist_ok=False)
    for name, df in results.items():
        df.to_csv(
            args.out / f"allocation_{name}.csv",
            index=False,
            mode="x",
            lineterminator="\n",
            float_format="%.10g",
        )
        if name not in ("videos", "budget_posthoc"):
            print(df.to_string(index=False))
