"""Post-lock alternative to escalating the lower bound; no historical solutions."""

from space19g_prove import (
    json,
    sha,
    receipts,
    paths,
    sys,
    Path,
    IntegerProof,
    sq,
    US,
    accumulate,
    combinations,
    now,
)
import csv


def audit(root, dest, out):
    events = receipts(dest, 0)
    folder = dest / "proof"
    file = folder / "private.jsonl"
    assert sha(file) == json.loads((folder / "lock.json").read_bytes())["rows"]
    table = {a["path"]: a for a in map(json.loads, file.read_bytes().splitlines())}
    rows = []
    for p, site, _, y, h in paths(root):
        a = table[p]
        if a["p1"] >= a["seed"]:
            continue
        L = events[p, "D0"]["1000"]["L"]
        start = now()
        P = IntegerProof(y, h)
        T = list(accumulate(h, initial=0))
        good = L >= 1000
        count = 0
        for i, j in combinations(range(len(y)), 2):
            d = sq(tuple(v - u for v, u in zip(P.y[i], P.y[j])))
            if d * US**2 > ((30 * (T[j] - T[i]) + 2 * (L - 1000)) * P.D) ** 2:
                good = False
            count += 1
        elapsed = now() - start
        rows.append((site, count, good, elapsed, a["seed"]))
    with (out / "pairs.csv").open("w", encoding="utf8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["group", "examined", "pairs", "all_excluded", "tight", "extra_s"])
        for site in ["all", "08", "09", "10", "13"]:
            q = [z for z in rows if site == "all" or z[0] == site]
            w.writerow(
                [
                    site,
                    len(q),
                    sum(z[1] for z in q),
                    sum(z[2] for z in q),
                    sum(z[2] and z[4] == 3 for z in q),
                    sum(z[3] for z in q) / 1e9,
                ]
            )


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    audit(*map(Path, sys.argv[1:]))
