"""Audit public aggregates only. No video, labels, model, or third-party modules."""

import csv
import hashlib
import json
from pathlib import Path
from math import isclose

HERE = Path(__file__).resolve().parent
DATA = HERE / "results" / "fixed_pilot"


def table(name):
    with (DATA / (name + ".csv")).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def check():
    if not __debug__:
        raise RuntimeError("Run without -O")
    plan = (HERE / "FIXED_PILOT_PLAN.md").read_bytes().replace(b"\r\n", b"\n")
    assert (
        hashlib.sha256(plan).hexdigest() == (DATA / "plan.sha256").read_text().strip()
    )
    receipt = json.loads((DATA / "sealed.json").read_text())
    assert set(receipt) == {"locked", "pred", "evidence"}
    assert all(len(bytes.fromhex(v)) == 32 for v in receipt.values())
    media = json.loads((DATA / "media.json").read_text())
    assert set(media) == {"fix_rene", "fix_sherbrooke"}
    cov, cmp, diag, track, reg = map(
        table, ("coverage", "comparison", "diagnosis", "trackers", "stability")
    )
    assert list(map(len, (cov, cmp, diag, track, reg))) == [6, 24, 8, 4, 80]
    for name, m in media.items():
        rows = [v for v in reg if v["seq"] == name]
        assert {int(v["frame"]) for v in rows} == set(range(26, 1002, 25))
        assert all(0 <= float(v["max_shift_px"]) < 1 for v in rows)
        z = {int(r["offset"]): r for r in cov if r["seq"] == name}
        assert set(z) == {0, -1, 1}
        c = {k: int(v) for k, v in z[0].items() if k not in ("seq", "max_scene")}
        assert c["frames"] == m["frames"] == 1001
        assert c["roi_boxes"] == m["roi_rows"] <= m["full_rows"]
        assert c["direct_events"] <= c["eligible_events"] <= c["events"]
        assert c["eligible_events"] <= c["eligible"] <= c["candidates"]
        assert c["sort_majority_hits"] <= c["net_majority_hits"] <= c["matched"]
        d = {r["band"]: r for r in diag if r["seq"] == name}
        assert set(d) == {"all", "under20", "20to40", "40plus"}
        for key in ("n", "inside", "det10", "det30", "full", "roi"):
            assert int(d["all"][key]) == sum(
                int(r[key]) for k, r in d.items() if k != "all"
            )
        assert int(d["all"]["n"]) == c["gt_boxes"]
        assert int(d["all"]["roi"]) == c["matched"]
        trackers = {r["tracker"]: r for r in track if r["seq"] == name}
        assert set(trackers) == {"byte", "sort"}
        for r in trackers.values():
            assert int(r["one_id_80"]) <= int(r["seen"]) <= c["gt_cars"]
            assert (
                int(r["majority_hits"])
                <= int(r["matched"])
                <= min(int(r["boxes"]), c["gt_boxes"])
            )
        for key, ref in (
            ("matched", "matched"),
            ("seen", "cars_seen"),
            ("one_id_80", "sort_one_id_80"),
            ("boxes", "roi_boxes"),
            ("tracks", "tracks"),
            ("majority_hits", "sort_majority_hits"),
        ):
            assert int(trackers["sort"][key]) == c[ref]
        for off in (0, -1, 1):
            group = {
                r["method"]: r
                for r in cmp
                if r["seq"] == name and int(r["offset"]) == off
            }
            assert set(group) == {"net", "count", "fixed2", "score"}
            for key, r in group.items():
                a, e = int(r["auto"]), int(r["failed"])
                assert a + int(r["manual"]) == int(r["events"]) == c["events"]
                assert e == sum(int(r[k]) for k in ("unknown", "wrong", "returns"))
                assert e + int(r["skip"]) + int(r["direct"]) == a
                if a:
                    assert isclose(float(r["risk"]), e / a)
                else:
                    assert not r["risk"]
                if a and key in ("count", "net"):
                    assert 0 <= float(r["predicted_loss"]) <= 0.10
                else:
                    assert not r["predicted_loss"]
                passed = a > int(group["fixed2"]["auto"]) and 10 * e <= a
                assert r["passes"] == str(passed) == "False"
                if off == 0:
                    continue
                assert all(v == original[key][k] for k, v in r.items() if k != "offset")
            if off == 0:
                original = group
        print(
            name,
            c["matched"],
            "/",
            c["gt_boxes"],
            "matched; net/fixed2 manual",
            original["net"]["manual"],
            original["fixed2"]["manual"],
        )
    assert sum(v["roi_rows"] for v in media.values()) == 8208
    print("Public consistency checks passed. No private data read.")


if __name__ == "__main__":
    check()
