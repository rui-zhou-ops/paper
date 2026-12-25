"""Stronger pure-line guarantee using only the approved development time grids."""

from space18_grids import (
    packing,
    paths,
    guard,
    pd,
    Path,
    sys,
    save,
    Counter,
    accumulate,
    V,
    A,
    U,
)


def run(root, dest):
    groups = {}
    guard(dest)
    for _, s, _, y, h in paths(root):
        n = len(y)
        row = groups.setdefault(s, Counter())
        masks = []
        for i in range(n - 5):
            t = list(accumulate(h[i : i + 5]))
            L = t[-1]
            Q = max(u * (L - u) for u in t)
            masks.append(10 * A * Q <= 4 * U * U)
            if not masks[-1]:
                # Strict impossibility for a pure uniform line guarantee, using a speed-safe parabola.
                assert 10 * 2 * V * Q > 4 * U * max(L - h[i], L - h[i + 4])
        row["windows"] += len(masks)
        row["line"] += sum(masks)
        row["cuts_line"] += packing(n, masks)
    groups["all"] = sum(groups.values(), Counter())
    z = pd.DataFrame([dict(site=k, **v) for k, v in sorted(groups.items())])
    print(z.to_string(index=False))
    save(dest / "affine.csv", z)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
