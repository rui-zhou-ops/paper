"""Select old development sequences and cache their original node 15 features."""

import argparse
from pathlib import Path

from paths_model import evidence, RES, FOLD, PAIR, require, pd, np
from separation_eval import held_reference
from attributes_vision import VIDEOS, TRAIN, SOURCES


def cache(root, archive, out):
    files = {
        13: "separation/held_roster.csv",
        14: "strata/roster.csv",
        15: "paths/roster.csv",
    }
    tables, features = [], []
    for num, src in files.items():
        folder = root / ("node" + str(num)) / "front"
        videos = {s: n for s, n in SOURCES[num].items() if s in TRAIN}
        roster = pd.read_csv(RES / src)
        require(
            not set(VIDEOS) & set(videos)
            and not {FOLD.get(s[:3]) for s in videos} & {FOLD[s[:3]] for s in VIDEOS},
            "Invalid training source",
        )
        ref = held_reference(roster[roster.seq.isin(videos)], folder, archive, videos)
        k, x, _ = evidence(folder, videos)
        y = k.merge(ref, on=PAIR, how="left", validate="one_to_one")
        require(
            y.audit.notna().all() and len(y) == len(ref), "Missing development rows"
        )
        tables.append(y)
        features.append(x)
        print(num, len(videos), x.shape, flush=True)
    df = pd.concat(tables, ignore_index=True)
    with out.open("xb") as f:
        np.savez_compressed(
            f,
            x=np.vstack(features),
            seq=df.seq.to_numpy(str),
            audit=df.audit.to_numpy(str),
            **{s: df[s].to_numpy(int) for s in PAIR[1:]}
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "toolkit-zip", "out"):
        p.add_argument("--" + key, required=True, type=Path)
    a = p.parse_args()
    cache(a.root, a.toolkit_zip, a.out)
