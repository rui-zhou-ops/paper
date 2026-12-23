"""Hold out disjoint new videos, keeping the node 21 full cohort and all controls."""

from pathlib import Path
from argparse import ArgumentParser
from proximal_source import PUBLIC, VIDEOS, Checked
from multiframe_freeze import run, seal, read_locked, queue, require, np, pd
from multiframe_reference import enhance, summaries
from multiframe_eval import layered, original, fusion, assess, write


def frozen(base):
    return read_locked(base / "locked", PUBLIC)


def read_queue(base):
    return read_locked(base / "queue", PUBLIC / "queue")


def evidence(base):
    t = frozen(base)
    ref, _, _, dup, _ = assess(base, t, base, open_checked=Checked)
    return enhance(base, t, ref, dup, open_checked=Checked)


def evaluate(base):
    v = original(base, snapshots=frozen, queues=read_queue, open_checked=Checked)
    v.update(fusion(base, snapshots=frozen, open_checked=Checked))
    a, c = evidence(base)
    v.update(summaries(a, c))
    v.update(layered(frozen(base), read_queue(base), a))
    return v


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--score", type=Path)
    a = p.parse_args()
    if a.score:
        write(evaluate(a.base), a.score)
    else:
        seal(run(a.base, VIDEOS), a.base / "locked")
        t = read_locked(a.base / "locked", a.base / "locked")
        seal(queue(a.base, t), a.base / "queue")
        print("events,candidates", t["roster"].events.sum(), len(t["attributes"]))
