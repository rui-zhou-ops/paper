"""Run the Ultralytics 8.4.2 ByteTrack on the supplied UAVDT detections."""

import argparse
import csv
import hashlib
import importlib.metadata
import json
import os
import re
import time
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

import numpy as np


EXPECTED_VERSION = "8.4.2"
TEST_SEQUENCE = re.compile(r"/test/(M\d+)\s*_attr\.txt$", re.IGNORECASE)


class DetectionBatch:
    """NumPy detection attributes and indexing expected by BYTETracker.update."""

    def __init__(self, rows):
        self.rows = np.asarray(rows, dtype=np.float32).reshape(-1, 5)
        self.xywh = self.rows[:, :4]
        self.conf = self.rows[:, 4]
        self.cls = np.zeros(len(self.rows), dtype=np.float32)

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, indices):
        return DetectionBatch(self.rows[indices])


def test_sequences(attribute_zip):
    with ZipFile(attribute_zip) as archive:
        matches = [TEST_SEQUENCE.search(member) for member in archive.namelist()]
    sequences = sorted({match[1] for match in matches if match})
    if not sequences:
        raise ValueError(f"No UAVDT test sequence names found in {attribute_zip}")
    return sequences


def detections_by_frame(path):
    detections = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as file:
        for index, row in enumerate(csv.reader(file), 1):
            if not row:
                continue
            frame = int(row[0])
            x, y, w, h, score = map(float, row[2:7])
            if frame < 1 or not np.isfinite((x, y, w, h, score)).all() or not 0 <= score <= 1:
                raise ValueError(f"{path}:{index}: invalid frame, box or confidence")
            if w > 0 and h > 0:
                detections[frame].append((x + w / 2, y + h / 2, w, h, score))
    return detections


def last_annotation_frame(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return max(int(row[0]) for row in csv.reader(file) if row)


def run_sequence(sequence, data_path, output_path, tracker, config):
    path = data_path / "RES_DET" / "det_FRCNN" / f"{sequence}.txt"
    detections = detections_by_frame(path)
    frame_count = max(last_annotation_frame(data_path / "GT" / f"{sequence}_gt_whole.txt"), max(detections, default=0))
    scores = [box[4] for boxes in detections.values() for box in boxes]
    output = output_path / f"{sequence}.txt"
    temp_output = output.with_suffix(".tmp")
    emitted = 0
    started = time.perf_counter()
    with temp_output.open("w", encoding="utf-8", newline="\n") as file:
        for frame in range(1, frame_count + 1):
            tracks = tracker.update(DetectionBatch(detections.get(frame, ())))
            for x1, y1, x2, y2, track_id, score, _, _ in tracks:
                file.write(f"{frame},{int(track_id)},{x1:.6f},{y1:.6f},{x2-x1:.6f},{y2-y1:.6f},{score:.6f},-1,-1,-1\n")
                emitted += 1
    temp_output.replace(output)
    return {
        "sequence": sequence,
        "frames": frame_count,
        "frames_without_detections": frame_count - len(detections),
        "det_rows": len(scores),
        "min_score": min(scores, default=None),
        "max_score": max(scores, default=None),
        "high_score_rows": sum(score >= config.track_high_thresh for score in scores),
        "low_score_rows": sum(config.track_low_thresh < score < config.track_high_thresh for score in scores),
        "track_rows": emitted,
        "tracking_seconds": round(time.perf_counter() - started, 3),
    }


def main():
    pilot_dir = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=pilot_dir / "data")
    parser.add_argument("--output", type=Path, default=pilot_dir / "data" / "modern_tracker")
    parser.add_argument("--sequence", nargs="+", help="Optional official test sequence(s) for a smoke test")
    args = parser.parse_args()

    version = importlib.metadata.version("ultralytics")
    if version != EXPECTED_VERSION:
        raise RuntimeError(f"Expected Ultralytics {EXPECTED_VERSION}, got {version}")
    args.output.mkdir(parents=True, exist_ok=True)
    config_parent = args.output.resolve() / "ultralytics_config"
    config_parent.mkdir(exist_ok=True)
    os.environ["YOLO_CONFIG_DIR"] = str(config_parent)
    os.environ["YOLO_AUTOINSTALL"] = "false"
    import torch
    import ultralytics
    import yaml
    from ultralytics.trackers.byte_tracker import BYTETracker

    torch.set_num_threads(1)
    package = Path(ultralytics.__file__).resolve().parent
    config_path = package / "cfg" / "trackers" / "bytetrack.yaml"
    params = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    config = SimpleNamespace(**params)
    official_sequences = test_sequences(args.data / "M_attr.zip")
    sequences = sorted(set(args.sequence)) if args.sequence else official_sequences
    if unknown := set(sequences) - set(official_sequences):
        parser.error(f"Not in UAVDT test split: {', '.join(sorted(unknown))}")

    per_sequence = []
    for sequence in sequences:
        info = run_sequence(sequence, args.data / "official_toolkit", args.output, BYTETracker(config, frame_rate=30), config)
        per_sequence.append(info)
        print(f"{sequence}  {info['frames']} frames  {info['track_rows']} track rows  {info['tracking_seconds']:.2f}s", flush=True)

    manifest = {
        "ultralytics_version": version,
        "byte_tracker_sha256": hashlib.sha256((package / "trackers" / "byte_tracker.py").read_bytes()).hexdigest(),
        "inputs": "UAVDT MOTD det_FRCNN native scores; merged vehicle class; no images",
        "fps": 30,
        "timeline": "frame 1 to max(last detection frame, last whole-GT frame), including empty frames",
        "parameters": params,
        "sequences": per_sequence,
    }
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
