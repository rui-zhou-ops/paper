"""Build or verify the LOCAL node 25B pack. No network, new footage or assignment changes."""

import csv
import hashlib
import json
import random
import secrets
from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace

from capacity import check, read
from capacity_build import locked, endpoint_labels

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE / "results/expanded"
PUBLIC = HERE / "results/blind25"
PRIVATE = HERE.parents[1] / "private_review"
TEMPLATE = HERE / "blind25.html"
INDEX_HASH = "ffd96fc777468e92ae026e7e1caafc793f4c43c398db8d6943de789147922307"
SCHEMA = "review-25b-v1"
FLAGS = ("open", "skip", "missed", "conflict")
LETTERS = "ABCD"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return json.dumps(
        obj, separators=(",", ":"), sort_keys=True, allow_nan=False
    ).encode()


def local_file(path, data, verify):
    if verify:
        check(path.read_bytes() == data, "Package mismatch: " + path.name)
    else:
        with path.open("xb") as f:
            f.write(data)


def sample(base):
    index = base / "followup-private.csv"
    check(sha(index.read_bytes()) == INDEX_HASH, "Changed private follow-up list")
    by_event = defaultdict(list)
    for r in locked(base, ORIGINAL, "trial", "trial"):
        by_event[r["seq"], int(r["target"])].append(r)
    check(len(by_event) == 96 and sum(map(len, by_event.values())) == 248, "Trial size")
    chosen = {}
    for r in read(index):
        event = r["sequence"], int(r["target"])
        group = by_event[event]
        check(event not in chosen and 2 <= len(group) <= 4, "Repeated or absent event")
        check(
            all(
                t["session"] == r["session"] and t["group"] == r["initial_order"]
                for t in group
            ),
            "Session/order mismatch",
        )
        flags = [f for f in FLAGS if r[f] == "True"]
        check(
            len(flags) <= 1 and r["priority"] == ("check" if flags else "coverage"),
            "Unexpected overlapping or missing flag",
        )
        chosen[event] = (r, group, flags[0] if flags else "coverage")
    check(
        Counter(x[2] for x in chosen.values())
        == dict(open=6, skip=3, missed=2, conflict=2, coverage=23),
        "Subset counts",
    )
    check(
        Counter(len(x[1]) for x in chosen.values()) == {2: 21, 3: 10, 4: 5},
        "Card counts",
    )
    return chosen


def prior_decisions(base):
    """Read original final judgments for the restricted comparison key only."""
    result = {}
    for session in range(1, 4):
        raw = json.loads(
            (base / "answers" / f"node25-review-{session}.json").read_text("utf-8-sig")
        )
        tag = "node25-v1-%d-" % session + sha(
            (ORIGINAL / "trial/lock.json").read_bytes()
        )
        check(raw["tag"] == tag, "Historical answer tag")
        for i, r in enumerate(raw["rows"]):
            check(r["done"] is True and r["j"] == i, "Historical row")
            key = session, r["k"] + 1
            if key not in result or result[key]["stage"] < r["stage"]:
                result[key] = {k: r[k] for k in ("stage", "target", "labels")}
    check(
        len(result) == 96 and min(r["stage"] for r in result.values()) >= 1,
        "Missing original",
    )
    return result


def original_choice(group, final):
    # Same final, non-early decision as holdout_trial.decision. No timing variables.
    check(len(final["labels"]) == len(group), "Historical labels")
    endings = {k: int(r["last"]) for k, r in enumerate(group)}
    same = [k for k, x in enumerate(final["labels"]) if x in ("same", "same_shift")]
    last = max((endings[k] for k in same), default=-1)
    best = [k for k in same if endings[k] == last]
    blocked = any(
        v == "uncertain" and endings[k] >= last for k, v in enumerate(final["labels"])
    )
    if len(best) != 1 or blocked:
        return None
    return int(group[best[0]]["other"])


