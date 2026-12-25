"""Standard-library checks for public 0058 results. No images, private models or new inference."""

from pathlib import Path
import csv
import json
import math
import hashlib

HERE = Path(__file__).resolve().parent
PUB = HERE / "results/spd_0058"


def table(name):
    with (PUB / (name + ".csv")).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def main():
    if not __debug__:
        raise RuntimeError("Run without -O")
    r = json.loads((PUB / "receipt.json").read_text())
    plan = (HERE / "SPD_PLAN.md").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(plan).hexdigest() == r["plan"] and r["n"] == 251
    assert all(len(r[k]) == 64 for k in ("frames", "pairs_sha256", "label_sha256"))
    data = table("errors")
    count = table("counts")[0]
    assert int(count["frames"]) == 251
    assert int(count["over10_far"]) <= int(count["over10"]) <= int(count["matched"])
    for method in ["bottom", "middle"]:
        d = {z["group"]: z for z in data if z["anchor"] == method}
        a = d.pop("all")
        assert set(d) == {"under30", "30to60", "60plus"}
        for col in ["n", "within2", "group_labels"]:
            assert int(a[col]) == sum(int(s[col]) for s in d.values())
        for name, k in [("mean", 1), ("rmse", 2)]:
            val = sum(int(s["n"]) * float(s[name]) ** k for s in d.values()) / int(
                a["n"]
            )
            assert math.isclose(val, float(a[name]) ** k, rel_tol=5e-8)
        for v in [a, *d.values()]:
            assert int(v["matched"]) == int(count["matched"]) == int(a["n"])
            assert int(v["all_predictions"]) == int(count["roi_boxes"])
            assert (
                int(v["all_labels"]) == int(count["gt_boxes"]) == int(a["group_labels"])
            )
            assert int(v["matched_unprojectable"]) == 0
            assert float(v["median"]) <= float(v["p90"]) <= float(v["maximum"])
            for key, col in [
                ("within2_matched", "n"),
                ("within2_all_ref", "group_labels"),
            ]:
                assert math.isclose(
                    float(v[key]), int(v["within2"]) / int(v[col]), abs_tol=1e-8
                )
    links = {v["method"]: v for v in table("links")}
    assert set(links) == {"net", "count", "fixed2", "score"}
    for method, v in links.items():
        k, bad = int(v["auto"]), int(v["failed"])
        assert k + int(v["manual"]) == int(count["events"])
        assert bad == sum(int(v[s]) for s in ("unknown", "wrong", "returns"))
        assert k == bad + int(v["direct"]) + int(v["skip"])
        assert (
            math.isclose(float(v["risk"]), bad / k, abs_tol=1e-8)
            if k
            else not v["risk"]
        )
        ok = k > 0 and 10 * bad <= k and k > int(links["fixed2"]["auto"])
        assert str(ok) == v["passes"]
    assert (
        float(count["max_scene"]) < 0.9
        and links["net"]["auto"] == links["count"]["auto"] == "0"
    )
    print("0058: plan, aggregate distances, coverage, risk and workload checks passed.")


if __name__ == "__main__":
    main()
