"""Run all portable tests. No arguments, no network or recorded trajectories."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def main():
    if not __debug__ or len(sys.argv) != 1:
        raise ValueError("Enable assertions and omit arguments")
    src = Path(__file__).resolve().parent
    with TemporaryDirectory() as tmp:

        def test(name, *args):
            subprocess.run(
                [sys.executable, "-B", "-S", str(src / name), *args],
                cwd=tmp,
                check=True,
            )

        test("space19j_public.py")
        test("space19k_reuse.py")
        test("space19k_worked.py")
        for name in ["pattern", "interval", "bounds"]:
            dest = Path(tmp) / (name + ".csv")
            test("space19k_" + name + ".py", str(dest))
            ref = src / "results" / "space19k" / dest.name
            if dest.read_text(encoding="utf8") != ref.read_text(encoding="utf8"):
                raise ValueError("Difference in " + dest.name)
            print("Identical table:", dest.name, flush=True)
    print("PASS portable checks through 19K")


if __name__ == "__main__":
    main()
