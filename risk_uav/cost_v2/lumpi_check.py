"""Check LUMPI public aggregates. Optional --local for an audit of all scored pairs."""

import csv, sys, math, hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
PUB = HERE / "results/lumpi"


def rows(name):
    with (PUB / (name + ".csv")).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def public():
    if not __debug__:
        raise RuntimeError("Run with assertions")
    pins = {r["input"]: r["sha256"] for r in rows("digests")}
    assert (
        pins["LUMPI_PLAN.md"]
        == hashlib.sha256(
            (HERE / "LUMPI_PLAN.md").read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()
    )
    c = rows("counts")[0]
    assert int(c["frames"]) == 8120 and float(c["max_dt_ms"]) <= 1000 / 60
    assert (
        0
        < int(c["common"])
        <= int(c["matched"])
        <= min(int(c["roi_boxes"]), int(c["gt_boxes"]))
    )
    a = rows("errors")
    assert len(a) == 8
    for method in ("ground", "center"):
        allrow = next(r for r in a if r["region"] == "all" and r["method"] == method)
        rest = [r for r in a if r["region"] != "all" and r["method"] == method]
        for k, b in (
            ("n", "common"),
            ("reference", "gt_boxes"),
            ("matched", "matched"),
        ):
            assert int(c[b]) == int(allrow[k]) == sum(int(r[k]) for r in rest)
        for k in ("mean", "rmse", "within1", "within2"):
            power = 2 if k == "rmse" else 1
            avg = sum(float(r[k]) ** power * int(r["n"]) for r in rest) / int(
                c["common"]
            )
            assert math.isclose(avg, float(allrow[k]) ** power, rel_tol=1e-7)
    for r in rows("continuity"):
        assert (
            0 <= int(r["full"]) <= int(r["one80"]) <= int(r["seen"]) <= int(r["cars"])
        )
        if r["group"] == "all":
            assert r["cars"] == c["gt_cars"] and r["seen"] == c["cars_seen"]
            assert (
                r["one80"]
                == c[("sort" if r["method"] == "raw" else "net") + "_one_id_80"]
            )
    links = {r["method"]: r for r in rows("links")}
    assert set(links) == {"net", "count", "fixed2", "score"}
    for m, r in links.items():
        k = int(r["auto"])
        failed = int(r["failed"])
        assert failed == sum(int(r[key]) for key in ("unknown", "wrong", "returns"))
        assert failed + int(r["direct"]) + int(r["skip"]) == k
        assert k + int(r["manual"]) == int(c["events"])
        assert bool(k) == bool(r["risk"])
        if k:
            assert math.isclose(failed / k, float(r["risk"]), abs_tol=1e-8)
        assert (r["passes"] == "True") == bool(
            k and failed * 10 <= k and k > int(links["fixed2"]["auto"])
        )
    print("Public counts, subgroups, errors, continuity and decision audit passed")


def local():
    from lumpi_project import B, D, sealed, sha, pd, np
    from lumpi_eval import OUT

    meta, est = sealed()
    for p in PUB.glob("*.csv"):
        assert p.read_bytes().replace(b"\r\n", b"\n") == (OUT / p.name).read_bytes()
    h = {r["input"]: r["sha256"] for r in rows("digests")}
    assert h["Label.csv"] == sha(D / "Label.csv") and h["receipt.json"] == sha(
        B / "receipt.json"
    )
    ref = pd.read_csv(B / "reference_and_errors.csv")
    aligned = ref.dropna(subset=["net_id"])
    assert (
        not aligned.duplicated(["frame", "gid"]).any()
        and not aligned.duplicated(["frame", "net_id"]).any()
    )
    assert len(aligned) == int(rows("counts")[0]["matched"])
    d = ref.dropna(subset=["ground_m", "center_m"])
    for r in rows("errors"):
        if r["region"] != "all":
            continue
        k = r["method"]
        a = np.sqrt((d.gx - d[k + "_x"]) ** 2 + (d.gy - d[k + "_y"]) ** 2)
        np.testing.assert_allclose(a, d[k + "_m"], atol=1e-5)
        np.testing.assert_allclose(
            [
                a.mean(),
                a.median(),
                a.quantile(0.9),
                np.mean(a * a) ** 0.5,
                (a <= 2).mean(),
            ],
            [float(r[x]) for x in ("mean", "median", "p90", "rmse", "within2")],
            atol=1e-6,
        )
    print("Local inputs, one-to-one pairs and metre errors verified")


if __name__ == "__main__":
    public()
    if "--local" in sys.argv:
        local()
