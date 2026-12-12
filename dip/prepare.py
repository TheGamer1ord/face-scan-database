"""Crop and resize a portrait before filtering. No smoothing here."""

from __future__ import annotations

import numpy as np
from PIL import Image

RESAMPLE = Image.Resampling.LANCZOS


def center_square(im: Image.Image) -> Image.Image:
    width, height = im.size
    side = min(width, height)
    left = (width - side) // 2
    top = (height - side) // 2
    return im.crop((left, top, left + side, top + side))


def prepare_array(im: Image.Image, size: int) -> np.ndarray:
    """Square center crop, then resize to size x size. Values are 0..255."""
    working = im.copy()
    working.thumbnail((1200, 1200), RESAMPLE)
    working = center_square(working).resize((size, size), RESAMPLE)
    return np.asarray(working, dtype=np.float64)
