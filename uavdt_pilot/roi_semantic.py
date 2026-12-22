"""Run the original paper's Grounding DINO ROI check on native UAVDT frames."""

from pathlib import Path

import numpy as np
import torch
from PIL import Image
from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor


MODEL = "IDEA-Research/grounding-dino-tiny"
REVISION = "a2bb814dd30d776dcf7e30523b00659f4f141c71"


class RGBVerifier:
    def __init__(self, frame_root, frame_windows=None):
        self.frame_root = Path(frame_root)
        self.frame_windows = frame_windows
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.processor = AutoProcessor.from_pretrained(MODEL, revision=REVISION, use_fast=True)
        self.model = AutoModelForZeroShotObjectDetection.from_pretrained(MODEL, revision=REVISION).eval().to(self.device)

    def frame_path(self, sequence, frame):
        return self.frame_root / sequence / f"img{frame:06d}.jpg"

    def available(self, sequence, frame):
        if self.frame_windows is not None and not any(start <= frame <= end for start, end in self.frame_windows.get(sequence, ())):
            return False
        return self.frame_path(sequence, frame).is_file()

    def score(self, sequence, frame, box):
        with Image.open(self.frame_path(sequence, frame)) as image:
            width, height = image.size
            region = np.clip(box, (0, 0, 0, 0), (width, height, width, height))
            if np.any(region[2:] <= region[:2]):
                return 0.0
            center = (region[:2] + region[2:]) / 2
            radius = np.maximum((region[2:] - region[:2]) * 0.75, 16)
            left, top = np.maximum(np.floor(center - radius).astype(int), 0)
            right, bottom = np.minimum(np.ceil(center + radius).astype(int), (width, height))
            crop = image.crop((left, top, right, bottom)).convert("RGB")
        inputs = self.processor(images=crop, text="car. truck. bus.", return_tensors="pt",
                                size={"shortest_edge": 480, "longest_edge": 800}).to(self.device)
        with torch.inference_mode():
            outputs = self.model(**inputs)
            detections = self.processor.post_process_grounded_object_detection(
                outputs, inputs.input_ids, threshold=0.35, text_threshold=0.35,
                target_sizes=[(crop.height, crop.width)])[0]["boxes"].cpu().numpy()
        if not len(detections):
            return 0.0
        detections += (left, top, left, top)
        detections = np.clip(detections, (left, top, left, top), (right, bottom, right, bottom))
        intersection = np.maximum(np.minimum(region[2:], detections[:, 2:]) -
                                  np.maximum(region[:2], detections[:, :2]), 0).prod(axis=1)
        area = np.maximum(detections[:, 2:] - detections[:, :2], 0).prod(axis=1)
        union = (region[2:] - region[:2]).prod() + area - intersection
        return float(np.max(intersection / union))
