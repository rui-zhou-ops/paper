"""Post-hoc evidence ablation. Compare the same surviving candidate edges at frame +2."""

import argparse
from pathlib import Path

from sklearn.metrics import average_precision_score, brier_score_loss

from experiment import FOLD, ROOT, HistGradientBoostingClassifier, np, pd

BASE = [
    "gap",
    "shift",
    "forward",
    "speed",
    "noise",
    "age",
    "old_span",
    "scale",
    "old_score",
    "border",
    "initial_size",
    "initial_score",
    "count",
    "relative",
    "initial_geom",
]
EXTRA = ["size", "residual", "reverse", "speed_change", "jitter", "score", "geom"]
VARIANTS = {
    "initial": BASE,
    "presence": BASE + ["n", "missing"],
    "full": BASE + ["n", "missing"] + EXTRA,
}


def evaluate(data, results, case):
    df = pd.read_csv(data / f"{case}.csv.gz")
    idx = ["seq", "new", "old"]
    first = df[df.delay == 0][idx + ["geom", "size", "score"]].rename(
        columns=lambda k: "initial_" + k if k not in idx else k
    )
    z = df[df.delay == 2].merge(first, on=idx, validate="one_to_one")
    group = z.groupby(["seq", "new"]).initial_geom
    z["count"] = group.transform("size")
    z["relative"] = z.initial_geom - group.transform("max")
    z["fold"] = z.seq.str[:3].map(FOLD)
    z["y"] = (z.audit == "correct").astype(int)
    predictions = []
    for variant, cols in VARIANTS.items():
        for fold in range(5):
            train = z[~z.fold.isin([fold, (fold + 1) % 5])]
            held = z[z.fold == fold].copy()
            model = HistGradientBoostingClassifier(
                max_iter=65,
                learning_rate=0.08,
                max_leaf_nodes=9,
                min_samples_leaf=35,
                l2_regularization=2.0,
                early_stopping=False,
                random_state=17,
            )
            model.fit(train[cols], train.y)
            held["pred"] = model.predict_proba(held[cols])[:, 1]
            top = held.sort_values(
                ["pred", "old"], ascending=[False, True]
            ).drop_duplicates(["seq", "new"])
            predictions.append(
                top[["seq", "new", "old", "fold", "y", "pred", "audit"]].assign(
                    variant=variant
                )
            )
    pred = pd.concat(predictions, ignore_index=True)
    pred["loss"] = (pred.pred - pred.y) ** 2
    pred.to_csv(
        results / f"{case}_ablation_scores.csv.gz",
        index=False,
        float_format="%.8g",
        compression={"method": "gzip", "mtime": 0},
    )
    summary = []
    for variant, g in pred.groupby("variant", sort=False):
        summary.append(
            {
                "variant": variant,
                "events": len(g),
                "correct_top": int(g.y.sum()),
                "wrong_top": int((g.audit == "wrong").sum()),
                "unknown": int((g.audit == "unknown").sum()),
                "returns": int((g.audit == "returns").sum()),
                "brier": brier_score_loss(g.y, g.pred),
                "ap": average_precision_score(g.y, g.pred),
            }
        )
    table = pd.DataFrame(summary)
    table.to_csv(results / f"{case}_ablation.csv", index=False, float_format="%.8g")
    print(case, table.to_string(index=False), sep="\n")
    # Descriptive resampling of nine sequence families, with the predictions held fixed.
    wide = pred.pivot(index=["seq", "new"], columns="variant", values="loss")
    groups = wide.index.get_level_values("seq").str[:3]
    sums = wide.groupby(groups).sum()
    n = wide.groupby(groups).size().to_numpy()
    rng = np.random.default_rng(6030)
    ids = rng.integers(0, len(n), size=(5000, len(n)))
    stats = []
    for before, after in [
        ("initial", "presence"),
        ("presence", "full"),
        ("initial", "full"),
    ]:
        delta = (sums[after] - sums[before]).to_numpy()
        vals = delta[ids].sum(axis=1) / n[ids].sum(axis=1)
        lo, hi = np.quantile(vals, [0.025, 0.975])
        stats.append(
            {
                "before": before,
                "after": after,
                "difference": delta.sum() / n.sum(),
                "p025": lo,
                "p975": hi,
            }
        )
    pd.DataFrame(stats).to_csv(
        results / f"{case}_ablation_delta.csv", index=False, float_format="%.8g"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for name in ("SORT30", "SORT90", "ByteTrack30", "ByteTrack90"):
        evaluate(args.data, args.out, name)
