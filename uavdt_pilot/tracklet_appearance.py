"""Evaluate single- and multi-frame DINOv2 cues on frozen RGB link candidates."""

from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageOps
from transformers import AutoImageProcessor, AutoModel

from analyze import load_tracks, write_csv
from tracklet_pilot import ROOT, collect_tracklets, compare_occlusion_candidates, ranked_links


MODEL = "facebook/dinov2-base"
REVISION = "f9e44c814b77203eaa57a6bdbbd535f21ede1415"
APPEARANCE_WEIGHT = 4.0
BUDGETS = (1, 3, 5, 10, 24, 50)
METHODS = (
    ("endpoint", "endpoint", None),
    ("bidirectional_motion", "motion", None),
    ("grounding_dino_hard", "motion", "rgb_verified"),
    ("grounding_dino_soft", "rgb_soft", None),
    ("rgb_histogram_two_frames", "color_two", None),
    ("motion_rgb_histogram_two_frames", "motion_color_two", None),
    ("appearance_two_frames", "cosine_two", None),
    ("motion_appearance_one_frame", "motion_one", None),
    ("motion_appearance_two_frames", "motion_two", None),
    ("motion_appearance_available_frames", "motion_all", None),
    ("motion_appearance_two_frames_and_semantic", "motion_two_semantic", None),
)


def read_frozen_pairs(path, selected_events=None):
    records = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            key = row["sequence"], int(row["after_track"])
            if selected_events is not None and key not in selected_events:
                continue
            if row["rgb_soft"] == "":
                if selected_events is not None:
                    raise ValueError(f"Missing RGB score for candidate of long-gap event {key}")
                continue
            for key in ("before_track", "after_track", "before_frame", "after_frame", "gap_frames"):
                row[key] = int(row[key])
            for key in ("endpoint", "motion", "rgb_soft"):
                row[key] = float(row[key])
            row["rgb_verified"] = row["rgb_verified"] == "True"
            records.append(row)
    keys = {(row["sequence"], row["before_track"], row["after_track"]) for row in records}
    if not records or len(keys) != len(records):
        raise ValueError(f"Expected a non-empty set of unique RGB pairs in {path}")
    return records


def crop_references(records, track_root, frame_root, windows):
    @lru_cache(maxsize=None)
    def tracks(sequence):
        data = load_tracks(track_root / f"{sequence}.txt")
        return {track.identity: track for track in collect_tracklets(data)}

    @lru_cache(maxsize=None)
    def references(sequence, identity, end, boundary):
        frames, boxes = tracks(sequence)[identity].anchors(end)
        if boundary != int(frames[-1 if end else 0]):
            raise ValueError(f"Inconsistent track boundary for {sequence} track {identity}")
        choices = list(zip(frames, boxes))
        if end:
            choices.reverse()
        allowed = windows.get(sequence, ()) if windows is not None else None
        crops = []
        for frame, box in choices:
            frame = int(frame)
            if allowed is not None and not any(start <= frame <= stop for start, stop in allowed):
                continue
            path = frame_root / sequence / f"img{frame:06d}.jpg"
            if path.is_file():
                crops.append((path, tuple(map(float, box))))
        if len(crops) < 2:
            raise ValueError(f"Missing original RGB anchors for {sequence} track {identity}")
        return crops

    return [
        (references(row["sequence"], row["before_track"], True, row["before_frame"]),
         references(row["sequence"], row["after_track"], False, row["after_frame"]))
        for row in records
    ]


def vehicle_crop(reference):
    path, (left, top, right, bottom) = reference
    with Image.open(path) as frame:
        left, top = max(0, int(np.floor(left))), max(0, int(np.floor(top)))
        right, bottom = min(frame.width, int(np.ceil(right))), min(frame.height, int(np.ceil(bottom)))
        if right <= left or bottom <= top:
            raise ValueError(f"Empty vehicle crop in {path}: {reference[1]}")
        vehicle = frame.crop((left, top, right, bottom)).convert("RGB")
    return vehicle


def rgb_histogram(vehicle):
    channels = np.asarray(vehicle, dtype=np.uint16) // 32
    bins = channels[..., 0] * 64 + channels[..., 1] * 8 + channels[..., 2]
    return np.bincount(bins.ravel(), minlength=512) / bins.size


def image_embeddings(crops, batch_size):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    processor = AutoImageProcessor.from_pretrained(MODEL, revision=REVISION, use_fast=True)
    model = AutoModel.from_pretrained(MODEL, revision=REVISION).eval().to(device)
    print(f"{len(crops)} unique vehicle crops, device={device}, batch={batch_size}", flush=True)
    embeddings, histograms = {}, {}
    for offset in range(0, len(crops), batch_size):
        batch = crops[offset:offset + batch_size]
        vehicles = [vehicle_crop(reference) for reference in batch]
        histograms.update(zip(batch, map(rgb_histogram, vehicles)))
        padded = [ImageOps.pad(image, (224, 224), method=Image.Resampling.BICUBIC, color=(124, 116, 104))
                  for image in vehicles]
        inputs = processor(images=padded, do_resize=False,
                           do_center_crop=False, return_tensors="pt").to(device)
        with torch.inference_mode():
            tokens = model(**inputs).last_hidden_state[:, 0, :]
            vectors = torch.nn.functional.normalize(tokens, dim=-1).cpu().numpy()
        embeddings.update(zip(batch, vectors))
    return embeddings, histograms


