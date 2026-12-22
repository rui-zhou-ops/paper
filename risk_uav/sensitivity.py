"""Post-hoc check: keep the proposed pair fixed and vary ONLY the audit definition."""

import argparse
import sys
from pathlib import Path

from ablation import VARIANTS
from experiment import FOLD, ROOT, HistGradientBoostingClassifier, np, pd


def fixed_pairs(toolkit, pilot, data, out):
    sys.path.insert(0, str(pilot.resolve()))
    from analyze import load_tracks
    from association import match_frame

    df = pd.read_csv(data / "SORT30.csv.gz")
    first = df[df.delay == 0][["seq", "new", "old", "geom", "size", "score"]].rename(
        columns={k: "initial_" + k for k in ["geom", "size", "score"]}
    )
    z = df[df.delay == 2].merge(first, on=["seq", "new", "old"], validate="one_to_one")
    g = z.groupby(["seq", "new"]).initial_geom
    z["count"] = g.transform("size")
    z["relative"] = z.initial_geom - g.transform("max")
    # Same proposed pair for all models, chosen without any ground truth.
    z = (
        z.sort_values(["initial_geom", "old"], ascending=[False, True])
        .drop_duplicates(["seq", "new"])
        .copy()
    )
    z["fold"] = z.seq.str[:3].map(FOLD)
    z["strict"] = (z.audit == "correct").astype(int)
    z["endpoint"] = np.nan
    for seq, events in z.groupby("seq"):
        tracks = load_tracks(toolkit / f"RES_MOT/FRCNN/SORT/{seq}.txt")
        gt = load_tracks(toolkit / f"GT/{seq}_gt.txt")
        times = set(events.start) | set(events.start - events.gap - 1)
        matches = {
            (t, p): g for t in times for g, p in match_frame(gt[t], tracks[t]).items()
        }
        for r in events.itertuples():
            i = matches.get((r.start - r.gap - 1, r.old))
            j = matches.get((r.start, r.new))
            if i is not None and j is not None:
                z.at[r.Index, "endpoint"] = int(i == j)
    z["observable"] = z.endpoint.fillna(0.0)
    z.to_csv(
        out / "SORT30_fixed_pair_labels.csv.gz",
        index=False,
        float_format="%.17g",
        compression={"method": "gzip", "mtime": 0},
    )
    return z


def run(z, out):
    rows = []
    for label in ["strict", "observable", "endpoint"]:
        d = z.dropna(subset=[label]).copy()
        for variant, cols in VARIANTS.items():
            for fold in range(5):
                train = d[~d.fold.isin([fold, (fold + 1) % 5])]
                held = d[d.fold == fold]
                model = HistGradientBoostingClassifier(
                    max_iter=65,
                    learning_rate=0.08,
                    max_leaf_nodes=9,
                    min_samples_leaf=35,
                    l2_regularization=2.0,
                    early_stopping=False,
                    random_state=17,
                )
                model.fit(train[cols], train[label])
                pred = model.predict_proba(held[cols])[:, 1]
                d.loc[held.index, variant] = (pred - held[label].to_numpy()) ** 2
        groups = d.seq.str[:3]
        sums = d.groupby(groups)[list(VARIANTS)].sum()
        n = d.groupby(groups).size().to_numpy()
        ids = np.random.default_rng(6030).integers(0, len(n), (5000, len(n)))
        for variant in VARIANTS:
            delta = (sums[variant] - sums.initial).to_numpy()
            diff = delta[ids].sum(axis=1) / n[ids].sum(axis=1)
            lo, hi = np.quantile(diff, [0.025, 0.975])
            rows.append(
                {
                    "label": label,
                    "model": variant,
                    "pairs": len(d),
                    "positive": int(d[label].sum()),
                    "brier": d[variant].mean(),
                    "vs_initial": delta.sum() / n.sum(),
                    "p025": lo,
                    "p975": hi,
                }
            )
    report = pd.DataFrame(rows)
    print(report.to_string(index=False))
    report.to_csv(
        out / "SORT30_fixed_pair_sensitivity.csv", index=False, float_format="%.8g"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pilot", type=Path, default=ROOT.parent / "uavdt_pilot")
    p.add_argument("--toolkit", type=Path, help="Omit to use the bundled label table")
    p.add_argument("--data", type=Path, default=ROOT / "data")
    p.add_argument("--out", type=Path, default=ROOT / "results")
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    z = (
        fixed_pairs(a.toolkit, a.pilot, a.data, a.out)
        if a.toolkit
        else pd.read_csv(ROOT / "results/SORT30_fixed_pair_labels.csv.gz")
    )
    run(z, a.out)
