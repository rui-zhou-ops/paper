"""Measure two endpoint observations and estimate support using old videos only."""

from dataclasses import dataclass
from pathlib import Path
from collections import defaultdict

from paths_model import PAIR, probability, evidence, require, np, pd
from paths_opt import prepare
from attributes_vision import TRAIN, VIDEOS
from separation import digest

BLOCKS = ("valid", "type", "colour", "pattern", "shape", "motion")
FITS = {
    "base16": (),
    "fusion": BLOCKS,
    **{"omit_" + b: tuple(k for k in BLOCKS if k != b) for b in BLOCKS},
}


@dataclass
class Endpoint:
    width: float
    height: float
    velocity: np.ndarray
    travel: float
    compensated: bool
    support: float
    peak: float
    category: int
    certainty: float
    colour: np.ndarray
    variation: float
    pattern: np.ndarray
    texture: np.ndarray

    @property
    def weak(self):
        # A stationary object alone never triggers this gate.
        return self.support < 2 / 3 or (
            self.compensated and self.travel < 0.04 and self.peak < 0.50
        )

    @property
    def moving(self):
        return self.compensated and self.travel >= 0.12


def summarize(rows, camera):
    t = rows[:, 0].astype(int)
    lower, upper = t[0], t[-1]
    dt = upper - lower
    wh = np.median(rows[:, 4:6], axis=0)
    center = rows[:, 2:4] + rows[:, 4:6] / 2
    delta = center[-1] - center[0] - (camera[upper, :2] - camera[lower, :2])
    reliable = dt > 0 and camera[lower + 1 : upper + 1, 2].min() > 0
    travel = np.linalg.norm(delta) / max(8, np.linalg.norm(wh))
    votes = rows[:, 6:9]
    valid = votes.max(axis=1) >= 0.25
    counts = (votes >= 0.25).sum(axis=0)
    lab = np.median(rows[:, 9:12], axis=0)
    return Endpoint(
        *wh,
        delta / max(dt, 1),
        travel,
        bool(reliable),
        valid.mean(),
        votes.max(),
        int(np.argmax(counts)),
        counts.max() / len(rows),
        lab,
        np.median(np.linalg.norm(rows[:, 9:12] - lab, axis=1)),
        np.median(rows[:, 12:39], axis=0),
        np.median(rows[:, 39:47], axis=0)
    )


