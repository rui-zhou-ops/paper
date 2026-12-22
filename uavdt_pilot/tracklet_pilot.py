"""Compare training-free re-linking methods on public UAVDT tracker outputs."""

from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from analyze import load_sequence_attributes, load_tracks, rows, write_csv
from association import match_frame


ROOT = Path(__file__).resolve().parent
ANCHORS = 5
MIN_TRACK_LENGTH = 5
MOTION_GATE = 3.0
VERIFY_IOU = 0.5
SOFT_PENALTY = 0.1


@dataclass
class Tracklet:
    identity: int
    frames: np.ndarray
    boxes: np.ndarray

    def anchors(self, end):
        subset = slice(-ANCHORS, None) if end else slice(ANCHORS)
        return self.frames[subset], self.boxes[subset]


def collect_tracklets(tracks):
    by_identity = defaultdict(list)
    for frame, objects in sorted(tracks.items()):
        for identity, box in objects.items():
            by_identity[identity].append((frame, box))
    tracklets = []
    for identity, observations in by_identity.items():
        if len(observations) >= MIN_TRACK_LENGTH:
            frames, boxes = zip(*observations)
            tracklets.append(Tracklet(identity, np.array(frames), np.array(boxes)))
    return tracklets


def center(box):
    return (box[..., :2] + box[..., 2:]) / 2


def predict_center(frames, boxes, frame):
    points = center(boxes)
    time = frames - frames.mean()
    velocity = time @ points / (time @ time)
    return points.mean(axis=0) + velocity * (frame - frames.mean())


def geometry(previous, following, gap, max_gap):
    earlier_frames, earlier_boxes = previous.anchors(end=True)
    later_frames, later_boxes = following.anchors(end=False)
    earlier_box, later_box = earlier_boxes[-1], later_boxes[0]
    earlier_center, later_center = center(earlier_box), center(later_box)
    earlier_size, later_size = earlier_box[2:] - earlier_box[:2], later_box[2:] - later_box[:2]
    scale = max(8.0, np.linalg.norm((earlier_size + later_size) / 2))
    endpoint_shift = np.linalg.norm(earlier_center - later_center) / scale
    forward_error = np.linalg.norm(predict_center(earlier_frames, earlier_boxes, later_frames[0]) - later_center)
    backward_error = np.linalg.norm(predict_center(later_frames, later_boxes, earlier_frames[-1]) - earlier_center)
    motion_error = (forward_error + backward_error) / (2 * scale)
    if min(endpoint_shift, motion_error) > MOTION_GATE:
        return None
    size_penalty = np.abs(np.log(later_size / earlier_size)).mean()
    time_penalty = gap / max_gap
    return float(np.exp(-endpoint_shift - time_penalty)), float(np.exp(-motion_error - size_penalty - time_penalty))


def geometrical_candidates(tracklets, max_gap):
    by_end = sorted(tracklets, key=lambda track: (track.frames[-1], track.identity))
    end_frames = np.array([track.frames[-1] for track in by_end], dtype=int)
    for following in tracklets:
        start = following.frames[0]
        first = np.searchsorted(end_frames, start - max_gap - 1)
        last = np.searchsorted(end_frames, start)
        for previous in by_end[first:last]:
            gap = int(start - previous.frames[-1] - 1)
            scores = geometry(previous, following, gap, max_gap)
            if scores is not None:
                yield previous, following, gap, scores


def anchor_owner(track, end, owners):
    frames, _ = track.anchors(end)
    labels = Counter(owners.get((int(frame), track.identity)) for frame in frames)
    labels.pop(None, None)
    if len(labels) == 1:
        identity, support = labels.most_common(1)[0]
        if support >= 3:
            return identity


def max_iou(box, detections):
    if len(detections) == 0:
        return 0.0
    intersection = np.maximum(np.minimum(box[2:], detections[:, 2:]) -
                              np.maximum(box[:2], detections[:, :2]), 0).prod(axis=1)
    union = (box[2:] - box[:2]).prod() + (detections[:, 2:] - detections[:, :2]).prod(axis=1) - intersection
    return float(np.max(intersection / union))


def sides_agree(scores):
    return min(float(np.median(scores[0])), float(np.median(scores[1]))) >= VERIFY_IOU


