import argparse
import csv
import re
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

from association import classify_reappearance, match_boxes, match_frame, stable_anchors


OCCLUSION_OUTCOMES = ("preserved", "restart", "wrong_target", "mutual_swap", "unresolved")
FRAME_OUTCOMES = (
    "gt_boxes",
    "det_missing",
    "track_missing",
    "both_missing",
    "det_present_track_missing",
    "det_missing_track_present",
)


def load_sequence_attributes(path):
    attributes = {}
    with ZipFile(path) as archive:
        for name in archive.namelist():
            match = re.search(r"/test/(M\d+)\s*_attr\.txt$", name, re.IGNORECASE)
            if match:
                daylight, night, fog = map(int, archive.read(name).decode().strip().split(",")[:3])
                group = [label for label, value in zip(("daylight", "night", "fog"), (daylight, night, fog)) if value]
                if len(group) != 1:
                    raise ValueError(f"{name}: expected one weather attribute, found {group}")
                attributes[match[1]] = group[0]
    if not attributes:
        raise ValueError(f"No official test split found in {path}")
    return attributes


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for index, row in enumerate(csv.reader(stream), 1):
            if not row:
                continue
            try:
                frame, identity = int(float(row[0])), int(float(row[1]))
                left, top, width, height = map(float, row[2:6])
                extra = tuple(map(float, row[6:]))
            except (IndexError, ValueError) as exc:
                raise ValueError(f"{path}:{index}: invalid annotation") from exc
            if width > 0 and height > 0:
                yield frame, identity, (left, top, left + width, top + height), extra


def load_detections(path):
    detections = defaultdict(list)
    for frame, _, box, _ in rows(path):
        detections[frame].append(box)
    return detections


def load_tracks(path):
    trajectories = defaultdict(dict)
    for frame, identity, box, _ in rows(path):
        if identity in trajectories[frame]:
            raise ValueError(f"{path}: duplicate ID {identity} in frame {frame}")
        trajectories[frame][identity] = box
    return trajectories


def occlusion_runs(labels):
    # UAVDT codes 1=none, 2=large, 3=medium, 4=small. The in-view code is 1.
    occluded_frames = sorted(frame for frame, state in labels.items() if state[0] == 1 and state[1] in (2, 3))
    if not occluded_frames:
        return
    start = previous = occluded_frames[0]
    for frame in occluded_frames[1:]:
        if frame != previous + 1:
            yield start, previous
            start = frame
        previous = frame
    yield start, previous


def find_anchor_window(labels, start, end):
    before = [frame for frame in range(max(1, start - 15), start) if labels.get(frame) == (1, 1)]
    after = [frame for frame in range(end + 1, end + 16) if labels.get(frame) == (1, 1)]
    return before[-5:], after[:5]


