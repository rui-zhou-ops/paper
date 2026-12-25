"""Try to attain robust worst values via admissible shifts of reference centers, never predictions."""

from space16_front import *


def design(y, h, E, T, delta):
    # Float heuristics choose directions. Integer inequalities below decide what can be used.
    n = len(y)
    t = np.array(list(accumulate(h, initial=0))) / US
    eq = []
    for e in E:
        i, k = e[0], e[-1]
        if len(e) == 2:
            b = 30 * (t[k] - t[i])
            coeff = [-1.0, 1.0]
        else:
            l, r = t[e[1]] - t[i], t[k] - t[e[1]]
            b = 4 * l * r
            coeff = [-r / (l + r), 1.0, -l / (l + r)]
        d = np.array(coeff) @ y[list(e)]
        size = np.linalg.norm(d)
        eq.append((e, (size - b) / 2 - T / 100, np.array(coeff)[:, None] * d / size))
    chosen = set()
    last = -1
    for e, ex, d in sorted(eq, key=lambda v: (v[0][-1], -v[1])):
        if e[0] >= last:
            chosen.add(e)
            last = e[-1]
    for mode in ("cut", "sum", "near", "inverse"):
        state = np.zeros_like(y)
        for e, ex, d in eq:
            if ex > delta / 100 or (mode == "cut" and e not in chosen):
                continue
            w = (
                1 / max(ex + delta / 100, 1e-6)
                if mode == "inverse"
                else (1 if mode != "near" else 1 / (0.01 + abs(ex)))
            )
            state[list(e)] += d * w
        vec = state / np.maximum(norm(state), 1e-14)[:, None]
        # Five inequalities below use binary64 input exactly and rational 10^-9 m displacements.
        grid = 10**9
        a = np.rint(vec * (delta * 10**7 - 1)).astype(np.int64).tolist()
        assert all(i * i + j * j <= (delta * 10**7) ** 2 for i, j in a)
        out = [
            tuple(F(float(v)) + F(j, grid) for v, j in zip(x, p)) for x, p in zip(y, a)
        ]
        yield mode, out


def retain(y, h, E, T):
    # Evaluate only existing witnesses at the original threshold with exact shifted positions.
    t = list(accumulate(h, initial=0))
    for e in E:
        i, k = e[0], e[-1]
        if len(e) == 2:
            r = F(T, 50) + F(30 * (t[k] - t[i]), US)
            v = [a - b for a, b in zip(y[i], y[k])]
        else:
            j = e[1]
            a, b = t[j] - t[i], t[k] - t[j]
            r = F(T, 50) + F(4 * a * b, US**2)
            v = [q - (b * p + a * w) / (a + b) for p, q, w in zip(y[i], y[j], y[k])]
        if sum(q * q for q in v) > r * r:
            yield e


def run(root):
    base = root / "space16"
    raw = {p: (y, h) for p, _, _, y, h in paths(root)}
    rows = []
    for T in (1000, 2000):
        for delta in [1, 10, 50, 100]:
            z = read(base / f"curves_30_8_{T-delta}.csv")
            for row in z.itertuples():
                y, h = raw[row.path]
                E = witnesses(y, h, 30, 8, T - delta)
                caps = list(map(int, row.profile.split()))
                for mode, yp in design(y, h, E, T, delta):
                    a = list(retain(yp, h, E, T))
                    c = zero(a)
                    xs = [
                        v[0]
                        for v in schedule(len(y), a, c, "prefix", ends=peaks(len(y), a))
                    ]
                    assert c <= row.cuts and all(p <= b for p, b in zip(xs, caps))
                    rows.append(
                        dict(
                            path=row.path,
                            site=row.site,
                            t=T,
                            delta=delta,
                            mode=mode,
                            cuts=c,
                            f0=xs[0],
                            profile=" ".join(map(str, xs)),
                            cmax=row.cuts,
                            fmax=row.f0,
                            same=int(xs == caps),
                        )
                    )
                # Each separate bound may choose its own perturbation for this independent path.
            print(T, delta, len(z), flush=True)
    save(base / "shifts.csv", pd.DataFrame(rows))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
