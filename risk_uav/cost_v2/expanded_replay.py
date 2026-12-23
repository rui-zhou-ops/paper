"""Recompute decisions, verify randomization and rebuild offline pages before release."""

from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory

from expanded_eval import inputs, trial, require, pd
from expanded_trial import CELLS
from expanded_freeze import seal, read_locked, locked
from expanded_source import PUBLIC, TRAIN, digest
from expanded_review import build
from holdout_model import predict, load_fitted


def check(base, pages, fit):
    t, pred = inputs(base)
    locked(base, "queue")
    with TemporaryDirectory() as folder:
        temp = Path(folder)
        seal(predict(t, load_fitted(fit)), temp / "pred")
        read_locked(temp / "pred", PUBLIC / "pred")
        v = trial(base)
        g = v.drop_duplicates(["session", "group"])
        ids = list(zip(g.seq, g.target)) + list(zip(v.seq, v.other))
        require(len(ids) == len(set(ids)), "Repeated endpoint")
        auto = pred["choices"].query("method=='net'")
        require(
            set(zip(g.seq, g.target)).isdisjoint(zip(auto.seq, auto.new)),
            "Automatic task",
        )
        rows = []
        for s, d in v.groupby("session"):
            n = int(s)
            f = f"node25-review-{n}.html"
            build(base, temp / f, n)
            require(digest(temp / f) == digest(pages / f), "Changed distribution page")
            events = d.drop_duplicates("group")
            require(
                sorted(events.qa)
                == sorted(events.group)
                == list(range(1, len(events) + 1)),
                "Missing tasks",
            )
            for _, u in d.groupby("block"):
                cells = {(*r.arm.split("_"), r.check) for r in u.itertuples()}
                require(
                    cells == set(CELLS)
                    and u.group.nunique() == 8
                    and u.groupby("group").size().nunique() == 1
                    and u.potential.nunique() == 1,
                    "Unbalanced block",
                )
            rows.append(
                dict(
                    session=n,
                    blocks=d.block.nunique(),
                    videos=d.seq.nunique(),
                    events=len(events),
                    edges=len(d),
                    changed=events.changed.sum(),
                    enriched=events.potential.sum(),
                    page_bytes=(pages / f).stat().st_size,
                    page_sha256=digest(pages / f),
                )
            )
    return pd.DataFrame(rows)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for key in ("base", "pages", "fit", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--before-labels", action="store_true")
    a = parser.parse_args()
    if a.before_labels:
        require(
            not (a.base / "archive" / TRAIN / "annotations").exists(), "Already scored"
        )
    result = check(a.base, a.pages, a.fit)
    print(result.drop(columns="page_sha256").to_string(index=False))
    result.to_csv(a.out, index=False, mode="x", lineterminator="\n")
