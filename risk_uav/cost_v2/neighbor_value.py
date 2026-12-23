"""Node 11. Predict neighboring edges from verified human replies. Aggregates only."""

import argparse
from pathlib import Path

from study import FOLD, HERE, np, pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from chains import build
from feedback_ablation import compare
from replay_review import replay, require

KEY = ["seq", "start", "new", "old"]
RAW = ["gap", "geom", "forward", "reverse", "n"]
CONTEXT = ["pre_confidence", "post_confidence", "pre_support", "post_support"]
SCORES = ["observable", "identity", "score"]
ANSWERS = ["same", "different", "uncertain"]


def load_edges(top):
    """Match the original two-frame choice to its raw measurements."""
    raw = pd.read_csv(HERE.parent / "data/SORT30.csv.gz")
    ctx = pd.read_csv(HERE / "data/SORT30_context.csv.gz")
    require(raw[KEY + ["delay"]].equals(ctx[KEY + ["delay"]]), "Context mismatch")
    raw = pd.concat([raw, ctx[CONTEXT]], axis=1)
    selected = top.loc[top.delay == 2, KEY + SCORES + ["audit"]]
    joined = selected.merge(
        raw.loc[raw.delay == 2, KEY + RAW + CONTEXT + ["audit"]],
        on=KEY + ["audit"],
        validate="one_to_one",
    )
    require(len(joined) == len(selected), "Missing candidate or inconsistent reference")
    return joined.set_index(["seq", "new"], verify_integrity=True)


def verified_replies(path, top):
    form = pd.read_csv(path, encoding="utf-8-sig", keep_default_na=False)
    events, expanded, _, _ = replay(form, top)
    require(
        not expanded
        and events.status.value_counts().to_dict()
        == {"queried": 400, "individual": 2280, "suggested": 676},
        "Expected the original plain 3,356-event review",
    )
    expected = pd.read_csv(
        HERE / "results/feedback_ablation.csv", dtype={"manual": "Int64"}
    )
    pd.testing.assert_frame_equal(
        compare(top, form), expected, check_dtype=False, rtol=0, atol=1e-10
    )
    active = events.loc[events.status.eq("queried")].set_index(["seq", "new"])
    require(
        active.answer.value_counts().to_dict()
        == {"same": 383, "different": 10, "uncertain": 7},
        "Unexpected three-way answer distribution",
    )
    return active.answer.to_dict()


def opportunities(groups, replies):
    """Snapshot each pending segment BEFORE looking up its pivot's answer.

    The first pivot per chain never depends on a previous human decision.
    Later pivots reproduce chains.plan solely for the path sensitivity check.
    """
    rows, seen = [], set()

    def visit(segment, cid, first):
        if len(segment) < 2:
            return
        j = min(range(len(segment)), key=lambda k: segment[k].score)
        pivot = segment[j]
        key = (pivot.seq, pivot.new)
        require(key not in seen and key in replies, "Missing or repeated pivot")
        seen.add(key)
        for k in range(max(0, j - 3), min(len(segment), j + 4)):
            if j == k:
                continue
            target = segment[k]
            rows.append(
                dict(
                    seq=pivot.seq,
                    anchor=pivot.new,
                    target=target.new,
                    chain=cid,
                    first=first,
                    distance=abs(k - j),
                    right=int(k > j),
                    length=len(segment),
                    separation=abs(target.start - pivot.start),
                )
            )
        left = right = j
        require(replies[key] in ANSWERS, "Invalid response")
        if replies[key] == "same":
            while left and j - left < 3 and segment[left - 1].score >= 0.4:
                left -= 1
            while (
                right + 1 < len(segment)
                and right - j < 3
                and segment[right + 1].score >= 0.4
            ):
                right += 1
        visit(segment[:left], cid, False)
        visit(segment[right + 1 :], cid, False)

    for cid, group in enumerate(groups):
        visit(group, cid, True)
    require(seen == set(replies), "Unreachable pivot(s)")
    pairs = pd.DataFrame(rows)
    require(
        not pairs[pairs["first"]].duplicated(["seq", "target"]).any(),
        "Repeated first-query target",
    )
    return pairs


def attach(pairs, edges, replies):
    data = pairs.reset_index(drop=True)
    data["prefix"] = data.seq.str[:3]
    data["fold"] = data.prefix.map(FOLD)
    require(data.fold.notna().all(), "Missing fold for video")
    data["answer"] = [replies[k] for k in zip(data.seq, data.anchor)]
    for side in ("target", "anchor"):
        ix = pd.MultiIndex.from_arrays([data.seq, data[side]])
        match = edges.loc[ix].reset_index(drop=True)
        if side == "target":
            data["audit"] = match.audit
        data = pd.concat(
            [data, match[RAW + CONTEXT + SCORES].add_prefix(side + "_")], axis=1
        )
    return data


