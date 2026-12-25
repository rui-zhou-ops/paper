"""Label-free offline reconstruction of existing SPD development tracklets.

The solver acts on disjoint paths simultaneously. Frame identity from the camera
tracklet only, never from annotations. Coordinates in metres, time in seconds.
"""

from pathlib import Path
import sys, json, hashlib
from zipfile import ZipFile

import numpy as np
import pandas as pd
from scipy.linalg import solveh_banded
from threadpoolctl import threadpool_limits
from spd_inventory import PREFIX, INF

HERE = Path(__file__).resolve().parent
DEV = ("08", "09", "10", "13")
SPLIT = HERE / "results/space2/split.csv"
KEY = "site seq section frame tid".split()
TRACK = "site seq section tid".split()
PUBLIC = HERE / "results/space3"
PLAN = HERE / "SPACE3_PLAN.md"
if not __debug__:
    raise RuntimeError("Keep Python assertions enabled")


def hashed(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def read(p, **kw):
    return pd.read_csv(p, dtype={"site": str, "seq": str}, **kw)


def guard(p):
    root = HERE.parents[1]
    if p.resolve().is_relative_to(root):
        raise ValueError("Keep vehicle-level exports outside the repository")
    p.mkdir(exist_ok=True, parents=True)


def save(p, d):
    p.parent.mkdir(exist_ok=True, parents=True)
    if isinstance(d, pd.DataFrame):
        val = d.to_csv(index=False, float_format="%.15g", lineterminator="\n")
    else:
        val = (
            json.dumps(d, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False)
            + "\n"
        )
    if p.exists():
        if p.read_text(encoding="utf-8") != val:
            raise FileExistsError(p)
    else:
        with p.open("x", encoding="utf-8", newline="") as f:
            f.write(val)


def source(previous, src):
    pre = read(previous / "positions.csv")
    split = read(SPLIT)
    allowed = dict(zip(split.seq, split.site))
    assert len(allowed) == 49 and set(allowed.values()) == set(DEV)
    assert pre.seq.map(allowed).equals(pre.site) and not pre.duplicated(KEY).any()
    assert len(pre) == 70232 and set(pre.seq) == set(allowed)
    with ZipFile(src / (PREFIX + ".zip")) as z:
        rows = [
            (v["sequence_id"], int(v["frame_id"]), int(v["image_timestamp"]))
            for v in json.loads(z.read(INF + "data_info.json"))
            if v["sequence_id"] in allowed
        ]
    stamps = pd.DataFrame(rows, columns=["seq", "frame", "stamp"])
    assert len(stamps) == 7480 and not stamps.duplicated(["seq", "frame"]).any()
    assert stamps.groupby("seq").size().eq(split.set_index("seq").scans).all()
    d = pre.merge(stamps, on=["seq", "frame"], how="left", validate="many_to_one")
    assert d.notna().all().all() and d[KEY].equals(pre[KEY])
    d = d.sort_values(TRACK + ["frame"]).reset_index(drop=True)
    assert len(d[TRACK[:-1]].drop_duplicates()) == 57
    dt = d.groupby(TRACK).stamp.diff() / 1e6
    gap = d.groupby(TRACK).frame.diff()
    assert (dt.dropna() > 0).all() and (gap.dropna() >= 1).all()
    d["path"] = (dt.isna() | (dt > 0.25) | (gap > 2)).cumsum()
    spans = d.groupby("path").size()
    info = dict(
        paths=len(spans),
        singletons=int((spans == 1).sum()),
        tracks=int(dt.isna().sum()),
        breaks=int((dt.gt(0.25) | gap.gt(2)).sum()),
        min_dt=dt.min(),
        median_dt=dt.median(),
        max_dt=dt.max(),
        missing_one=int(gap.eq(2).sum()),
        frames=len(stamps),
        sites=sorted(d.site.unique()),
        sequences=len(allowed),
        detections=len(d),
    )
    return d, info


def xy(d, name):
    return d[[name + "_x", name + "_y"]].to_numpy(float)


def add(d, name, x):
    assert np.isfinite(x).all() and len(x) == len(d)
    d[name + "_x"], d[name + "_y"] = x.T


def norm(x):
    return np.linalg.norm(x, axis=-1)


class PathSystem:
    """Compact lower 3 diagonals of the speed/acceleration normal matrices."""

    def __init__(self, d):
        path = d.path.to_numpy()
        boundaries = path[1:] != path[:-1]
        assert 1 + boundaries.sum() == d.path.nunique()
        self.start = np.maximum.accumulate(
            np.where(np.r_[True, boundaries], np.arange(len(path)), 0)
        )
        self.i = i = np.flatnonzero(~boundaries)
        self.j = j = np.flatnonzero(~(boundaries[1:] | boundaries[:-1]))
        delta = np.diff(d.stamp.to_numpy()) / 1e6
        assert (delta[i] > 0).all()
        v = 1 / delta[i]
        l, r = delta[j], delta[j + 1]
        a, b = 2 / (l * (l + r)), 2 / (r * (l + r))
        self.D1 = (i, [-v, v])
        self.D2 = (j, [a, -(a + b), b])
        self.V = self.normal(len(path), *self.D1)
        self.A = self.normal(len(path), *self.D2)

    @staticmethod
    def normal(n, indices, coeff):
        band = np.zeros((3, n))
        for k, ck in enumerate(coeff):
            for m in range(k + 1):
                band[k - m, indices + m] += ck * coeff[m]
        return band

    @staticmethod
    def diff(x, op):
        i, c = op
        return sum(x[i + k] * v[:, None] for k, v in enumerate(c))

    def fit(
        self, y, scale=1.0, speed=20.0, accel=3.0, robust=False, limit=160, tol=1e-6
    ):
        # Subtract a separate translation on each path, avoiding cancellation.
        origin = y[self.start]
        y = y - origin
        s = np.broadcast_to(np.asarray(scale, float), len(y))
        assert (s > 0).all()
        D = np.zeros_like(self.A)
        if speed:
            D += self.V / (speed * speed)
        if accel:
            D += self.A / (accel * accel)

        def energy(x):
            u = np.sum((x - y) ** 2, axis=1) / s**2
            loss = u / (np.sqrt(1 + u / 2.25) + 1) if robust else 0.5 * u
            J = loss.sum()
            if speed:
                J += 0.5 * np.sum((self.diff(x, self.D1) / speed) ** 2)
            if accel:
                J += 0.5 * np.sum((self.diff(x, self.D2) / accel) ** 2)
            return J

        x = y.copy()
        init = last = energy(x)
        for it in range(1, limit + 1):
            w = 1 / s**2
            if robust:
                w = w / np.sqrt(1 + np.sum((x - y) ** 2, axis=1) * w / 2.25)
            ab = D.copy()
            ab[0] += w
            z = solveh_banded(ab, w[:, None] * y, lower=True)
            change = norm(z - x).max()
            x = z
            J = energy(x)
            assert J <= last + 1e-9 * max(1, last), (it, last, J)
            last = J
            if not robust or change < tol:
                break
        return x + origin, dict(
            iterations=it,
            delta=change,
            converged=bool(not robust or change < tol),
            initial=init,
            final=J,
            robust=robust,
            speed=speed,
            accel=accel,
        )


def scale(d, name="R"):
    return np.clip(d[name + "_Q1"].to_numpy() / 2, 0.5, 8)


SETTINGS = {
    # input, weighted, speed, accel, robust
    "V": ("R", False, 20, 0, False),
    "A3": ("R", False, 0, 3, False),
    "VA": ("R", False, 20, 3, False),
    "Q": ("R", True, 20, 3, False),
    "TA": ("R", True, 0, 3, True),
    "T": ("R", True, 20, 3, True),
    "HT": ("H", True, 20, 3, True),
    "Tv10": ("R", True, 10, 3, True),
    "Tv40": ("R", True, 40, 3, True),
    "Ta15": ("R", True, 20, 1.5, True),
    "Ta60": ("R", True, 20, 6, True),
}
METHODS = ["H", "S", "F", "R", "MA", *SETTINGS]


def run(previous, src, out):
    guard(out)
    d, info = source(previous, src)
    print(info, flush=True)
    op = PathSystem(d)
    ma = (
        d.groupby("path")[["R_x", "R_y"]]
        .rolling(5, center=True, min_periods=1)
        .mean()
        .droplevel(0)
        .sort_index()
    )
    add(d, "MA", ma.to_numpy())
    logs = {}
    for name, (base, w, v, a, ro) in SETTINGS.items():
        z, status = op.fit(xy(d, base), scale(d, base) if w else 1.0, v, a, ro)
        add(d, name, z)
        logs[name] = dict(**status, base=base, weighted=w)
        print(name, status, flush=True)
    save(out / "positions.csv", d)
    # Record aggregate convergence before inspecting any vehicle references.
    save(
        PUBLIC / "solver.json",
        dict(
            solver=logs,
            source=info,
            plan=hashed(PLAN),
            prior=hashed(HERE / "results/space2/extra.json"),
            positions=hashed(out / "positions.csv"),
            input=hashed(previous / "positions.csv"),
        ),
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        run(*map(Path, sys.argv[1:]))