def score_sequence(toolkit, track_path, sequence, weather, args, rgb_verifier):
    ground_truth = load_tracks(toolkit / "GT" / f"{sequence}_gt.txt")
    tracks = load_tracks(track_path)
    labels = defaultdict(dict)
    for frame, identity, _, state in rows(toolkit / "GT" / f"{sequence}_gt_whole.txt"):
        labels[identity][frame] = tuple(map(int, state[:2]))
    detections = defaultdict(list)
    for frame, _, box, _ in rows(toolkit / "RES_DET" / "det_FRCNN" / f"{sequence}.txt"):
        detections[frame].append(box)
    detections = {frame: np.array(boxes) for frame, boxes in detections.items()}
    owners = {}
    for frame, objects in tracks.items():
        if frame in ground_truth:
            assignment = match_frame(ground_truth[frame], objects, iou_threshold=args.eval_iou)
            owners.update({(frame, pred_id): gt_id for gt_id, pred_id in assignment.items()})
    tracklets = collect_tracklets(tracks)
    detector_scores, rgb_scores = {}, {}

    def visual_scores(track, end):
        cache_key = track.identity, end
        if cache_key not in rgb_scores:
            frames, boxes = track.anchors(end)
            available = [(int(frame), box) for frame, box in zip(frames, boxes)
                         if rgb_verifier.available(sequence, int(frame))]
            if len(available) < 2:
                rgb_scores[cache_key] = None
            else:
                # Take two temporally closest anchors. Selection depends only on the tracker and files.
                picked = available[-2:] if end else available[:2]
                rgb_scores[cache_key] = [rgb_verifier.score(sequence, frame, box) for frame, box in picked]
        return rgb_scores[cache_key]

    def detector_side(track, end):
        cache_key = track.identity, end
        if cache_key not in detector_scores:
            frames, boxes = track.anchors(end)
            detector_scores[cache_key] = [max_iou(box, detections.get(frame, [])) for frame, box in zip(frames, boxes)]
        return detector_scores[cache_key]

    records = []
    for previous, following, gap, (nearest, motion) in geometrical_candidates(tracklets, args.max_gap):
        end, start = int(previous.frames[-1]), int(following.frames[0])
        det_pass = sides_agree((detector_side(previous, True), detector_side(following, False)))
        record = {"sequence": sequence, "weather": weather, "before_track": previous.identity,
                  "after_track": following.identity, "before_frame": end, "after_frame": start, "gap_frames": gap,
                  "endpoint": nearest, "motion": motion, "public_det_verified": det_pass,
                  "public_det_soft": motion if det_pass else motion * SOFT_PENALTY,
                  "rgb_before_iou": "", "rgb_after_iou": "", "rgb_verified": "", "rgb_soft": ""}
        if rgb_verifier is not None:
            previous_frames, _ = previous.anchors(True)
            following_frames, _ = following.anchors(False)
            has_both_sides = all(sum(rgb_verifier.available(sequence, int(f)) for f in frames) >= 2
                                 for frames in (previous_frames, following_frames))
            if has_both_sides:
                before, after = visual_scores(previous, True), visual_scores(following, False)
                rgb_pass = sides_agree((before, after))
                record.update(rgb_before_iou=float(np.median(before)), rgb_after_iou=float(np.median(after)),
                              rgb_verified=rgb_pass, rgb_soft=motion if rgb_pass else motion * SOFT_PENALTY)

        # Ground truth is used after scoring. A fragment without a reliable owner remains unknown.
        before_id = anchor_owner(previous, True, owners)
        after_id = anchor_owner(following, False, owners)
        verdict = "unknown" if before_id is None or after_id is None else "correct" if before_id == after_id else "wrong"
        occlusion = ""
        if verdict == "correct":
            states = [labels[before_id].get(frame) for frame in range(end, start + 1)]
            if any(state is not None and state[0] != 1 for state in states):
                occlusion = "out_of_view_overlap"
            elif any(state is not None and state[1] in (2, 3) for state in states):
                occlusion = "medium_or_large"
            elif any(state == (1, 4) for state in states):
                occlusion = "small"
            elif all(state == (1, 1) for state in states):
                occlusion = "clear"
            else:
                occlusion = "annotation_gap"
        record.update(before_gt=before_id, after_gt=after_id, verdict=verdict, visibility=occlusion)
        records.append(record)
    return records


def ranked_links(records, score, eligible):
    used_before, used_after = set(), set()
    for record in sorted(records, key=lambda item: (-item[score], item["sequence"], item["after_frame"],
                                                    item["before_track"], item["after_track"])):
        if eligible and not record[eligible]:
            continue
        before = record["sequence"], record["before_track"]
        after = record["sequence"], record["after_track"]
        if before in used_before or after in used_after:
            continue
        used_before.add(before)
        used_after.add(after)
        yield record


def summarize(records, cohort, methods):
    ranked = {label: list(ranked_links(records, score, eligible)) for label, score, eligible in methods}
    common = min(map(len, ranked.values()))
    for label, links in ranked.items():
        budgets = {1, 3, 5, 10, 25, 50, 100, 250, 500, 750, common, len(links)}
        for budget in sorted(budgets):
            if budget > len(links):
                continue
            accepted = links[:budget]
            counts = Counter(record["verdict"] for record in accepted)
            visibility = Counter(record["visibility"] for record in accepted if record["verdict"] == "correct")
            yield {"cohort": cohort, "method": label, "pairs_in_pool": len(records), "accepted": budget,
                   "correct": counts["correct"], "wrong": counts["wrong"], "unknown": counts["unknown"],
                   "correct_medium_large_occlusion": visibility["medium_or_large"],
                   "correct_small_occlusion": visibility["small"]}