def predict(data, y, columns, response, weights):
    """Cross-fit by video prefix. Leave answer indicators unscaled."""
    x = data[columns].to_numpy(float)
    if response == "three":
        indicators = np.column_stack([data.answer.eq(a) for a in ANSWERS[1:]])
    elif response == "binary":
        indicators = data.answer.ne("same").to_numpy()[:, None]
    else:
        require(response is None, "Unknown response encoding")
        indicators = np.empty((len(data), 0))
    folds = data.fold.to_numpy()
    require(data.groupby("prefix").fold.nunique().eq(1).all(), "Split video prefix")
    pred = np.full(len(data), np.nan)
    constant = []
    for fold in sorted(set(folds)):
        test = folds == fold
        train = ~test
        require(train.any(), "No training videos")
        if np.unique(y[train]).size < 2:
            constant.append(str(fold))
            pred[test] = (np.dot(y[train], weights[train]) + 1) / (
                weights[train].sum() + 2
            )
            continue
        imp = SimpleImputer(strategy="median").fit(x[train])
        scaler = StandardScaler().fit(imp.transform(x[train]))
        z = np.column_stack([scaler.transform(imp.transform(x)), indicators])
        clf = LogisticRegression(C=1, solver="lbfgs", max_iter=2000, tol=1e-9)
        clf.fit(z[train], y[train], sample_weight=weights[train])
        pred[test] = clf.predict_proba(z[test])[:, 1]
    require(np.isfinite(pred).all(), "Missing out-of-fold prediction")
    return pred, ",".join(constant)


def tasks(frame, target):
    known = frame.audit.isin(["correct", "wrong"])
    if target == "identity":
        frame = frame[known]
    else:
        require(target in ("strict", "observable"), "Bad target")
    y = known if target == "observable" else frame.audit.eq("correct")
    return frame.reset_index(drop=True), y.to_numpy(float)


def paired_range(prefix, delta, weight):
    """Fixed predictions, not model-refit confidence intervals."""
    parts = pd.DataFrame({"prefix": prefix, "sum": delta * weight, "w": weight})
    tab = parts.groupby("prefix")[["sum", "w"]].sum().to_numpy()
    require(len(tab) > 1, "Need more than one group")
    idx = np.random.default_rng(6030).integers(len(tab), size=(5000, len(tab)))
    draws = tab[idx].sum(axis=1)
    lo, hi = np.quantile(draws[:, 0] / draws[:, 1], [0.025, 0.975])
    keep = tab.sum(axis=0) - tab
    drop = keep[:, 0] / keep[:, 1]
    return dict(p025=lo, p975=hi, omit_min=drop.min(), omit_max=drop.max())


def feature_sets(frozen):
    fields = SCORES if frozen else RAW + CONTEXT
    own = ["target_" + f for f in fields]
    both = own + ["anchor_" + f for f in fields] + ["right", "length", "separation"]
    return own, both


def evaluate(
    data,
    name,
    target="strict",
    distance=1,
    frozen=False,
    all_queries=False,
    equal_chain=False,
    binary=False,
):
    selected = data.distance.eq(distance)
    if not all_queries:
        selected &= data["first"]
    d, y = tasks(data[selected], target)
    weight = np.ones(len(d))
    if equal_chain:
        weight = 1 / d.groupby("chain").chain.transform("size").to_numpy()
        weight /= weight.mean()
    own, both = feature_sets(frozen)
    a, _ = predict(d, y, own, None, weight)
    b, _ = predict(d, y, both, None, weight)
    c, constant = predict(d, y, both, "binary" if binary else "three", weight)
    predictions = {"A": a, "B": b, "C": c}
    if frozen:
        predictions["product"] = d.target_score.to_numpy()
    sq = {arm: (p - y) ** 2 for arm, p in predictions.items()}
    log = {
        arm: -np.log(np.clip(np.where(y == 1, p, 1 - p), 1e-15, 1))
        for arm, p in predictions.items()
    }
    gain = sq["B"] - sq["C"]

    def metrics(mask, level):
        def avg(values):
            return np.average(values[mask], weights=weight[mask])

        part = d[mask]
        result = dict(
            analysis=name,
            target=target,
            stratum=level,
            pairs=len(part),
            targets=part[["seq", "target"]].drop_duplicates().shape[0],
            queries=part[["seq", "anchor"]].drop_duplicates().shape[0],
            videos=part.seq.nunique(),
            prefixes=part.prefix.nunique(),
            **{
                v: int(part.audit.eq(v).sum())
                for v in ("correct", "wrong", "unknown", "returns")
            },
        )
        for arm in predictions:
            result["brier_" + arm] = avg(sq[arm])
            result["log_" + arm] = avg(log[arm])
        result.update(brier_gain=avg(gain), log_gain=avg(log["B"] - log["C"]))
        return result

    overall = metrics(np.ones(len(d), dtype=bool), "all")
    overall.update(paired_range(d.prefix, gain, weight))
    overall["constant_train_folds"] = constant
    overall["positive_folds"] = int(
        sum(
            np.average(gain[ix], weights=weight[ix]) > 0
            for ix in d.groupby("fold").indices.values()
        )
    )
    overall["test_folds"] = d.fold.nunique()
    strata = []
    if name == "primary":
        for value in ANSWERS:
            if d.answer.eq(value).any():
                strata.append(metrics(d.answer.eq(value).to_numpy(), value))
        for fold in sorted(d.fold.unique()):
            strata.append(metrics(d.fold.eq(fold).to_numpy(), f"fold_{fold}"))
    return overall, strata


