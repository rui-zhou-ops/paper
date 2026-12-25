"""Post hoc stress checks; no retuning, no independent labels or selection on test answers."""

from space1_model import (
    DEV,
    WORK,
    fit,
    predict,
    residual,
    FEATURES,
    threadpool_limits,
    pd,
    np,
)
from space1_summary import write, scores


def main():
    a = pd.read_pickle(WORK / "cv.pkl")
    sensitivity = []
    a["trackgroup"] = a.seq + "_" + a.obj.astype(str)
    z = a[a.seq != "0058"]
    for site in DEV:
        g = z[z.site == site]
        if site == "09":
            y = g.H  # training did not contain this sequence
        else:
            y = residual(predict(fit(z[z.site != site], FEATURES), g, FEATURES), g)
        sensitivity.append(
            dict(
                site=site,
                n=len(g),
                B=g.B.mean(),
                H=g.H.mean(),
                refit=y.mean(),
                refit_p90=y.quantile(0.9),
                B_p90=g.B.quantile(0.9),
            )
        )
    print(write(sensitivity, "without0058"))
    q = pd.qcut(a.radius, 5, labels=False)
    bins = []
    for index, g in a.groupby(q):
        bins.append(
            dict(
                quintile=index + 1,
                **scores(g.H),
                radius_min=g.radius.min(),
                radius_max=g.radius.max(),
                empirical=(g.H <= g.radius).mean()
            )
        )
    print(write(bins, "radius_rank"))
    rows = []
    for level, g in [("all", a)] + list(a.groupby("site")):
        b = g.groupby("trackgroup").agg(
            n=("X", "size"),
            B=("B", "mean"),
            H=("H", "mean"),
            min_h=("height", "min"),
            max_h=("height", "max"),
            hits=("H", lambda x: (x > 10).sum()),
        )
        long = b[b.n >= 10]
        width = long.max_h - long.min_h
        seq = g.groupby("seq")[["B", "H"]].mean()
        rows.append(
            dict(
                level=level,
                tracks=len(b),
                trackB=b.B.mean(),
                trackH=b.H.mean(),
                tracks_improved=(b.H < b.B).sum(),
                tracks10=len(long),
                gt_h_spread_med=width.median(),
                gt_h_spread_p90=width.quantile(0.9),
                over10_tracks=(b.hits > 0).sum(),
                worst_track_hits=b.hits.max(),
                n_improved=(g.H < g.B).sum(),
                seq_improved=(seq.H < seq.B).sum(),
                seqs=len(seq),
                maxB=g.B.max(),
                maxH=g.H.max(),
                gain_over10=((g.B > 10) & (g.H <= 10)).sum(),
                loss_over10=((g.H > 10) & (g.B <= 10)).sum(),
                at_lower=(g.H_delta == -0.8).sum(),
                at_upper=(g.H_delta == 1.4).sum(),
            )
        )
    print(write(rows, "stress").round(4).to_string(index=False))
    phys = []
    for key, g in a.groupby(
        pd.cut(
            a.X,
            [-np.inf, 30, 60, 90, 120, np.inf],
            right=False,
            labels=["0-30", "30-60", "60-90", "90-120", "120+"],
        ),
        observed=True,
    ):
        # Best possible Euclidean residual if a reference could choose the correction.
        # Diagnostic only. Never write oracle per-car solutions.
        best = residual(g.target.clip(-0.8, 1.4), g)
        assert (best <= g.H + 1e-8).all()
        phys.append(
            dict(
                band=key,
                n=len(g),
                min_possible=best.mean(),
                min_over10=(best > 10).sum(),
                raw_effective_height=(g.dz + 0.8).median(),
                bottom_offset=g.road_proxy.median(),
                annotated_h=g.height.median(),
                H_eff=(g.H_delta + 0.8).median(),
                height_slopes=g.sens.median(),
                perpx=g.perpx.median(),
                sidepx=g.sidepx.median(),
            )
        )
    print(write(phys, "geometry").round(4).to_string(index=False))


if __name__ == "__main__":
    with threadpool_limits(1):
        main()
