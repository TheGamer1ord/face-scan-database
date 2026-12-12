"""Choose a mean filter, a Gaussian filter, or mean followed by Gaussian."""

from __future__ import annotations

import numpy as np

from dip.filters import apply_kernel_rgb, gaussian_kernel, mean_kernel

MATCH_SIZE = 160
DISPLAY_SIZE = 360


def kernels_for(mode: str, size: int, sigma: float) -> dict[str, np.ndarray]:
    if mode not in {"mean", "gaussian", "both"}:
        raise ValueError("Mode must be mean, gaussian, or both")
    kernels: dict[str, np.ndarray] = {}
    if mode in {"mean", "both"}:
        kernels["mean"] = mean_kernel(size)
    if mode in {"gaussian", "both"}:
        kernels["gaussian"] = gaussian_kernel(size, sigma)
    return kernels


def apply_mode(image: np.ndarray, mode: str, kernels: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Return the intermediate and final smoothed RGB images.

    "both" means the mean filter first, then the Gaussian filter.
    """
    stages: dict[str, np.ndarray] = {}
    if mode == "mean":
        stages["mean"] = apply_kernel_rgb(image, kernels["mean"])
        stages["final"] = stages["mean"]
    elif mode == "gaussian":
        stages["gaussian"] = apply_kernel_rgb(image, kernels["gaussian"])
        stages["final"] = stages["gaussian"]
    elif mode == "both":
        stages["mean"] = apply_kernel_rgb(image, kernels["mean"])
        stages["both"] = apply_kernel_rgb(stages["mean"], kernels["gaussian"])
        stages["final"] = stages["both"]
    else:
        raise ValueError("Mode must be mean, gaussian, or both")
    return stages
