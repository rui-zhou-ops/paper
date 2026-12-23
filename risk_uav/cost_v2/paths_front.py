"""Node 15: one unused UAVDT video from each remaining prefix."""

import os
from strata_front import generate

VIDEOS = {
    "M0204": 350,
    "M0402": 410,
    "M0605": 787,
    "M0704": 832,
    "M1005": 537,
    "M1306": 1200,
}

if __name__ == "__main__":
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
    os.environ["OMP_NUM_THREADS"] = os.environ["MKL_NUM_THREADS"] = "1"
    import torch

    generate(VIDEOS, __doc__)
