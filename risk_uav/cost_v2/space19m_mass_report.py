"""Post-lock groups for the mass lower bound."""

from space19m_report import opened, joined, groups, Path, sys, save


def score(root, src, extra, out):
    X, _ = joined(root, src)
    Y, _ = opened(extra)
    X = [x for x in X if x["w"] >= 4]
    for x, y in zip(X, Y, strict=True):
        assert x["path"] == y["path"] and x["site"] == y["site"]
        assert y["nonzero"] >= y["sine"] >= y["any"]
        x.update(y)
    rows = []
    for name, L in groups(X):
        if name == "all":
            continue
        for t, R in [("any", L), ("reducible", [x for x in L if x["W"] < x["w"]])]:
            rows.append(
                dict(
                    group=name,
                    condition=t,
                    count=len(R),
                    **{k: sum(x[k] for x in R) for k in ["nonzero", "any", "sine"]}
                )
            )
    save(out / "mass.csv", rows)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    score(*map(Path, sys.argv[1:]))
