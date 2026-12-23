"""Generate all test decisions and the factorial allocation without test labels."""

from argparse import ArgumentParser
from pathlib import Path
from proximal_freeze import run, queue, read_locked, seal, require
from proximal_evidence import compute
from expanded_source import PUBLIC, videos, TRAIN
from holdout_model import predict, load_fitted
from expanded_trial import select


def locked(base, name):
    return read_locked(base / name, PUBLIC / name)


def prelabel(base):
    require(
        not (base / "archive" / TRAIN / "annotations").exists(),
        "References already extracted",
    )
    model = load_fitted(base.parent / "node24" / "fit")
    seal(run(base, videos()), base / "locked")
    t = read_locked(base / "locked", base / "locked")
    seal(queue(base, t), base / "queue")
    seal(compute(base, t), base / "evidence")
    t.update(read_locked(base / "evidence", base / "evidence"))
    seal(predict(t, model), base / "pred")
    pred = read_locked(base / "pred", base / "pred")
    trial, pool = select(t, pred)
    seal(dict(trial=trial), base / "trial")
    print(t["roster"][["seq", "frames", "events"]].to_string(index=False))
    print("edges", len(t["attributes"]), "eligible", len(pred["calibrated"]))
    print(
        "manual pool",
        pool,
        "blocks",
        trial.block.nunique(),
        "trial videos",
        trial.seq.nunique(),
    )
    print("tasks per arm", trial.groupby(["arm", "check"]).size().to_dict())
    print("automatic", pred["choices"].groupby("method").size().to_dict())


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--base", required=True, type=Path)
    prelabel(p.parse_args().base)
