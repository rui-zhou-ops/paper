"""Descriptive post hoc counts over already sealed arrays. No new fit."""

from space19r_report import join, save, records, json, Path, sha256, sys, BANDS
from space19r_dev import old


def follow(root, folder, out):
    X = join(root, folder)
    group = [
        d
        for d in X.values()
        if d["w"] >= 4 and d["r"][1000][1] < d["w"] and d["accept"][1000] == -1
    ]
    assert len(group) == 86
    rows = []
    for t in BANDS:
        rows.append(
            dict(
                um=t,
                miss1=len(group),
                passing_later=sum(d["accept"][t] == 1 for d in group),
                excluded_later=sum(d["accept"][t] == -1 for d in group),
                gap_ge=sum(d["gap"][0] >= t * 1000 for d in group),
                gap_lt=sum(d["gap"][1] < t * 1000 for d in group),
            )
        )
    save(out, "follow", rows)
    default = {p: z["S"] for p, t, m, z in old(root, 0) if m == "H2"}
    I = root / "space19i/bench"
    payload = (I / "private_0.jsonl").read_bytes()
    assert (
        sha256(payload).hexdigest()
        == json.loads((I / "lock.json").read_bytes())["files"][0]
    )
    reference = {
        x["path"]: x["z"]["S"]
        for x in map(json.loads, payload.splitlines())
        if x["m"] == "I2"
    }
    assert default.keys() == reference.keys() == X.keys()
    counts = [sum(d["r"][t][1] < d["r"][t][2] for t in BANDS) for d in X.values()]
    print(
        "distinct conflict segments",
        sum(z > 0 for z in counts),
        "maximum multiplicity",
        max(counts),
    )
    print(
        "increases in J",
        sum(
            d["r"][a][2] < d["r"][b][2]
            for d in X.values()
            for a, b in zip([0] + BANDS, BANDS)
        ),
    )
    print("H2 vs I2 sets equal", sum(default[p] == reference[p] for p in X))
    print("verified", sum(d["gap"][0] > 0 for d in X.values() if d["w"] >= 4))
    print("total E interval checks", len(records(folder, "E")))


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Assertions required")
    follow(*map(Path, sys.argv[1:]))