def posthoc(data):
    """Diagnostics added after the primary result. No model selection."""
    d, _ = tasks(data[data["first"] & data.distance.eq(1)], "strict")
    own, both = feature_sets(False)

    def contrast(frame, columns):
        y = frame.audit.eq("correct").to_numpy(float)
        w = np.ones(len(frame))
        base, _ = predict(frame, y, columns, None, w)
        reply, _ = predict(frame, y, columns, "three", w)
        before = np.mean((base - y) ** 2)
        after = np.mean((reply - y) ** 2)
        return before, after, before - after

    rows = []
    for name, frame, fields in [
        ("own_plus_reply", d, own),
        (
            "nine_prefix_folds",
            d.assign(fold=pd.factorize(d.prefix, sort=True)[0]),
            both,
        ),
    ]:
        before, after, gain = contrast(frame, fields)
        rows.append(
            dict(
                diagnostic=name,
                fits=1,
                brier_without=before,
                brier_with=after,
                brier_gain=gain,
            )
        )
    # Refit after deleting a prefix, not just dropping its held predictions.
    gains = np.array(
        [contrast(d[d.prefix != p], both)[2] for p in sorted(d.prefix.unique())]
    )
    rows.append(
        dict(
            diagnostic="delete_prefix_refit",
            fits=len(gains),
            gain_min=gains.min(),
            gain_max=gains.max(),
            positive=int((gains > 0).sum()),
        )
    )
    return pd.DataFrame(rows)


def analyze(review):
    top = pd.read_csv(HERE / "results/SORT30_top.csv.gz")
    groups = build(top.drop(columns="audit"), 2, 0.25)
    replies = verified_replies(review, top)
    pairs = opportunities(groups, replies)
    require(
        pairs.loc[pairs["first"], "chain"].nunique() == 382,
        "Unexpected first-query count",
    )
    data = attach(pairs, load_edges(top), replies)
    jobs = {
        "primary": {},
        "decidability": dict(target="observable"),
        "conditional_identity": dict(target="identity"),
        "frozen_scores": dict(frozen=True),
        "two_steps": dict(distance=2),
        "three_steps": dict(distance=3),
        "chain_weight": dict(equal_chain=True),
        "pooled_answer": dict(binary=True),
        "active_path": dict(all_queries=True),
    }
    results, breakdown = [], []
    for name, options in jobs.items():
        row, strata = evaluate(data, name, **options)
        results.append(row)
        breakdown.extend(strata)
    return pd.DataFrame(results), pd.DataFrame(breakdown), posthoc(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--review", required=True, type=Path, help="Original private chain-review.csv"
    )
    parser.add_argument(
        "--out", required=True, type=Path, help="New directory for aggregate tables"
    )
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Use a new output directory")
    summary, detail, checks = analyze(args.review)
    args.out.mkdir(parents=True, exist_ok=False)
    for table, filename in [
        (summary, "neighbor_value.csv"),
        (detail, "neighbor_strata.csv"),
        (checks, "neighbor_posthoc.csv"),
    ]:
        table.to_csv(
            args.out / filename,
            index=False,
            float_format="%.10g",
            mode="x",
            lineterminator="\n",
        )
    print(
        summary[
            ["analysis", "pairs", "brier_B", "brier_C", "brier_gain", "p025", "p975"]
        ].to_string(index=False)
    )