def prototype(references, embeddings):
    mean = np.mean([embeddings[reference] for reference in references], axis=0)
    return mean / np.linalg.norm(mean)


def score_pairs(records, pair_references, embeddings, histograms):
    for row, (before, after) in zip(records, pair_references):
        cosine_one = float(np.dot(embeddings[before[0]], embeddings[after[0]]))
        cosine_two = float(prototype(before[:2], embeddings) @ prototype(after[:2], embeddings))
        cosine_all = float(prototype(before, embeddings) @ prototype(after, embeddings))
        motion_one, motion_two, motion_all = (
            float(row["motion"] * np.exp(APPEARANCE_WEIGHT * (min(1.0, cosine) - 1.0)))
            for cosine in (cosine_one, cosine_two, cosine_all)
        )
        motion_two_semantic = motion_two * (row["rgb_soft"] / row["motion"])
        before_color = np.mean([histograms[crop] for crop in before[:2]], axis=0)
        after_color = np.mean([histograms[crop] for crop in after[:2]], axis=0)
        color_two = float(np.sqrt(before_color * after_color).sum())
        row.update(cosine_one=cosine_one, cosine_two=cosine_two, cosine_all=cosine_all,
                   motion_one=motion_one, motion_two=motion_two, motion_all=motion_all,
                   motion_two_semantic=motion_two_semantic, color_two=color_two,
                   motion_color_two=row["motion"] * color_two,
                   before_anchors=len(before), after_anchors=len(after))


def fixed_budget_rows(records, cohort):
    for method, score, eligible in METHODS:
        links = list(ranked_links(records, score, eligible))
        for budget in BUDGETS:
            if len(links) < budget:
                continue
            counts = Counter(row["verdict"] for row in links[:budget])
            yield {"cohort": cohort, "method": method, "pairs_in_pool": len(records), "accepted": budget,
                   "correct": counts["correct"], "wrong": counts["wrong"], "unknown": counts["unknown"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frames", type=Path, default=ROOT / "data" / "rgb_smoke")
    parser.add_argument("--previous", type=Path, default=ROOT / "results")
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "tracklet_appearance")
    parser.add_argument("--long-gap-frames", type=Path, help="Run only the separate long-gap audit with its events.csv.")
    parser.add_argument("--batch", type=int, default=16)
    args = parser.parse_args()
    if args.batch < 1:
        parser.error("--batch must be positive")

    primary_windows = defaultdict(list)
    with (ROOT / "rgb_primary_windows.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            primary_windows[row["sequence"]].append((int(row["first_frame"]), int(row["last_frame"])))
    official_sort = ROOT / "data" / "official_toolkit" / "RES_MOT" / "FRCNN" / "SORT"
    selected_events = None
    cohorts = (
        ("tracklet_rgb_sort", official_sort, primary_windows),
        ("tracklet_rgb_occlusion_audit", official_sort, None),
        ("tracklet_rgb_night_gap60", official_sort, primary_windows),
        ("tracklet_rgb_bytetrack", ROOT / "data" / "modern_tracker", primary_windows),
    )
    frame_root = args.frames
    if args.long_gap_frames:
        frame_root = args.long_gap_frames
        with (frame_root / "events.csv").open(encoding="utf-8-sig", newline="") as stream:
            selected_events = {(row["sequence"], int(row["after_track"])) for row in csv.DictReader(stream)}
        cohorts = (("tracklet_rgb_long_gap", official_sort, None),)
    batches = {}
    crops = {}
    for name, track_dir, windows in cohorts:
        pairs = read_frozen_pairs(args.previous / name / "links.csv", selected_events)
        references = crop_references(pairs, track_dir, frame_root, windows)
        batches[name] = pairs, references
        for before, after in references:
            crops.update(dict.fromkeys(before + after))
        print(f"{name}: {len(pairs)} frozen pairs", flush=True)

    embeddings, histograms = image_embeddings(list(crops), args.batch)
    for name, (pairs, references) in batches.items():
        score_pairs(pairs, references, embeddings, histograms)
        out = args.output / name
        out.mkdir(parents=True, exist_ok=True)
        weather = sorted({row["weather"] for row in pairs})
        summary = list(fixed_budget_rows(pairs, "all_rgb_pairs"))
        for condition in weather:
            summary.extend(fixed_budget_rows([row for row in pairs if row["weather"] == condition], condition))
        events = list(compare_occlusion_candidates(pairs, METHODS))
        write_csv(out / "links.csv", list(pairs[0]), pairs)
        write_csv(out / "comparison.csv", list(summary[0]), summary)
        if events:
            write_csv(out / "occlusion_ranks.csv", list(events[0]), events)
        print(f"{name}: results written to {out}", flush=True)


if __name__ == "__main__":
    main()
