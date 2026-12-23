"""Exploratory inversion of the two-sided randomization test for a constant time shift."""

from argparse import ArgumentParser
from pathlib import Path
from effort_exact import blocks
from effort_freeze import pd, np, require, write
from effort_observed import verify


def interval(strata, z, y, step=10, bound=3000):
    """Invert at integer multiples of step milliseconds. Include exact ties.

    For path b let A and B denote the b-group mean differences of y and z.
    d is the observed mean difference of y. For shift t the path contributes
    if |A-tB| >= |d-t|. Since -1 <= B <= 1 this is a closed interval containing
    d, with endpoints (d-A)/(1-B) and (d+A)/(1+B). Observed and complementary
    paths contribute everywhere. Difference arrays accumulate exact path mass.
    """
    n = len(z)
    z = np.asarray(z, dtype=np.int64)
    y = np.asarray(y, dtype=np.int64)
    m = z.sum()
    require(
        len(y) == len(strata) == n and 0 < m < n and np.isin(z, [0, 1]).all(),
        "Incorrect trial",
    )
    require(0 < step <= 1000 and np.max(np.abs(y)) < 10**9, "Integer range")
    f = m * (n - m)
    d = n * (z @ y) - m * y.sum()
    mass = always = 0
    c = np.zeros(2 * bound + 2, dtype=np.int64)
    for w, k, t in blocks(strata, np.stack([y, z], axis=1)):
        valid = (k > 0) & (k < n)
        mass += w[valid].sum()
        g = k * (n - k)
        a = n * t[:, 0] - k * y.sum()
        b = n * t[:, 1] - k * m
        always += w[valid & (np.abs(b) == g)].sum()
        ix = valid & (np.abs(b) < g)
        # Use integer cross-products throughout, including ceil/floor at grid ties.
        a, b, g = a[ix], b[ix], g[ix]
        left = d * g - f * a
        right = d * g + f * a
        u = step * f * (g - b)
        v = step * f * (g + b)
        lo = np.minimum(-((-left) // u), -((-right) // v))
        hi = np.maximum(left // u, right // v)
        np.add.at(c, np.clip(bound + lo, 0, 2 * bound + 1), w[ix])
        np.add.at(c, np.clip(bound + hi + 1, 0, 2 * bound + 1), -w[ix])
    num = always + np.cumsum(c[:-1])
    require(num.min() >= 0 and num.max() <= mass, "Invalid path mass")
    grid = (np.arange(len(num)) - bound) * step
    return grid, num, mass


def summarize(base, page, answers):
    _, g = verify(base, page, answers)
    grid, num, mass = interval(g.stratum.tolist(), g.reuse, g.second_ms)
    passed = np.flatnonzero(num * 20 >= mass)
    a, b = passed[0], passed[-1]
    require(
        a > 0 and b + 1 < len(grid) and b - a + 1 == len(passed),
        "Grid does not bracket interval",
    )
    return dict(
        interval=pd.DataFrame(
            [
                dict(
                    scope="second",
                    step_ms=grid[1] - grid[0],
                    lower_s=grid[a] / 1000,
                    upper_s=grid[b] / 1000,
                    p_below=num[a - 1] / mass,
                    p_lower=num[a] / mass,
                    p_zero=num[grid == 0][0] / mass,
                    p_upper=num[b] / mass,
                    p_above=num[b + 1] / mass,
                )
            ]
        )
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "page", "answers", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    args = p.parse_args()
    write(summarize(args.base, args.page, args.answers), args.out)
