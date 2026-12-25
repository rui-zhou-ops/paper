"""Regenerate the positive finite witnesses in an empty local directory."""

from space18_blocks import *
from space18_bounds import pair, bounds
from space18_times import write
from space18_extra import attempts

# Includes the near misses, regardless of whether they change the table.
CHOICE = [
    ("isolated/block_5_10_8_2", 5, 10, [0, 1, 4, 5, 7, 8], 2, 56),
    ("isolated/block_5_20_8_52", 5, 20, [0, 1, 3, 4, 7, 8], 52, 56),
    ("isolated/block_5_10_27_7", 5, 10, [0, 2, 12, 13, 25, 27], 7, 64),
    ("extra/extra_156", 5, 20, [0, 1, 9, 10, 18, 19], 17, 80),
    ("isolated/block_5_20_40_7", 5, 20, [0, 2, 19, 20, 38, 40], 7, 68),
    ("isolated/block_5_10_79_8", 5, 10, [0, 9, 15, 41, 56, 79], 8, 68),
    ("isolated/block_5_20_18_17", 5, 20, [0, 1, 8, 9, 17, 18], 17, 64),
    ("extra/extra_826", 4, 10, [0, 7, 12, 17, 24], 14, 80),
    ("extra/extra_294", 5, 10, [0, 1, 11, 12, 23, 24], 17, 80),
]


def run(folder, cache=None):
    guard(folder)

    def get(stem, make):
        if cache is None:
            return make()
        return json.loads((cache / (stem + ".json")).read_bytes())

    model = Chain(4, 2, 20, "grid")
    z = get(
        "candidates/chain_4_2_20_grid_118",
        lambda: model.iterate(initial(4, 2, 20, 118), 32),
    )
    w = np.array(z["w"])
    _, x, _, _ = model.solve(w)

    def grid(v):
        return np.rint(v * (1 - 1e-6) * proof.S).astype("int64").tolist()

    d = dict(
        r=4,
        t=20,
        n=9,
        kind="shared",
        y=grid(x[:9]),
        w=np.rint(w * 1e16).astype("int64").tolist(),
        X=[grid(v) for v in model.paths(x)],
    )
    d["strict_nm"] = pair(d)
    ans = [d]
    for stem, r, t, a, j, K in CHOICE:
        if "extra/" in stem:
            assert list(attempts())[int(stem.split("_")[-1])] == (r, t, a[-1], a, j)
        z = get(stem, lambda: seek(r, t, a[-1], a, j, K))
        assert z["anchors"] == a
        ans.append(integer(z, False))
    with (folder / "blocks.json").open("x", encoding="utf8", newline="") as f:
        f.write("[\n" + ",\n".join(map(json.dumps, ans)) + "\n]\n")
    b = bounds(json.loads((proof.P / "witnesses.json").read_bytes()), ans)
    print("strict margins", [(z["n"], z["strict_nm"]) for z in ans])
    print(
        "open",
        [
            (z["t"], z["r"], z["cm"], z["low"], z["high"])
            for z in b
            if z["low"] != z["high"]
        ],
    )
    write(folder, "bounds.csv", b)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
