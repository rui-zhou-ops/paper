"""Descriptive context only. No proposal or tuning. No identifier is exported."""

from space19i_eval import paths, pd, Path, sys, sha, json, width, np, publish
from space19i_verify import T
from math import sqrt


def main(root, folder, out):
    f = folder / "exact/private_exact.jsonl"
    assert sha(f) == (f.parent / "exact.lock").read_text()
    x = []
    for (p, s, mix, y, h), v in zip(
        paths(root), map(json.loads, f.read_bytes().splitlines()), strict=True
    ):
        assert v["path"] == p
        c = v["cert"]
        n = width(c["S"])
        e = sqrt(c["Z"][2 * n] / T) if n else 0.0
        x.append(dict(n=len(y), site=s, mix=mix, h=h, E=e, k=len(c["S"]), span=n))
    d = pd.DataFrame(x)
    data = []
    for label, group in [
        ("all", d),
        *d.groupby("site"),
        ("mixed", d[d.mix > 0]),
        ("single_id", d[d.mix == 0]),
    ]:
        t = [v for h in group.h for v in h]
        row = dict(
            group=label,
            n=len(group),
            positions=group.n.sum(),
            mixed=group.mix.sum(),
            positive=(group.E > 0).sum(),
            over3=(group.k > 3).sum(),
            total=group.k.sum(),
        )
        for k, a in [("h_us", t), ("length", group.n), ("E_m", group.E)]:
            for p, v in zip([0, 50, 90, 100], np.percentile(a, [0, 50, 90, 100])):
                row[f"{k}_p{p}"] = v
        data.append(row)
    publish(data, out, "sample")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    main(*map(Path, sys.argv[1:]))
