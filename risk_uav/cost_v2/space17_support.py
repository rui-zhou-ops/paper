"""Small supporting subsets. Numerical selection, exact direction and trajectory checks."""

from space16_data import *
import space16_triples as tri
from space16_branch import split3
from math import comb
import json

tri.D = 10**6


def simple(y, h):
    # Top scalar speed or chord violation; append new indices from the next scores.
    t = np.array([0] + list(np.cumsum(h))) / US
    i, k = np.triu_indices(len(y), 1)
    arr = norm(y[k] - y[i]) - 30 * (t[k] - t[i])
    best = []

    def take(d, idx):
        u = d.ravel()
        for p in np.argpartition(-u, min(3, len(u) - 1))[:4]:
            best.append((float(u[p]), idx(int(p))))

    take(arr, lambda p: (int(i[p]), int(k[p])))
    for j in range(1, len(y) - 1):
        m = len(y) - j - 1
        a = t[j] - t[:j, None]
        b = t[None, j + 1 :] - t[j]
        ang = a / (a + b)
        val = 0
        for d in (0, 1):
            val = (
                val
                + (
                    (y[j, d] - y[:j, d, None])
                    - ang * (y[None, j + 1 :, d] - y[:j, d, None])
                )
                ** 2
            )
        take(np.sqrt(val) - 4 * a * b, lambda p: (p // m, j, j + 1 + p % m))
    order = []
    for _, edge in sorted(best, key=lambda a: (-a[0], a[1])):
        order.extend(i for i in edge if i not in order)
        if len(order) >= 4:
            break
    assert len(order) >= 4
    return tuple(sorted(order[:4]))


def measure(y, h, prev):
    n = len(y)
    full = tuple(range(n))
    low, high, x, w = tri.bound(y, h, full)
    assert low <= prev.all_hi and prev.all_lo <= high
    lo, hi = max(low, int(prev.all_lo)), min(high, int(prev.all_hi))
    memo = {full: (lo, hi)}

    def sub(S):
        S = tuple(sorted(S))
        if S not in memo:
            if hi <= 2:
                memo[S] = (0, hi)
            else:
                memo[S] = tri.bound(y, h, S)[:2]
        return memo[S]

    order = full
    if w is not None:
        B, _ = stencils(np.array(h) / US, 30, 8)
        mass = norm(B.T @ w)
        order = tuple(map(int, np.argsort(-mass, kind="stable")))
    subset = {
        "uniform": tuple(map(int, np.linspace(0, n - 1, min(n, 4)).round())),
        "chord": simple(y, h) if n > 4 else full,
        "tight": tuple(map(int, np.argsort(-norm(y - x), kind="stable")[:4])),
    }
    subset.update({f"dual{d}": order[:d] for d in (2, 3, 4, 5)})
    result = dict(
        lo=lo, hi=hi, n=n, quads=comb(n, 4), triv=int(n <= 4), small=int(hi < 1000)
    )
    if w is not None:
        result["rest4"] = float(mass[list(order[4:])].sum() / max(mass.sum(), 1.0e-25))
    else:
        result["rest4"] = 0.0
    for key, S in subset.items():
        l, u = sub(S)
        assert l <= hi
        result[key + "_lo"] = max(0, lo - u)
        result[key + "_hi"] = max(0, hi - l)
    for r in (3, 4, 5):
        # Certified lower bound for the order-r radius, whole radius above it.
        l, u = sub(order[:r])
        if r == 3:
            l, u = max(l, int(prev.triple_lo)), min(hi, int(prev.triple_hi))
        else:
            l = max(l, result[f"lb{r-1}"])
            u = hi
        if r == 4:
            l = max(
                l, hi - min(result[t + "_hi"] for t in subset if t not in ["dual5"])
            )
        # Resolve every 1mm/1cm/10cm classification + bound actual nontrivial gaps.
        calls = 0
        if n > r and hi - l >= 100 and not (r == 3 and hi - l < 1000):
            z, v, a, b, calls = split3(y, h, r)
            assert z <= hi and v >= lo
            l, u = max(l, a), min(u, b)
        assert l <= u
        result[f"lb{r}"] = l
        result[f"opt{r}_lo"] = max(0, lo - u)
        result[f"opt{r}_hi"] = max(0, hi - l)
        result[f"calls{r}"] = calls
    return result


def run(root):
    out = root / "space17"
    guard(out / "support")
    old = read(root / "space16/fine.csv").set_index("path")
    assert len(old) == 1141 and old.index.is_unique and set(old.site) == set(DEV)
    rows = []
    for p, s, m, y, h in paths(root):
        f = out / "support" / f"{p}.json"
        if not f.exists():
            assert (
                s == old.loc[p].site
                and m == old.loc[p].mixed
                and len(y) == old.loc[p].n
            )
            try:
                row = dict(path=p, site=s, mixed=m, **measure(y, h, old.loc[p]))
            except Exception:
                print("guard", s, len(y), flush=True)
                raise
            save(f, row)
        rows.append(json.loads(f.read_bytes()))
        if len(rows) % 200 == 0:
            print("checked", len(rows), flush=True)
    d = pd.DataFrame(rows)
    save(out / "support.csv", d)
    print("completed", len(d), d.n.sum(), d.quads.sum())
    for k in [s[:-3] for s in d if s.endswith("_lo")]:
        a, b = d[k + "_lo"], d[k + "_hi"]
        print(
            k,
            a.max(),
            b.max(),
            [
                (int((a >= v).sum()), int((b >= v).sum()))
                for v in (100, 1000, 10000, 100000)
            ],
            flush=True,
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
