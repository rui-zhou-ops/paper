"""Derive a public distribution of two stage endpoints, no path identifiers."""

from space3_motion import read, save, HERE, Path, sys, DEV


def run(seven, thirteen):
    a = read(thirteen / "cuts.csv")
    a = a[a.policy == "any"]
    b = read(seven / "final.csv")
    assert len(a) == 2282 and set(a.site) == set(DEV) and set(b.site) <= set(DEV)
    assert (b.lb == b.ub).all() and len(b) == 33
    key = ["site", "path", "threshold", "n"]
    c = a.merge(b[key + ["lb"]], on=key, how="outer", validate="one_to_one")
    assert c.cuts.notna().all() and ((c.cuts > 0) == c.lb.notna()).all()
    c["min_bad"] = c.lb.fillna(0).astype(int)
    assert (c.cuts <= 2 * c.min_bad).all()
    g = c.groupby(["threshold", "cuts", "min_bad"]).size().rename("paths").reset_index()
    save(HERE / "results/space14/endpoints.csv", g)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
