"""Fit the identity model on the already audited node 13/14 front ends only."""

from pathlib import Path
import argparse

from separation import (
    RES,
    FOLD,
    PAIR,
    VIDEOS as OLD13,
    np,
    pd,
    probability,
    require,
    unlabeled,
    paired,
)
from separation_eval import held_reference
from strata_front import VIDEOS as OLD14
from context import load, signals, frames, describe
from paths_front import VIDEOS


def evidence(folder, videos):
    widths = {
        s: (
            int((folder / s / "width.txt").read_text())
            if s not in OLD13
            else (960 if s == "M0901" else 1024)
        )
        for s in videos
    }
    raw, _, features = unlabeled(folder, videos, widths)
    keys, x = paired(raw, features)
    tracks = []
    for s in videos:
        data = signals(
            *[
                frames(load(folder / s / (f + ".txt")))
                for f in ("sort", "byte", "detections")
            ]
        )
        for k, a in data.items():
            row = dict(
                seq=s, track=k, first=int(a[0, 0]), last=int(a[-1, 0]), length=len(a)
            )
            for side, b in (("head", a[:5]), ("tail", a[-5:])):
                dom, fields = describe(b)
                row[side + "_dom"] = dom
                row.update({side + "_" + c: val for c, val in fields.items()})
            tracks.append(row)
    spans = pd.DataFrame(tracks)

    def at(side, col):
        fields = ["length"] + [c for c in spans if c.startswith(side + "_")]
        return keys.merge(
            spans.rename(columns={"track": col}),
            on=["seq", col],
            how="left",
            validate="many_to_one",
        )[fields]

    a, b = at("tail", "old"), at("head", "new")
    i, j = a.pop("tail_dom"), b.pop("head_dom")
    joint = np.where((i < 0) | (j < 0), 0, np.where(i == j, 1, -1))
    x = np.column_stack([x, a, b, joint])
    require(np.isfinite(x).all(), "Bad offline features")
    return keys, x, spans[["seq", "track", "first", "last", "length"]]


def development(folder13, folder14, archive, out):
    # Enumerate only the old archive members, never the target sequences.
    keys, arrays, truth = [], [], []
    for folder, roster, videos in [
        (folder13, RES / "separation/held_roster.csv", OLD13),
        (folder14, RES / "strata/roster.csv", OLD14),
    ]:
        require(not set(videos) & set(VIDEOS), "Target in development")
        labels = held_reference(pd.read_csv(roster), folder, archive, videos)
        k, x, _ = evidence(folder, videos)
        y = k.merge(labels, on=PAIR, how="left", validate="one_to_one")
        require(len(k) == len(labels) and y.audit.notna().all(), "Bad fit keys")
        keys.extend(k.seq)
        arrays.append(x)
        truth.extend(y.audit)
        print(len(videos), x.shape, flush=True)
    with out.open("xb") as f:
        np.savez_compressed(
            f, seq=np.array(keys), x=np.vstack(arrays), y=np.array(truth)
        )


def estimate(cache, folder, videos=VIDEOS):
    with np.load(cache, allow_pickle=False) as d:
        seq = pd.Series(d["seq"])
        require(set(seq) == set(OLD13) | set(OLD14), "Not old development data")
        x, y = d["x"], d["y"]
    k, q, spans = evidence(folder, videos)
    fused = np.vstack([x, q])
    known = np.isin(y, ["correct", "wrong"])
    targets = k.seq.str[:3].map(FOLD)
    folds = seq.str[:3].map(FOLD).fillna(-1)
    prob = np.full((len(k), 2), np.nan)
    for fold in sorted(set(targets)):
        fit = (folds != fold).to_numpy()
        dst = (targets == fold).to_numpy()
        require(
            not set(k.seq[dst].str[:3]) & set(seq[fit].str[:3]),
            "Target prefix in training",
        )
        for col, (labels, ok) in enumerate(
            ((known, fit), (y == "correct", fit & known))
        ):
            prob[dst, col] = probability(
                fused,
                np.r_[labels, np.zeros(len(k), bool)],
                np.r_[ok, np.zeros(len(k), bool)],
                np.r_[np.zeros(len(x), bool), dst],
            )
    require(np.isfinite(prob).all(), "Missing predictions")
    k["known_p"], k["same_cond"] = prob.T
    k["p"] = prob.prod(axis=1)
    k["bad"] = k.known_p - k.p
    return k, spans


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("front13", "front14", "toolkit-zip", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    a = parser.parse_args()
    development(a.front13, a.front14, a.toolkit_zip, a.out)
