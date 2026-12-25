"""Supplementary descriptive slices of the same scored rows. No new predictions."""

from lumpi_eval import B, OUT, pd, np, save, measures


def main():
    data = pd.read_csv(B / "reference_and_errors.csv").sort_values(["gid", "frame"])
    cars = pd.read_csv(B / "vehicles.csv")
    group = data.groupby("gid")[["frame", "gx", "gy"]]
    delta = group.shift(-5) - group.shift(5)
    valid = delta.frame.eq(10)
    speed = np.hypot(delta.gx, delta.gy)
    cross = data.gid.isin(cars.loc[cars.crossing, "gid"])
    rows = []
    for tag, mask in [
        ("all", data.frame.gt(0)),
        ("crossing", cross),
        ("moving", valid & speed.ge(2)),
        ("slow", valid & speed.lt(2)),
        ("no_window", ~valid),
    ]:
        part = data.loc[mask]
        paired = part.dropna(subset=["ground_m", "center_m"])
        for method in ("ground", "center"):
            e = paired[method + "_m"]
            if len(e):
                rows.append(
                    dict(
                        group=tag,
                        method=method,
                        reference=len(part),
                        cars=part.gid.nunique(),
                        matched=part.raw_id.count(),
                        within2_count=e.le(2).sum(),
                        within2_reference=e.le(2).sum() / len(part),
                        **measures(e)
                    )
                )
    z = pd.DataFrame(rows)
    for key, t in z.groupby("method"):
        for col in ("reference", "matched", "n", "within2_count"):
            assert (
                t[t.group.isin(["moving", "slow", "no_window"])][col].sum()
                == t[t.group == "all"][col].iloc[0]
            )
    print(z.to_string(index=False))
    save(z, "motion")


if __name__ == "__main__":
    main()