def endpoints(views, folder, seqs):
    results = {}
    for s in seqs:
        path = folder / s
        with np.load(views / (s + ".npz"), allow_pickle=False) as cache:
            require(
                cache["sort"].item() == digest(path / "sort.txt")
                and cache["frames"].item() == (path / "frames.sha256").read_text(),
                "Stale observations",
            )
            samples = cache["views"]
            camera = cache["camera"]
        require(
            samples.shape[1] == 47 and np.isfinite(samples).all(),
            "Invalid visual input",
        )
        obs = {(int(r[1]), int(r[0])): r for r in samples}
        times = defaultdict(list)
        for t, k in np.loadtxt(
            path / "sort.txt", delimiter=",", usecols=(0, 1), ndmin=2
        ):
            times[int(k)].append(int(t))
        for k, series in times.items():
            for side, part in (("head", series[:5]), ("tail", series[-5:][::-1])):
                indices = sorted({part[0], part[(len(part) - 1) // 2], part[-1]})
                selected = np.array([obs[k, t] for t in indices])
                results[s, k, side] = summarize(selected, camera)
    return results


def compare(a, b):
    dw, dh = np.abs(np.log([a.width / b.width, a.height / b.height]))
    ar = abs(np.log((a.width / a.height) / (b.width / b.height)))
    scale = abs(np.log(a.width * a.height / (b.width * b.height)))
    discrepancy = np.linalg.norm(a.colour - b.colour)
    noise = a.variation + b.variation
    pattern = np.sqrt(np.mean((a.pattern - b.pattern) ** 2))
    texture = np.abs(a.texture - b.texture).sum() / 2
    u, v = a.velocity, b.velocity
    speed1, speed2 = np.linalg.norm(u), np.linalg.norm(v)
    direction = a.moving and b.moving
    cosine = float(u @ v / max(speed1 * speed2, 1e-9)) if direction else 0.0
    reliable_type = min(a.certainty, b.certainty) >= 2 / 3
    category = reliable_type and a.category != b.category
    colour = discrepancy > max(24, 3 * noise)
    shape = scale > np.log(2.5) or ar > np.log(1.8)
    paint = pattern > 10 and texture > 0.25
    opposite = direction and cosine < -0.5
    conflict = opposite or sum(map(int, [category, colour, shape, paint])) >= 2
    return dict(
        valid_old=a.support,
        valid_new=b.support,
        valid_peak1=a.peak,
        valid_peak2=b.peak,
        valid_static1=int(a.compensated and a.travel < 0.04),
        valid_static2=int(b.compensated and b.travel < 0.04),
        type_diff=int(category),
        type_conf=min(a.certainty, b.certainty),
        type_old=a.category if a.certainty else -1,
        type_new=b.category if b.certainty else -1,
        colour_lab=discrepancy,
        colour_ab=np.linalg.norm(a.colour[1:] - b.colour[1:]),
        colour_L=abs(a.colour[0] - b.colour[0]),
        colour_noise=noise,
        colour_diff=int(colour),
        pattern_rms=pattern,
        pattern_hist=texture,
        pattern_diff=int(paint),
        shape_width=dw,
        shape_height=dh,
        shape_ratio=ar,
        shape_area=scale,
        shape_diff=int(shape),
        motion_both=int(direction),
        motion_cos=cosine,
        motion_v1=speed1,
        motion_v2=speed2,
        motion_error=np.linalg.norm(u - v),
        motion_diff=int(opposite),
        old_weak=a.weak,
        new_weak=b.weak,
        conflict=conflict,
    )


def pairs(k, ends):
    return pd.DataFrame(
        [
            compare(ends[r.seq, r.old, "tail"], ends[r.seq, r.new, "head"])
            for r in k.itertuples()
        ]
    )


def estimate(root, views, cache, *, videos=VIDEOS, target=None):
    with np.load(cache, allow_pickle=False) as data:
        dev = pd.DataFrame({s: data[s] for s in PAIR})
        x, y = data["x"], data["audit"]
    require(
        set(dev.seq).issubset(TRAIN)
        and not set(dev.seq.str[:3]) & {s[:3] for s in videos},
        "Target in training",
    )
    from attributes_vision import SOURCES

    old = {}
    for num in (13, 14, 15):
        old.update(
            endpoints(
                views,
                root / ("node" + str(num)) / "front",
                sorted(set(SOURCES[num]) & set(TRAIN)),
            )
        )
    folder = (target or root / "node16") / "front"
    ends = endpoints(target / "views" if target else views, folder, videos)
    k, q, spans = evidence(folder, videos)
    attr = pairs(k, ends)
    features = pd.concat([pairs(dev, old), attr], ignore_index=True)
    require(np.isfinite(features.to_numpy(float)).all(), "Non-finite descriptors")
    train = np.arange(len(features)) < len(dev)
    known = np.isin(y, ["wrong", "correct"])
    graph = k.copy()
    graphs = {}
    for name, blocks in FITS.items():
        fields = [c for c in features if c.split("_")[0] in blocks]
        m = np.column_stack([np.vstack([x, q]), features[fields].to_numpy(float)])

        def predict(label, subset):
            return probability(
                m,
                np.r_[label, np.zeros(len(k), bool)],
                np.r_[subset, np.zeros(len(k), bool)],
                ~train,
            )

        observable = predict(known, np.ones(len(dev), bool))
        identity = predict(y == "correct", known)
        pred = k.assign(p=observable * identity, bad=observable * (1 - identity))
        g = prepare(pred, spans)
        graphs[name] = g
        graph[name + "_p"] = g.p
        graph[name + "_g"] = g.g
    return pd.concat([graph, attr], axis=1), graphs, spans, ends
