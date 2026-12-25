"""Regenerate folded three-point certificates in an empty directory."""

import space18_triangle as th
from space18_spin import *


def generate(folder):
    guard(folder)
    y = np.array([th.FOLD[th.tag(i)] for i in range(19)]) / 100.0
    rows = []
    for s in th.triples():
        e, x = gap(y, s, mode="linear")
        assert e < 19.93
        v = x[1] - x[0]
        if np.linalg.norm(v) > 2.9999:
            v *= 2.9999 / np.linalg.norm(v)
        rows.append(list(s) + np.rint(np.r_[x[0], v] * th.U).astype(int).tolist())
    th.check_three(rows)
    with (folder / "fold.json").open("x", encoding="utf8", newline="") as f:
        f.write("[\n" + ",\n".join(map(json.dumps, rows)) + "\n]\n")


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