def compare_occlusion_candidates(records, methods):
    """Rank competing links for events whose true link is in the evaluated candidate pool."""
    by_reappearance = defaultdict(list)
    for pair in records:
        by_reappearance[pair["sequence"], pair["after_track"]].append(pair)
    for alternatives in by_reappearance.values():
        true_links = {pair["before_track"] for pair in alternatives if pair["visibility"] == "medium_or_large"}
        if not true_links:
            continue
        seq, after = alternatives[0]["sequence"], alternatives[0]["after_track"]
        for method, score, eligible in methods:
            ranked = sorted((pair for pair in alternatives if not eligible or pair[eligible]),
                            key=lambda pair: (-pair[score], pair["before_track"]))
            true_rank = next((i for i, pair in enumerate(ranked, 1) if pair["before_track"] in true_links), "")
            top = ranked[0] if ranked else None
            yield {"sequence": seq, "after_track": after, "method": method, "alternatives": len(alternatives),
                   "eligible": len(ranked), "best_true_rank": true_rank, "top1": top["verdict"] if top else "deferred",
                   "top1_before_track": top["before_track"] if top else ""}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--track-dir", type=Path, default=ROOT / "data" / "official_toolkit" / "RES_MOT" / "FRCNN" / "SORT")
    parser.add_argument("--frames", type=Path, help="UAVDT RGB frame root. Enables Grounding DINO.")
    parser.add_argument("--frame-windows", type=Path, help="CSV of sequence, first_frame, last_frame for allowed RGB frames.")
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "tracklet_sort")
    parser.add_argument("--sequences", nargs="+", help="Defaults to the 20 official test sequences.")
    parser.add_argument("--max-gap", type=int, default=30)
    parser.add_argument("--eval-iou", type=float, default=0.5)
    args = parser.parse_args()
    if args.max_gap < 1 or not 0 < args.eval_iou <= 1:
        parser.error("--max-gap must be positive and --eval-iou must be in (0, 1]")
    if args.frame_windows and args.frames is None:
        parser.error("--frame-windows requires --frames")
    rgb_verifier = None
    if args.frames is not None:
        from roi_semantic import RGBVerifier

        frame_windows = None
        if args.frame_windows:
            frame_windows = defaultdict(list)
            with args.frame_windows.open(encoding="utf-8-sig", newline="") as stream:
                for row in csv.DictReader(stream):
                    frame_windows[row["sequence"]].append((int(row["first_frame"]), int(row["last_frame"])))
        rgb_verifier = RGBVerifier(args.frames, frame_windows)
    data = ROOT / "data"
    attributes = load_sequence_attributes(data / "M_attr.zip")
    records = []
    for sequence in args.sequences or sorted(attributes):
        if sequence not in attributes:
            parser.error(f"Unknown official test sequence: {sequence}")
        track_path = args.track_dir / f"{sequence}.txt"
        if not track_path.is_file():
            parser.error(f"Missing track input: {track_path}")
        batch = score_sequence(data / "official_toolkit", track_path, sequence, attributes[sequence], args, rgb_verifier)
        verdicts = Counter(row["verdict"] for row in batch)
        print(sequence, len(batch), dict(verdicts), "RGB", sum(row["rgb_soft"] != "" for row in batch), flush=True)
        records.extend(batch)
    if not records:
        parser.error("No candidate links")
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / "links.csv", list(records[0]), records)
    baseline_methods = [("endpoint", "endpoint", None), ("bidirectional_motion", "motion", None),
                        ("public_detector_hard", "motion", "public_det_verified"),
                        ("public_detector_soft", "public_det_soft", None)]
    summary = list(summarize(records, "all_candidate_pairs", baseline_methods))
    natural = list(compare_occlusion_candidates(records, baseline_methods))
    long_gap = [record for record in records if record["gap_frames"] >= 5]
    if long_gap:
        summary.extend(summarize(long_gap, "gaps_at_least_5_frames", baseline_methods))
    rgb = [record for record in records if record["rgb_soft"] != ""]
    if rgb:
        rgb_methods = baseline_methods + [("grounding_dino_hard", "motion", "rgb_verified"),
                                          ("grounding_dino_soft", "rgb_soft", None)]
        summary.extend(summarize(rgb, "rgb_available_pairs", rgb_methods))
        natural_rgb = list(compare_occlusion_candidates(rgb, rgb_methods))
        if natural_rgb:
            write_csv(args.output / "occlusion_ranks_rgb.csv", list(natural_rgb[0]), natural_rgb)
        for weather in sorted({record["weather"] for record in rgb}):
            summary.extend(summarize([record for record in rgb if record["weather"] == weather],
                                     f"rgb_{weather}", rgb_methods))
    write_csv(args.output / "comparison.csv", list(summary[0]), summary)
    if natural:
        write_csv(args.output / "occlusion_ranks.csv", list(natural[0]), natural)
    if rgb_verifier is not None and not rgb:
        parser.error("No candidate pair had sufficient RGB anchors on both sides; geometry-only results were saved")


if __name__ == "__main__":
    main()
