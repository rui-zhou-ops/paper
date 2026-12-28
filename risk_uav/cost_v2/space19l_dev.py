"""Development-only. Seal predictions before reading any target window sizes."""

from space16_data import paths, Path, sys
from space19i_verify import check
from space19i_cross import audit
from space19l_core import METHODS, prepare, run, F, clip, score_data, ETA, sine2
from time import perf_counter_ns as now
from hashlib import sha256
from threadpoolctl import threadpool_limits
import json

EXACT = "a72aeadaeb0f4da6f0fef2d87a1b6d252e0182a91496b7cf1eb39ae8ad816d92"


def feed(root):
    folder = root / "space19i" / "exact"
    data = (folder / "private_exact.jsonl").read_bytes()
    assert sha256(data).hexdigest() == EXACT == (folder / "exact.lock").read_text()
    for (p, site, _, y, h), z in zip(
        paths(root), map(json.loads, data.splitlines()), strict=True
    ):
        assert z["path"] == p and str(site).zfill(2) in ("08", "09", "10", "13")
        yield p, str(site).zfill(2), y, h, z["cert"]


def main(root, dest):
    assert dest.resolve().is_relative_to((root / "space19l" / "private").resolve())
    dest.mkdir(parents=True, exist_ok=False)
    timer = now()
    raw = list(feed(root))
    times = dict(load=now() - timer)
    assert len(raw) == 1141 and sum(len(y) for _, _, y, _, _ in raw) == 58946
    for name in ("check", "audit"):
        start = now()
        for p, site, y, h, c in raw:
            if name == "check" and not c["S"]:
                continue
            f = check if name == "check" else audit
            assert f(y, h, c) == len(c["S"])
        times[name] = now() - start
    start = now()
    cases = [prepare(y, h, c) if c["S"] else None for _, _, y, h, c in raw]
    times["prepare"] = now() - start
    start = now()
    for case in cases:
        if case:
            for r in range(3, len(case[1])):
                for j in range(1, r - 1):
                    sine2(j, r - 1)
    times["table"] = now() - start
    out = []
    for i, ((p, site, y, h, c), case) in enumerate(zip(raw, cases, strict=True)):
        w = len(case[1]) if case else 0
        out.append(
            dict(
                path=p,
                site=site,
                k0=len(c["S"]),
                w=w,
                n=len(y),
                finite=bool(case and all(a or not m for a, m in zip(case[2], case[3]))),
                small=bool(case and case[0] < ETA),
                times={m: [] for m in METHODS},
            )
        )
    for trial in range(3):
        for i, (rec, case) in enumerate(zip(out, cases, strict=True)):
            j = (i + trial) % len(METHODS)
            for m in METHODS[j:] + METHODS[:j]:
                start = now()
                w, b = run(m, case) if case else (0, None)
                rec["times"][m].append(now() - start)
                row = [w, None if b is None else str(b / ETA)]
                if trial:
                    assert rec[m] == row
                else:
                    rec[m] = row
        print("finished round", trial + 1, flush=True)
    payload = json.dumps(out, separators=(",", ":")).encode()
    (dest / "private.json").write_bytes(payload)
    (dest / "lock.json").write_text(
        json.dumps(dict(sha256=sha256(payload).hexdigest(), ns=times), indent=2)
    )
    print(times, sha256(payload).hexdigest(), flush=True)
    start = now()
    for case in cases:
        if case and case[0] >= ETA:
            E, Y, _, _, rows = case
            clip(len(Y), score_data(Y, rows, E - ETA), True)
    print("exhaustive interval audit ns", now() - start)


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Assertions required")
    with threadpool_limits(limits=1):
        main(*map(Path, sys.argv[1:]))
