"""Match airborne traffic detections and classify observed ID changes."""

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence, Set

import numpy as np
from scipy.optimize import linear_sum_assignment


def match_boxes(
    gt_boxes: Sequence[Sequence[float]],
    predicted_boxes: Sequence[Sequence[float]],
    *,
    iou_threshold: float = 0.5,
) -> list[tuple[int, int]]:
    """Match xyxy boxes by maximum cardinality, then maximum summed IoU."""
    if not 0 < iou_threshold <= 1:
        raise ValueError("iou_threshold must be in (0, 1]")
    if len(gt_boxes) == 0 or len(predicted_boxes) == 0:
        return []

    gt = np.asarray(gt_boxes, dtype=np.float64)
    predicted = np.asarray(predicted_boxes, dtype=np.float64)
    if gt.ndim != 2 or gt.shape[1] != 4 or predicted.ndim != 2 or predicted.shape[1] != 4:
        raise ValueError("Expected arrays of xyxy boxes with shape (N, 4)")
    if not np.isfinite(gt).all() or not np.isfinite(predicted).all():
        raise ValueError("Box coordinates must be finite")

    upper_left = np.maximum(gt[:, None, :2], predicted[None, :, :2])
    lower_right = np.minimum(gt[:, None, 2:], predicted[None, :, 2:])
    intersection = np.maximum(lower_right - upper_left, 0).prod(axis=2)
    gt_area = np.maximum(gt[:, 2:] - gt[:, :2], 0).prod(axis=1)
    predicted_area = np.maximum(predicted[:, 2:] - predicted[:, :2], 0).prod(axis=1)
    union = gt_area[:, None] + predicted_area[None, :] - intersection
    iou = np.divide(intersection, union, out=np.zeros_like(union), where=union > 0)

    eligible = iou >= iou_threshold
    # A single eligible pair must be worth more than the total possible IoU.
    cardinality_bonus = min(len(gt), len(predicted)) + 1
    score = np.where(eligible, cardinality_bonus + iou, 0)
    gt_indices, predicted_indices = linear_sum_assignment(score, maximize=True)
    return [
        (int(gt_index), int(predicted_index))
        for gt_index, predicted_index in zip(gt_indices, predicted_indices)
        if eligible[gt_index, predicted_index]
    ]


def match_frame(
    gt_boxes_by_id: Mapping[int, Sequence[float]],
    predicted_boxes_by_id: Mapping[int, Sequence[float]],
    *,
    iou_threshold: float = 0.5,
) -> dict[int, int]:
    """Return GT ID -> tracker ID for eligible boxes in a frame.

    The caller should supply only the applicable class and filter ignored boxes.
    """
    gt_ids = list(gt_boxes_by_id)
    predicted_ids = list(predicted_boxes_by_id)
    matches = match_boxes(
        list(gt_boxes_by_id.values()),
        list(predicted_boxes_by_id.values()),
        iou_threshold=iou_threshold,
    )
    return {gt_ids[gt_index]: predicted_ids[predicted_index] for gt_index, predicted_index in matches}


def stable_anchors(
    matches_by_frame: Mapping[int, Mapping[int, int]],
    frames: Iterable[int],
    *,
    min_support: int = 2,
) -> dict[int, int]:
    """Keep GT/track ID pairs supported by multiple and unambiguous observations."""
    if min_support < 1:
        raise ValueError("min_support must be positive")

    by_gt: dict[int, Counter[int]] = defaultdict(Counter)
    by_track: dict[int, set[int]] = defaultdict(set)
    for frame in set(frames):
        for gt_id, track_id in matches_by_frame.get(frame, {}).items():
            by_gt[gt_id][track_id] += 1
            by_track[track_id].add(gt_id)

    anchors = {}
    for gt_id, track_counts in by_gt.items():
        if len(track_counts) == 1:
            track_id, count = next(iter(track_counts.items()))
            if count >= min_support and len(by_track[track_id]) == 1:
                anchors[gt_id] = track_id
    return anchors


def classify_reappearance(
    target_id: int,
    before_ids: Mapping[int, int],
    after_ids: Mapping[int, int],
    *,
    seen_before: Set[int],
) -> str:
    """Classify a target using distinct, trustworthy before and after anchors.

    A reciprocal pair of observed ID changes confirms a mutual swap. An ID
    already in use without a reliable pre-event owner is unresolved. The
    caller defines the track ID history before the reappearance event.
    """
    if target_id not in before_ids or target_id not in after_ids:
        return "unresolved"

    previous = before_ids[target_id]
    current = after_ids[target_id]
    if current == previous:
        return "preserved"

    previous_owners = [gt_id for gt_id, track_id in before_ids.items() if track_id == current]
    if len(previous_owners) > 1:
        return "unresolved"
    if previous_owners:
        other_target = previous_owners[0]
        if after_ids.get(other_target) == previous:
            return "mutual_swap"
        return "wrong_target"

    if current in seen_before:
        return "unresolved"
    return "restart"