def load_sources(base, chosen):
    from PIL import Image
    from reliability_source import Checked

    roster = {
        r["seq"]: SimpleNamespace(
            **{
                k: int(v) if k in ("width", "frames", "raw_width", "raw_height") else v
                for k, v in r.items()
            }
        )
        for r in locked(base, ORIGINAL, "locked", "roster")
    }
    videos = {s: r.frames for s, r in roster.items()}
    wanted = {s for s, _ in chosen}
    check(len(wanted) == 5 and wanted <= set(videos), "Video set")
    tracks, refs = {}, {}
    with Checked(base, manifest_path=ORIGINAL / "members.csv", videos=videos) as reader:
        for s in sorted(wanted):
            meta = roster[s]
            folder = base / "frames" / s
            h = hashlib.sha256()
            for f in range(1, meta.frames + 1):
                h.update((folder / f"img{f:06d}.jpg").read_bytes())
            check(h.hexdigest() == meta.frames_sha256, "Frame checksum")
            with Image.open(folder / "img000001.jpg") as image:
                check(image.size == (meta.width, 540), "Frame dimensions")
            raw = base / "front" / s / "sort.txt"
            check(sha(raw.read_bytes()) == meta.sort_sha256, "Tracker checksum")
            by = defaultdict(dict)
            with raw.open(encoding="ascii") as f:
                for t, k, x, y, w, h, *_ in csv.reader(f):
                    if float(w) > 0 and float(h) > 0:
                        by[int(k)][int(t)] = [round(float(v), 4) for v in (x, y, w, h)]
            tracks[s] = dict(by)
            edges = [
                (int(r["other"]), t)
                for (seq, t), (_, group, _) in chosen.items()
                if s == seq
                for r in group
            ]
            # Both ends of a strict intermediate must match the outer identity.
            # Cross-check on all temporal options, never use this to filter the display.
            checks = set(edges)
            for i, j in edges:
                a, b = max(by[i]), min(by[j])
                for k, v in by.items():
                    if a < min(v) <= max(v) < b:
                        checks.update(((i, k), (k, j)))
            refs[s] = endpoint_labels(base, meta, reader, sorted(checks))
    return tracks, refs


def middle_names(task, j):
    a = task["options"][j][-1][0]
    b = task["zero"]
    tracks = {LETTERS[n]: v for n, v in enumerate(task["inside"]) if v}
    tracks.update({f"M{n+1}": v for n, v in enumerate(task["middle"])})
    return [name for name, v in tracks.items() if a < v[0][0] and v[-1][0] < b]


def items(base, seed):
    """Separate whitelisted observer fields from private crosswalk and historical judgments."""
    chosen = sample(base)
    prior = prior_decisions(base)
    tracks, refs = load_sources(base, chosen)
    rng = random.Random(seed)
    order = sorted(chosen)
    rng.shuffle(order)
    tasks, keys, media = [], [], {}
    for s, target in order:
        row, group, reason = chosen[s, target]
        ordered = sorted(group, key=lambda x: int(x["position"]))
        check(
            [int(x["position"]) for x in ordered] == list(range(1, len(group) + 1)),
            "Position",
        )
        final = prior[int(row["session"]), int(row["initial_order"])]
        old = original_choice(ordered, final)
        by = tracks[s]
        ids = [int(r["other"]) for r in ordered]
        check(
            len(set(ids)) == len(ids)
            and all(
                max(by[i]) == int(r["last"]) for i, r in zip(ids, ordered, strict=True)
            ),
            "Candidate ends",
        )
        labels = dict(zip(ids, final["labels"], strict=True))
        rng.shuffle(ids)
        mid = min(by[target])
        start = min(sorted(by[k])[-5] for k in ids)
        end = sorted(by[target])[:5][-1]
        check(all(0 <= mid - max(by[k]) - 1 <= 30 for k in ids), "Out of window")
        # All SORT tracks wholly inside the widest gap, without using reference labels.
        earliest = min(max(by[k]) for k in ids)
        extra = sorted(
            k
            for k, t in by.items()
            if k not in ids and earliest < min(t) <= max(t) < mid
        )
        rng.shuffle(extra)

        def strip(k, frames):
            return [[f - start, *by[k][f]] for f in frames]

        images = []
        for f in range(start, end + 1):
            path = base / "frames" / s / f"img{f:06d}.jpg"
            if path not in media:
                media[path] = "%024x" % rng.getrandbits(96)
            images.append(media[path])
        task = dict(
            code="%024x" % rng.getrandbits(96),
            frames=images,
            zero=mid - start,
            focus=strip(target, sorted(by[target])[:5]),
            options=[strip(k, sorted(by[k])[-5:]) for k in ids],
            inside=[
                strip(k, sorted(by[k])) if min(by[k]) > earliest else [] for k in ids
            ],
            middle=[strip(k, sorted(by[k])) for k in extra],
        )
        tasks.append(task)
        good, direct = refs[s]
        pick = LETTERS[ids.index(old)] if old is not None else None
        direct_set = [LETTERS[j] for j, k in enumerate(ids) if direct[k, target]]
        aliases = {LETTERS[j]: k for j, k in enumerate(ids)}
        aliases.update({f"M{j+1}": k for j, k in enumerate(extra)})
        witnesses = []
        if pick and good[old, target]:
            witnesses = [
                name
                for name in middle_names(task, ids.index(old))
                if good[old, aliases[name]] and good[aliases[name], target]
            ]
        check(
            bool(witnesses) == (reason == "skip"),
            "Strict intermediary absent from display",
        )
        unknown = row["chosen_unknown"] == "True"
        check(
            (pick is not None and not good[old, target]) == unknown,
            "Historical support",
        )
        check(
            (bool(direct_set) and pick not in direct_set) == (reason == "missed"),
            "Missed",
        )
        check(
            (old is not None and good[old, target] and not direct[old, target])
            == (reason == "skip"),
            "Skipped",
        )
        keys.append(
            dict(
                code=task["code"],
                seq=s,
                target=target,
                ids=ids,
                extra=extra,
                reason=reason,
                chosen=pick,
                unknown=unknown,
                direct=direct_set,
                witnesses=witnesses,
                original_target=final["target"],
                labels=[labels[k] for k in ids],
            )
        )
    check(
        len(set(media.values())) == len(media)
        and len({t["code"] for t in tasks}) == 36,
        "Token collision",
    )
    check(
        sum(x["chosen"] is not None for x in keys) == 35
        and sum(x["unknown"] for x in keys) == 31,
        "Review populations",
    )
    return tasks, keys, media


