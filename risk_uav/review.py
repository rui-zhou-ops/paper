"""Create a masked, local UAVDT verification set. Never upload reviewer decisions."""

import argparse
import base64
import json
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parent
HOST = "https://huggingface.co/datasets/mythrise66/UAV_6G/resolve/main/uavdt_yolo/images/test/"


def cases_for(toolkit, runs):
    df = pd.read_csv(runs / "SORT30_decisions.csv.gz")
    df = df[(df.method == "adaptive") & (df.decision == "accept")]
    difficult = df[df.candidate_audit != "correct"]
    controls = df[df.candidate_audit == "correct"].sample(
        n=min(15, (df.candidate_audit == "correct").sum()), random_state=6030
    )
    subset = pd.concat([difficult, controls]).sample(frac=1, random_state=6029)
    tracks, cases, key = {}, [], []
    for i, r in enumerate(subset.itertuples()):
        if r.seq not in tracks:
            path = toolkit / "RES_MOT/FRCNN/SORT" / f"{r.seq}.txt"
            tracks[r.seq] = pd.read_csv(path, header=None).sort_values(0)
        boxes = tracks[r.seq]
        old = boxes[(boxes[1] == r.old) & (boxes[0] < r.start)]
        new = boxes[(boxes[1] == r.new) & (boxes[0] >= r.start)]

        def observation(row, seq=r.seq):
            return {
                "frame": int(row[0]),
                "path": f"{seq}/img{int(row[0]):06d}.jpg",
                "box": [round(float(v), 1) for v in row.iloc[2:6]],
            }

        before = [observation(old.iloc[-3]), observation(old.iloc[-1])]
        after = [observation(new.iloc[j]) for j in sorted({0, min(2, len(new) - 1)})]
        case_id = f"R{i + 1:03d}"
        cases.append(
            {
                "id": case_id,
                "seq": r.seq,
                "old": r.old,
                "new": r.new,
                "start": r.start,
                "before": before,
                "after": after,
            }
        )
        key.append(
            {
                "id": case_id,
                "seq": r.seq,
                "old": r.old,
                "new": r.new,
                "start": r.start,
                "audit": r.candidate_audit,
            }
        )
    pd.DataFrame(key).to_csv(runs / "review_key.csv", index=False)
    return cases


def obtain(cache, path):
    target = cache / path
    target.parent.mkdir(parents=True, exist_ok=True)
    for suffix in ("", "?download=true", ""):
        if not target.exists():
            subprocess.run(
                [
                    "curl",
                    "-fLs",
                    "--max-time",
                    "35",
                    HOST + path + suffix,
                    "-o",
                    str(target),
                ],
                check=False,
            )
        try:
            with Image.open(target) as im:
                if im.size != (1024, 540):
                    raise ValueError(f"Wrong image size for {path}")
                im.verify()
            return path
        except OSError:
            target.unlink(missing_ok=True)
            time.sleep(1)
    raise RuntimeError(f"Cannot retrieve {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--toolkit", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--runs", type=Path, default=ROOT / "results")
    parser.add_argument(
        "--output", type=Path, default=ROOT.parent / "UAVDT_review.html"
    )
    parser.add_argument("--fetch-only", action="store_true")
    parser.add_argument(
        "--stream",
        action="store_true",
        help="Load public frames on demand, no embedded images",
    )
    args = parser.parse_args()
    cases = cases_for(args.toolkit, args.runs)
    paths = sorted(
        {obs["path"] for case in cases for obs in case["before"] + case["after"]}
    )
    print("Cases, distinct frames:", len(cases), len(paths), flush=True)
    if args.stream:
        html = (ROOT / "review.html").read_text(encoding="utf8")
        html = html.replace("__CASES__", json.dumps(cases)).replace("__IMAGES__", "{}")
        html = html.replace(
            "'data:image/jpeg;base64,'+images[o.path]", json.dumps(HOST) + "+o.path"
        )
        html = html.replace(
            "本页用于", "本页从 Hugging Face 公开镜像按需获取图像，用于"
        )
        args.output.write_text(html, encoding="utf8")
        return
    with ThreadPoolExecutor(5) as pool:
        for i, _ in enumerate(pool.map(lambda p: obtain(args.cache, p), paths)):
            if i % 40 == 0:
                print("Verified", i + 1, flush=True)
    if args.fetch_only:
        return
    images = {
        p: base64.b64encode((args.cache / p).read_bytes()).decode() for p in paths
    }
    html = (ROOT / "review.html").read_text(encoding="utf8")
    args.output.write_text(
        html.replace("__CASES__", json.dumps(cases)).replace(
            "__IMAGES__", json.dumps(images)
        ),
        encoding="utf8",
    )
    print(args.output)


if __name__ == "__main__":
    main()
