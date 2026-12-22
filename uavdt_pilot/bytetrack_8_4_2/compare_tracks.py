"""Compare the supplied SORT and reproduced ByteTrack results at IoU 0.5."""

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

PILOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PILOT_DIR))
from analyze import load_detections, load_sequence_attributes, load_tracks
from association import match_frame


def count_sequence(ground_truth, detected_ids, tracks):
    counts = Counter(
        gt_boxes=sum(map(len, ground_truth.values())),
        pred_boxes=sum(map(len, tracks.values())),
        tracked_boxes=0,
        detected_but_untracked=0,
        consecutive_matched_obs_pairs=0,
        changed_ids=0,
    )
    # Keep the last matched ID, even if unmatched or absent frames occurred since then.
    previous_id = {}
    for frame, truths in sorted(ground_truth.items()):
        matches = match_frame(truths, tracks.get(frame, {}), iou_threshold=0.5)
        counts["tracked_boxes"] += len(matches)
        counts["detected_but_untracked"] += len(detected_ids[frame].difference(matches))
        for truth_id, track_id in matches.items():
            if truth_id in previous_id:
                counts["consecutive_matched_obs_pairs"] += 1
                counts["changed_ids"] += previous_id[truth_id] != track_id
            previous_id[truth_id] = track_id
    return counts


def main():
    data = PILOT_DIR / "data"
    official = data / "official_toolkit"
    modern = data / "modern_tracker"
    trackers = {"SORT": official / "RES_MOT" / "FRCNN" / "SORT", "ByteTrack": modern}
    weather_by_sequence = load_sequence_attributes(data / "M_attr.zip")
    aggregate = defaultdict(Counter)
    rows = []

    for sequence, weather in sorted(weather_by_sequence.items()):
        ground_truth = load_tracks(official / "GT" / f"{sequence}_gt.txt")
        detections = load_detections(official / "RES_DET" / "det_FRCNN" / f"{sequence}.txt")
        detected_ids = {
            frame: set(match_frame(truths, dict(enumerate(detections.get(frame, ()))), iou_threshold=0.5))
            for frame, truths in ground_truth.items()
        }
        for tracker, result_dir in trackers.items():
            counts = count_sequence(ground_truth, detected_ids, load_tracks(result_dir / f"{sequence}.txt"))
            rows.append({"sequence": sequence, "weather": weather, "tracker": tracker, **counts})
            aggregate[tracker, weather].update(counts)
            aggregate[tracker, "all"].update(counts)

    with (modern / "comparison_050.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for (tracker, weather), counts in sorted(aggregate.items()):
        coverage = counts["tracked_boxes"] / counts["gt_boxes"]
        print(
            f"{tracker:9} {weather:8} {counts['tracked_boxes']:6}/{counts['gt_boxes']:<6} ({coverage:.2%})  "
            f"changed ID={counts['changed_ids']}/{counts['consecutive_matched_obs_pairs']}  "
            f"detection matched but track unmatched={counts['detected_but_untracked']}"
        )


if __name__ == "__main__":
    main()