def render(tasks, token):
    template = TEMPLATE.read_bytes().replace(b"\r\n", b"\n")
    marker = b"/*BLIND_DATA*/null"
    check(template.count(marker) == 1, "Template insertion point")
    payload = encode(dict(schema=SCHEMA, token=token, items=tasks))
    check(b"<" not in payload and b"uav0" not in payload, "Unexpected fields")
    return template.replace(marker, payload)


def bundle(base, out, verify=False):
    """Only review/ goes to the supervised local review station. Keep admin/ separate."""
    from PIL import Image

    check(
        out.resolve().is_relative_to(PRIVATE.resolve())
        and not out.resolve().is_relative_to(base.resolve()),
        "Use a separate private_review path",
    )
    check(not out.exists() or verify, "Output exists")
    folder = out / "review"
    admin = out / "admin"
    if verify:
        seed = (admin / "seed.txt").read_text("ascii")
    else:
        seed = secrets.token_hex(32)
    tasks, keys, media = items(base, seed)
    token = sha(encode([SCHEMA, seed, tasks]))[:32]
    page = render(tasks, token)
    mapping = encode(dict(token=token, items=keys))
    if not verify:
        (folder / "media").mkdir(parents=True, exist_ok=False)
        admin.mkdir()
        (out / "answers").mkdir()
    local_file(admin / "seed.txt", seed.encode(), verify)
    local_file(admin / "crosswalk.json", mapping, verify)
    local_file(folder / "index.html", page, verify)
    hashes = {}
    for path, name in media.items():
        data = path.read_bytes()
        with Image.open(path) as im:
            check(
                im.format == "JPEG"
                and not im.getexif()
                and "comment" not in im.info
                and im.size == (960, 540),
                "Unexpected image",
            )
            im.verify()
        local_file(folder / "media" / (name + ".jpg"), data, verify)
        hashes[name] = sha(data)
    check(
        {f.name for f in folder.iterdir()} == {"media", "index.html"}
        and {f.name for f in (folder / "media").iterdir()}
        == {i + ".jpg" for i in hashes},
        "Unexpected reviewer file",
    )
    receipt = dict(
        schema=SCHEMA,
        items=len(tasks),
        options=sum(len(t["options"]) for t in tasks),
        videos=len({k["seq"] for k in keys}),
        files=len(hashes),
        priority=sum(k["reason"] != "coverage" for k in keys),
        coverage=sum(k["reason"] == "coverage" for k in keys),
        original_picks=sum(k["chosen"] is not None for k in keys),
        unresolved_picks=sum(k["unknown"] for k in keys),
        groups_with_strict_intermediary_on_pick=sum(bool(k["witnesses"]) for k in keys),
        targets_by_observations=dict(
            sorted(Counter(str(len(t["focus"])) for t in tasks).items())
        ),
        frame_positions=sum(len(t["frames"]) for t in tasks),
        candidate_frame_positions=sum(
            len(t["frames"]) - o[0][0] for t in tasks for o in t["options"]
        ),
        schema_template_sha256=sha(TEMPLATE.read_bytes().replace(b"\r\n", b"\n")),
        page_sha256=sha(page),
        media_sha256=sha(encode(hashes)),
        crosswalk_sha256=sha(mapping),
    )
    local_file(admin / "receipt.json", encode(receipt) + b"\n", verify)
    return receipt


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument(
        "--publish-lock", type=Path, help="New directory for the receipt only"
    )
    args = parser.parse_args()
    lock = bundle(args.base, args.out, args.verify)
    if args.publish_lock:
        check(args.verify, "Verify the package before locking")
        args.publish_lock.mkdir(parents=True, exist_ok=False)
        local_file(args.publish_lock / "lock.json", encode(lock) + b"\n", False)
    elif args.verify and (PUBLIC / "lock.json").exists():
        check(
            json.loads((PUBLIC / "lock.json").read_text("ascii")) == lock,
            "Not the sealed pack",
        )
    print({k: v for k, v in lock.items() if not k.endswith("sha256")})
