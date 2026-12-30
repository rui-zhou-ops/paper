"""19R. Separate new searches, window profiles and perturbations on frozen development data."""

from space16_data import paths, np, Path, sys
from space19h_algo import solve, local, width, nano
from threadpoolctl import threadpool_limits
from hashlib import sha256
import json
from time import perf_counter

NEW = (100, 500, 2000, 5000, 20000, 50000)  # micrometres
OLD = (1000, 10000, 100000)
BANDS = sorted(NEW + OLD)
HLOCK = {
    0: "012e42ce48ec4473a035f08510f3216ad773046384820e598421f3dc3e329013",
    3: "7aab9570cdc5514685fe1dd7b7733e3df1d0d6d8602e7b2708e789d6f0100a61",
}


def old(root, index):
    src = root / "space19h/bench"
    payload = (src / f"private_{index}.jsonl").read_bytes()
    assert (
        sha256(payload).hexdigest()
        == HLOCK[index]
        == json.loads((src / "lock.json").read_bytes())["files"][str(index)]
    )
    for a in map(json.loads, payload.splitlines()):
        if a["m"] in ("H2", "H3"):
            yield a["path"], a["tol"], a["m"], a["z"]


def inputs(root):
    data = [
        (p, str(site).zfill(2), np.ascontiguousarray(y), h)
        for p, site, _, y, h in paths(root)
    ]
    assert len(data) == 1141 and sum(len(y) for _, _, y, _ in data) == 58946
    assert {s for _, s, _, _ in data} == {"08", "09", "10", "13"}
    return data


def sweep(root):
    for p, site, y, h in inputs(root):
        for t in NEW:
            for method in ("H2", "H3"):
                z = solve(method, y, h, t)
                if z["complete"]:
                    assert 0 <= z["U"] - z["L"] < 1000 * t
                yield [p, t, method, z]


def interval(y, h, S):
    if len(S) < 2:
        return 0, 0
    fit = local(y, h, S)
    return (fit[0] * 1000, fit[1] * 1000) if fit else (0, 10**18)


def windows(root):
    from space19l_dev import feed, audit, check
    from space19p_bounds import blocks, SCALE

    for p, site, y, h, c in feed(root):
        w = width(c["S"])
        if w < 4:
            continue
        assert audit(y, h, c) == check(y, h, c) == len(c["S"])
        _, _, el, eh = blocks(h, c)
        d = SCALE // 10**9
        v = np.ascontiguousarray(y)
        n = len(v) - w + 2
        z = [interval(v, h, tuple(range(i, i + w - 1))) for i in range(n)]
        lo = max(x for x, _ in z)
        hi = min((eh + d - 1) // d, max(u for _, u in z))
        fine = 0
        if hi - lo > 2000 or any(
            el - hi * d < t * 1000 * d <= eh - lo * d for t in BANDS
        ):
            for i, (a, b) in enumerate(z):
                if b < lo:
                    continue
                l, u = nano(v[i : i + w - 1], h[i : i + w - 2], ())
                z[i] = max(l, a), min(u, b)
                fine += 1
        assert all(0 <= a <= b for a, b in z)
        yield [p, w, n, max(a for a, _ in z), min(hi, max(b for _, b in z)), fine]


def perturb(root):
    # Evaluate a locked input set only. Its elements never choose perturbations.
    fixed = {
        p: tuple(z["S"])
        for p, t, m, z in old(root, 0)
        if t == 1000 and m == "H2" and z["complete"]
    }
    assert len(fixed) == 1141
    rng = np.random.Generator(np.random.PCG64(191918))
    for p, site, y, h in inputs(root):
        n = len(y)
        noise = rng.choice([-1, 1], (n, 2))
        block = rng.choice([-1, 1], ((n + 4) // 5, 2)).repeat(5, axis=0)[:n]
        pulse = np.zeros_like(noise)
        pulse[rng.integers(n)] = rng.choice([-1, 1], 2)
        for mode, signs in zip(("iid", "block", "pulse"), (noise, block, pulse)):
            for t in (100, 1000, 10000):
                v = y + signs * (t / 10**6)
                full = tuple(range(n))
                S = fixed[p]
                a, b = interval(v, h, full)
                l, u = interval(v, h, S) if S != full else (a, b)
                if S != full and a - u < 10**6 <= b - l:
                    x, z = nano(v, h, ())
                    a, b = max(x, a), min(z, b)
                    if S:
                        x, z = nano(v, h, tuple(i for i in full if i not in S))
                        l, u = max(x, l), min(z, u)
                assert l <= u and a <= b and l <= b
                yield [
                    p,
                    mode,
                    t,
                    0 if S == full else max(0, a - u),
                    0 if S == full else b - l,
                    max(a, l),
                    b,
                ]


def run(root, name, batch):
    assert __debug__ and batch.isalnum()
    folder = root / "space19r/private" / batch
    assert not folder.resolve().is_relative_to(Path(__file__).resolve().parent)
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / (name + ".jsonl")
    start = perf_counter()
    with threadpool_limits(limits=1), out.open("x") as f:
        for i, v in enumerate(dict(B=windows, C=sweep, E=perturb)[name](root), 1):
            f.write(json.dumps(v, separators=(",", ":")) + "\n")
            if i % (100 if name == "B" else 1000) == 0:
                print(name, i, round(perf_counter() - start, 2), flush=True)
    assert i == dict(C=1141 * 12, B=568, E=1141 * 9)[name]
    digest = sha256(out.read_bytes()).hexdigest()
    out.with_suffix(".lock").write_text(digest)
    print("sealed", name, i, digest, flush=True)


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Assertions required")
    run(Path(sys.argv[1]), sys.argv[2], sys.argv[3])
