"""Frozen node 16 front end and training partition."""

import os
from strata_front import generate, VIDEOS as NODE14
from paths_front import VIDEOS as NODE15

VIDEOS = {"M0206": 562, "M0207": 885, "M1006": 708}

if __name__ == "__main__":
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
    os.environ["OMP_NUM_THREADS"] = os.environ["MKL_NUM_THREADS"] = "1"
    import torch

    generate(VIDEOS, __doc__)