def analyze_sequence(data, sequence, weather, iou_threshold):
    ground_truth = load_tracks(data / "GT" / f"{sequence}_gt.txt")
    detections = load_detections(data / "RES_DET" / "det_FRCNN" / f"{sequence}.txt")
    tracks = load_tracks(data / "RES_MOT" / "FRCNN" / "SORT" / f"{sequence}.txt")
    labels = defaultdict(dict)
    for frame, object_id, _, attributes in rows(data / "GT" / f"{sequence}_gt_whole.txt"):
        labels[object_id][frame] = tuple(map(int, attributes[:2]))

    first_track_frames = {}
    for frame, objects in sorted(tracks.items()):
        for prediction_id in objects:
            first_track_frames.setdefault(prediction_id, frame)

    counts = Counter()
    assignments = {}
    for frame, objects in sorted(ground_truth.items()):
        det_matches = match_boxes(list(objects.values()), detections.get(frame, []), iou_threshold=iou_threshold)
        object_ids = list(objects)
        detected = {object_ids[i] for i, _ in det_matches}
        tracked = match_frame(objects, tracks.get(frame, {}), iou_threshold=iou_threshold)
        assignments[frame] = tracked
        counts["gt_boxes"] += len(objects)
        counts["det_missing"] += len(objects) - len(detected)
        counts["track_missing"] += len(objects) - len(tracked)
        counts["both_missing"] += len(objects) - len(detected | set(tracked))
        counts["det_present_track_missing"] += len(detected - tracked.keys())
        counts["det_missing_track_present"] += len(tracked.keys() - detected)

    events = []
    for target_id, target_labels in sorted(labels.items()):
        for start, end in occlusion_runs(target_labels):
            if end - start + 1 < 3:
                continue
            before, after = find_anchor_window(target_labels, start, end)
            before = [frame for frame in before if target_id in ground_truth.get(frame, {})]
            after = [frame for frame in after if target_id in ground_truth.get(frame, {})]
            if len(before) < 2 or len(after) < 2:
                continue
            before_ids = stable_anchors(assignments, before)
            after_ids = stable_anchors(assignments, after)
            seen_before = {pred_id for pred_id, first_frame in first_track_frames.items() if first_frame < start}
            outcome = classify_reappearance(target_id, before_ids, after_ids, seen_before=seen_before)
            events.append({
                "sequence": sequence,
                "weather": weather,
                "ground_truth_id": target_id,
                "occlusion_start_frame": start,
                "occlusion_end_frame": end,
                "before_frames": " ".join(map(str, before)),
                "after_frames": " ".join(map(str, after)),
                "before_id": before_ids.get(target_id, ""),
                "after_id": after_ids.get(target_id, ""),
                "outcome": outcome,
            })
            counts[outcome] += 1
    return counts, events


def write_csv(path, columns, records):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(records)


def main():
    parser = argparse.ArgumentParser(description="Diagnose UAVDT Faster R-CNN + SORT predictions.")
    parser.add_argument("--data", type=Path, default=Path(__file__).resolve().parent / "data")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent / "results")
    parser.add_argument("--iou", type=float, default=0.5)
    args = parser.parse_args()
    if not 0 < args.iou <= 1:
        parser.error("--iou must be greater than 0 and at most 1")

    attributes = load_sequence_attributes(args.data / "M_attr.zip")
    toolkit = args.data / "official_toolkit"
    sequences = []
    events = []
    groups = defaultdict(Counter)
    missing = []
    keys = FRAME_OUTCOMES + OCCLUSION_OUTCOMES
    for sequence, weather in sorted(attributes.items()):
        required = (
            toolkit / "GT" / f"{sequence}_gt.txt",
            toolkit / "GT" / f"{sequence}_gt_whole.txt",
            toolkit / "RES_DET" / "det_FRCNN" / f"{sequence}.txt",
            toolkit / "RES_MOT" / "FRCNN" / "SORT" / f"{sequence}.txt",
        )
        if not all(path.is_file() for path in required):
            missing.append(sequence)
            continue
        counts, sequence_events = analyze_sequence(toolkit, sequence, weather, args.iou)
        groups[weather].update(counts)
        groups[weather]["sequences"] += 1
        sequences.append({"sequence": sequence, "weather": weather, **{key: counts[key] for key in keys}})
        events.extend(sequence_events)
    if not sequences:
        parser.error("No test sequence has all four required input files")

    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / "sequences.csv", ("sequence", "weather") + keys, sequences)
    write_csv(
        args.output / "occlusion_events.csv",
        ("sequence", "weather", "ground_truth_id", "occlusion_start_frame", "occlusion_end_frame",
         "before_frames", "after_frames", "before_id", "after_id", "outcome"),
        events,
    )
    write_csv(args.output / "by_weather.csv", ("weather", "sequences") + keys, [
        {"weather": weather, "sequences": counts["sequences"], **{key: counts[key] for key in keys}}
        for weather, counts in sorted(groups.items())
    ])
    (args.output / "coverage.txt").write_text(
        f"IoU: {args.iou:g}\nOfficial test sequences: {len(attributes)}\n"
        f"Analyzed: {len(sequences)}\nMissing: {', '.join(missing) or '(none)'}\n",
        encoding="utf-8",
    )
    print((args.output / "coverage.txt").read_text(encoding="utf-8").strip())
    for weather, counts in sorted(groups.items()):
        print(weather, {key: counts[key] for key in ("sequences",) + keys})


if __name__ == "__main__":
    main()
