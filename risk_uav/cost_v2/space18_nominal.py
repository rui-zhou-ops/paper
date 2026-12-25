"""Construct the public two-spacing table using LP proposals and exact verification."""

from space18_transfer import *
from space18_skips import verify, upper, lower, product
import json


def build_case(steps):
    h = tuple(a * 100000 for a in steps)
    d = list(map(str, necessary(h, True)))
    v = lower(steps, d)
    for shares in [
        (0.2, 0.8, 0.5, 0.2, 0.8),
        (0.1, 0.9, 0.5, 0.1, 0.9),
        (0.5, 0.5, 0.5, 0.5, 0.5),
        (0.25, 0.6, 0.5, 0.4, 0.75),
        (0.35, 0.75, 0.6, 0.25, 0.65),
    ]:
        point = LP(h, shares, True, True)
        if point is False:
            continue
        X = json.loads(json.dumps(point, default=str))
        try:
            z = upper(steps, X)
        except AssertionError:
            continue
        if z == v:
            return dict(steps=steps, radius=str(v), dual=d, projection=X)
    raise ValueError(steps, v)


if __name__ == "__main__":
    d = Path(sys.argv[1])
    guard(d)
    table = [build_case(x) for x in product([1, 2], repeat=5)]
    print("sharp", len(table))
    with (d / "skips.json").open("x", encoding="utf-8", newline="") as f:
        f.write("[\n" + ",\n".join(map(json.dumps, table)) + "\n]\n")
