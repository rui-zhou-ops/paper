"""Public checks by default. --local additionally rechecks the sealed 30-frame pilot."""

import csv, sys, hashlib, json, math, statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
PUB = HERE / "results/spd_pilot"


def rows(file):
    with (PUB / file).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def public():
    if not __debug__:
        raise RuntimeError("Run without -O")
    r = json.loads((PUB / "receipt.json").read_text())
    assert (
        hashlib.sha256(
            (HERE / "SPD_PLAN.md").read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()
        == r["plan"]
    )
    assert r["n"] == 30 and len(r["hashes"]) == 7
    line = rows("stopline.csv")
    assert [int(x["scan"]) for x in line] == list(range(2, 7))
    for z in line:
        assert (
            abs(
                abs(float(z["camera_forward"]) - float(z["lidar_forward"]))
                - float(z["diff_m"])
            )
            < 2e-6
        )
    print(
        "Stop-line median forward discrepancy (m)",
        statistics.median(float(x["diff_m"]) for x in line),
    )
    data = rows("returns.csv")
    assert len(data) == 6
    for name in ("bottom", "middle"):
        q = {x["group"]: x for x in data if x["anchor"] == name}
        all0 = q["all"]
        parts = q["edge"], q["interior"]
        for col in ("n", "within2"):
            assert int(all0[col]) == sum(int(z[col]) for z in parts)
        assert int(all0["n"]) == 24 and int(all0["vehicles"]) == 6
        for col, power in [("mean", 1), ("rmse", 2)]:
            x = sum(int(z["n"]) * float(z[col]) ** power for z in parts) / 24
            assert math.isclose(x ** (1 / power), float(all0[col]), abs_tol=2e-6)
        for z in q.values():
            assert float(z["median"]) <= float(z["p90"]) <= float(z["maximum"])
            assert float(z["mean"]) <= float(z["rmse"])
        print(name, "visible returns only", all0["mean"], all0["median"])


def local():
    from spd_project import sealed, root, sha, pd
    from spd_lidar import match_cloud, stats

    rec, ts, obs = sealed(30)
    assert (
        len(obs) == 361
        and obs.net_id.nunique() == 19
        and not obs.duplicated(["net_id", "frame"]).any()
    )
    for file in ["receipt.json", "returns.csv", "stopline.csv"]:
        assert sha(root(30) / file) == sha(PUB / file)
    out = pd.DataFrame(
        [
            v
            for i, r in enumerate(rec[:6], 1)
            for v in match_cloud(r, obs[obs.frame == i])
        ]
    )
    pd.testing.assert_frame_equal(
        out, pd.read_csv(root(30) / "lidar_obs.csv"), check_exact=False
    )
    for r in rows("returns.csv"):
        g = {"all": out, "edge": out[out.clipped], "interior": out[~out.clipped]}[
            r["group"]
        ]
        for k, v in stats(g[r["anchor"]]).items():
            assert abs(float(r[k]) - v) < 1e-6
    print("Local measurements match published summaries.")


if __name__ == "__main__":
    public()
    if "--local" in sys.argv:
        local()
