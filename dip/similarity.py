"""Grayscale conversion, correlation, and the difference image."""

from __future__ import annotations

import numpy as np


def to_gray(image: np.ndarray) -> np.ndarray:
    """ITU-R BT.601 luma. Matching uses this single channel, not RGB."""
    rgb = np.asarray(image, dtype=np.float64)
    return 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]


def zncc(left: np.ndarray, right: np.ndarray) -> float:
    """Zero-mean normalized cross-correlation, in the range -1 to 1.

    Subtracting the mean reduces the effect of a brightness shift.
    Dividing by the vector lengths reduces the effect of contrast.
    1 means the two filtered portraits have the same pattern.
    """
    a = np.asarray(left, dtype=np.float64).ravel()
    b = np.asarray(right, dtype=np.float64).ravel()
    a = a - a.mean()
    b = b - b.mean()
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom < 1e-8:
        return 0.0
    return float(np.dot(a, b) / denom)


def gray_to_rgb(gray: np.ndarray) -> np.ndarray:
    channel = np.clip(np.rint(gray), 0, 255).astype(np.uint8)
    return np.dstack([channel, channel, channel]).astype(np.float64)


def absolute_difference(left: np.ndarray, right: np.ndarray) -> np.ndarray:
    """Absolute grayscale difference. Dark pixels are where the portraits agree."""
    return gray_to_rgb(np.abs(np.asarray(left) - np.asarray(right)))
