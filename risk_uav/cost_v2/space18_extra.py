"""Targeted extra starts near changes in the n=100 packing count. Synthetic only."""

from space18_blocks import *
from itertools import product


def attempts():
    # Long centres were the most sensitive to spacing. Preserve even the near misses.
    for t, counts in [(20, (17, 18, 19, 32)), (10, (24, 23, 19))]:
        for m in counts:
            for a, b, c in product(
                range(1, 4), range(m // 2 - 2, m // 2 + 2), range(1, 4)
            ):
                if b <= a or b + c >= m - a:
                    continue
                for j in (17, 30):
                    yield 5, t, m, [0, a, b, b + c, m - a, m], j
    for m in (24, 23):
        for a, b, c in product(range(3, 9), range(9, 15), range(4, 10)):
            if c + m // 6 > m - b + 2:
                continue
            for j in (14, 27):
                yield 4, 10, m, [0, a, b, m - c, m], j
    for t in [10, 20]:
        for a, b, c, d in combinations(range(1, 7), 4):
            for j in (2, 7, 17, 30, 52):
                yield 5, t, 7, [0, a, b, c, d, 7], j


def run(dest):
    guard(dest)
    tic = time.perf_counter()
    best = {}
    for k, (r, t, m, anchors, j) in enumerate(attempts()):
        f = dest / f"extra_{k}.json"
        if f.exists():
            z = json.loads(f.read_bytes())
            assert z["anchors"] == anchors and z["trial"] == j
        else:
            z = seek(r, t, m, anchors, j, 80)
            if not z or z["val"] <= 0:
                print("not positive", k, flush=True)
                continue
            try:
                z["checked"] = integer(z, False)["strict_nm"] / proof.S
            except AssertionError:
                print("not certified", k, flush=True)
                continue
            save(f, z)
        key = r, t, m
        if z["checked"] > best.get(key, 0):
            best[key] = z["checked"]
            print(
                "best",
                k,
                key,
                best[key],
                j,
                anchors,
                round(time.perf_counter() - tic, 1),
                flush=True,
            )
    print("total", k + 1, best, flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
