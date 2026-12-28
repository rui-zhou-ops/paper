"""Offline regression and exact audit of synthetic data and aggregate tables."""

import subprocess
from collections import Counter
import csv
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


def totals(folder):
    """Reconcile the four site groups with the complete joint count table."""

    def rows(name):
        with (folder / (name + ".csv")).open(encoding="utf8", newline="") as f:
            return list(csv.DictReader(f))

    sites = ("08", "09", "10", "13")

    def counts(groups):
        t = Counter()
        for r in rows("transition"):
            if r["group"] in groups:
                t[int(r["exact"]), int(r["approx"])] += int(r["count"])
        return t

    joint = counts(["all"])
    assert joint == counts(sites)
    assert [sum(z for (a, b), z in joint.items() if a == i) for i in range(8)] == [
        123,
        0,
        3,
        832,
        143,
        29,
        9,
        2,
    ]
    assert [sum(z for (a, b), z in joint.items() if b == i) for i in range(8)] == [
        124,
        0,
        3,
        901,
        101,
        11,
        1,
        0,
    ]
    assert sum(z for (a, b), z in joint.items() if b > 3 and a > b) == 16
    for name, keys in [
        ("exact", "n total approx extra unique_positive"),
        ("sample", "positions mixed positive over3"),
        ("stability", "e_3 e_6 e_9"),
        ("quality", "n size W span both"),
    ]:
        table = {r["group"]: r for r in rows(name) if r.get("method", "I2") == "I2"}
        for key in keys.split():
            assert sum(int(table[k][key]) for k in sites) == int(table["all"][key])
    print("OK site totals and support marginals", flush=True)


def main():
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    here = Path(__file__).resolve().parent
    totals(here / "results" / "space19i")
    with TemporaryDirectory() as tmp:

        def execute(name, *args):
            subprocess.run(
                [sys.executable, "-B", "-S", str(here / name), *args],
                cwd=tmp,
                check=True,
            )

        execute("space19i_public.py")
        for test in ("grid", "spin", "stress", "dynamic"):
            name = test + ".csv"
            dest = Path(tmp) / name
            execute("space19j_" + test + ".py", str(dest))
            reference = here / "results" / "space19j" / name
            if reference.read_text(encoding="utf8") != dest.read_text(encoding="utf8"):
                raise ValueError("Difference in " + name)
            print("Identical table:", name, flush=True)


if __name__ == "__main__":
    main()
