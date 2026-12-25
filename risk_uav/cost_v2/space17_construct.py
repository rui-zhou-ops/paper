"""Generate public integer certificates from the chosen searches, no road files."""

from space17_find import *
import space17_verify as proof
import csv


def integer(d, cyc):
    r, n, t = d["r"], d["n"], d["t"]
    v = np.rint(np.array(d["x"]) * (1 - 1e-6) * proof.S).astype("int64")
    if cyc:
        y = v[:n]
        X = v[n:].reshape(-1, 2 * r, 2)
    else:
        y, X = v[0], v[1:]
        if "anchors" not in d:
            # all combinations(range(n), n-1) omit n-1,n-2,...,0
            X = X[::-1]
    w = np.rint(np.array(d["w"]) * 1e16).astype("int64")
    q = dict(
        r=r,
        n=n,
        t=t,
        kind="cyclic" if cyc else "isolated",
        anchors=d.get("anchors", list(range(n))),
        y=y.tolist(),
        X=X.tolist(),
        w=w.tolist(),
    )
    q["strict_nm"] = proof.verify(q)
    return q


def candidates(b):
    def old(name, fn):
        p = b / (name + ".json")
        if not p.exists():
            ans = fn()
            save(p, ans)
        return json.loads(p.read_bytes())

    for t in (10, 20):
        for r in (3, 4, 5):
            a = old(f"candidate_{r}_{t}_1", lambda: search(r, t, True))
            z = old(f"polish_{r}_{t}", lambda: polish(r + 1, r, t, True, a["w"][r:]))
            v = old(f"cyc2_{r}_{t}", lambda: periodic(r, t, z["w"][r:], 3))
            yield integer(v, True)
            d = old(f"candidate_{r}_{t}_0", lambda: search(r, t, False))
            if r < 5:
                yield integer(d, False)
            lens = {
                (4, 10): [(26, 55)],
                (5, 10): [(12, 55), (45, 29), (90, 19)],
                (5, 20): [(12, 29), (32, 55), (65, 19)],
            }
            for m, steps in lens.get((r, t), []):
                stem = {29: "more", 19: "final", 55: "improve"}[steps]
                v = old(f"{stem}_{r}_{t}_{m}", lambda: expand(d, t, m, steps))
                yield integer(v, False)


def main(b, out):
    guard(b)
    records = list(candidates(b))
    for r in records:
        print(r["r"], r["n"], r["t"], r["kind"], r["strict_nm"] / proof.S)
    out.mkdir(exist_ok=True, parents=True)
    with (out / "witnesses.json").open("x", encoding="utf8", newline="") as f:
        for i, row in enumerate(records):
            f.write(
                ("[" if i == 0 else ",") + json.dumps(row, separators=(",", ":")) + "\n"
            )
        f.write("]\n")
    bounds = proof.bounds(records)
    with (out / "bounds.csv").open("x", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(bounds[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(bounds)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
