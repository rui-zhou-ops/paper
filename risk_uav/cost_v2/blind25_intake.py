"""Node 25B technical intake. No comparison, adjudication or public answer files."""

from argparse import ArgumentParser
from pathlib import Path
import json
from blind25 import PRIVATE, PUBLIC, check, sha
from blind25_check import sealed, unique, validate


def intake(pack):
    pack = pack.resolve()
    check(pack.is_relative_to(PRIVATE.resolve()), "Expected a private pack")
    folder = pack / "answers/intake-01"
    check(folder.resolve() == folder, "Unexpected folder link")
    path = folder / "receipt.json"
    check(path.resolve() == path, "Unexpected receipt link")
    manifest = json.loads(path.read_bytes(), object_pairs_hook=unique)
    items = manifest["records"]
    check(
        [r["id"] for r in items] == ["R1", "R2", "R3"],
        "Expected all three files in attachment order",
    )
    check(
        {p.name for p in folder.iterdir()}
        == {"receipt.json", "R1.json", "R2.json", "R3.json"},
        "Unexpected file list",
    )
    packet, keys = sealed(pack)
    lock = json.loads((PUBLIC / "lock.json").read_bytes())
    exports = {}
    digests = set()
    for record in items:
        tag = record["id"]
        src = folder / (tag + ".json")
        check(src.name == record["file"] and src.resolve() == src, "Unexpected file")
        raw = src.read_bytes()
        digest = sha(raw)
        check(
            len(raw) == record["size"] and digest == record["sha256"],
            "Intake copy changed",
        )
        check(digest not in digests, "Duplicate bytes, verify provenance")
        digests.add(digest)
        rows = validate(packet, raw)
        check(
            len(rows) == lock["items"]
            and sum(len(r["seen"]) for r in rows) == lock["options"]
            and sum(len(v) for r in rows for v in r["seen"])
            == lock["candidate_frame_positions"],
            "Coverage mismatch",
        )
        exports[tag] = rows
    return packet["items"], keys, exports


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--pack", type=Path, required=True)
    args = parser.parse_args()
    intake(args.pack)
    print("Three distinct complete files verified. No reviewer independence inferred.")
