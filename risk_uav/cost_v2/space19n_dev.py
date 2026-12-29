"""Development only. Do not import past window labels for generation."""

from space19l_dev import (
    feed,
    check,
    audit,
    threadpool_limits,
    Path,
    now,
    sha256,
    json,
    sys,
)
from space19m_search import make_data
from space19n_search import METHODS, evaluate as run
from space19e_eval import sub
from space18_refine import solve


def main(root, dest, methods=METHODS, evaluate=run):
    assert dest.resolve().is_relative_to((root / "space19n" / "private").resolve())
    dest.mkdir(parents=True, exist_ok=False)
    start = now()
    raw = list(feed(root))
    times = {"load": now() - start}
    assert len(raw) == 1141 and sum(len(y) for _, _, y, _, _ in raw) == 58946
    for test in (check, audit):
        start = now()
        for _, _, y, h, c in raw:
            if c["S"] or test == audit:
                assert test(y, h, c) == len(c["S"])
        times[test.__name__] = now() - start
    start = now()
    cases = [make_data(y, h, c) for _, _, y, h, c in raw]
    times["prepare"] = now() - start
    out = [
        dict(
            path=p,
            site=site,
            n=len(y),
            k0=len(c["S"]),
            w=c["S"][-1] + 1 - c["S"][0] if c["S"] else 0,
            left=c["S"][0] if c["S"] else 0,
            times={m: [] for m in methods},
        )
        for p, site, y, h, c in raw
    ]
    print("read and audited", times, flush=True)
    for trial in range(3):
        for idx, (rec, case) in enumerate(zip(out, cases, strict=True)):
            k = (trial + idx) % len(methods)
            for m in methods[k:] + methods[:k]:
                start = now()
                res = evaluate(m, case)
                rec["times"][m].append(now() - start)
                if trial:
                    assert res == rec[m]
                else:
                    rec[m] = res
        print("completed pass", trial + 1, flush=True)
    b = json.dumps(out, separators=(",", ":")).encode()
    (dest / "private.json").write_bytes(b)
    (dest / "lock.json").write_text(
        json.dumps(dict(sha256=sha256(b).hexdigest(), ns=times), indent=2)
    )
    print("sealed", sha256(b).hexdigest())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    with threadpool_limits(limits=1):
        main(*map(Path, sys.argv[1:]))
