"""Paired comparisons on frozen decisions, grouped by UAVDT sequence prefix."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent


def compare(path, mode="ledger"):
    prefix = "extended_" if mode == "extended" else ""
    baseline = pd.read_csv(ROOT.parent / "results/SORT30_decisions.csv.gz")
    base = baseline[(baseline.method == "fixed2")].copy()
    assert len(base) == 3356
    base["before"] = base.decision.eq("review").astype(int)
    reports = []
    for delay in (2, 5, 10):
        d = pd.read_csv(path / f"SORT30_d{delay}_{mode}.csv.gz")
        keys = ["seq", "start", "new"]
        z = d.merge(base[keys + ["before"]], on=keys, validate="one_to_one")
        assert len(z) == len(d) == len(base)
        z["auto"] = (z.role == "auto").astype(int)
        z["saved"] = z.before + z.auto - 1
        z["failed"] = (z.auto.eq(1) & z.audit.ne("correct")).astype(int)
        z["anchor"] = (z.role == "anchor").astype(int)
        tab = z.groupby(z.seq.str[:3]).agg(
            events=("before", "size"),
            review_fixed=("before", "sum"),
            saved=("saved", "sum"),
            auto=("auto", "sum"),
            failed=("failed", "sum"),
            anchors=("anchor", "sum"),
        )
        tab.to_csv(path / f"{prefix}groups_d{delay}.csv")
        rng = np.random.default_rng(6030)
        ids = rng.integers(len(tab), size=(5000, len(tab)))
        delta = tab.saved.to_numpy()[ids].sum(axis=1) / tab.review_fixed.to_numpy()[
            ids
        ].sum(axis=1)
        risk = tab.failed.to_numpy()[ids].sum(axis=1) / tab.auto.to_numpy()[ids].sum(
            axis=1
        )
        reports.append(
            {
                "delay": delay,
                "removed": int((z.saved == 1).sum()),
                "added": int((z.saved == -1).sum()),
                "reduction": tab.saved.sum() / tab.review_fixed.sum(),
                "reduction_p025": np.quantile(delta, 0.025),
                "reduction_p975": np.quantile(delta, 0.975),
                "risk": tab.failed.sum() / tab.auto.sum(),
                "risk_p025": np.quantile(risk, 0.025),
                "risk_p975": np.quantile(risk, 0.975),
                "anchor_break_even_ratio": 1 + tab.saved.sum() / tab.anchors.sum(),
                "sequences_over10": int(
                    (
                        z.groupby("seq").failed.sum() / z.groupby("seq").auto.sum()
                        > 0.1
                    ).sum()
                ),
            }
        )
    pd.DataFrame(reports).to_csv(
        path / f"{prefix}paired.csv", index=False, float_format="%.9g"
    )
    print(pd.DataFrame(reports).to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    compare(args.results)
    compare(args.results, "extended")
