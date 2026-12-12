"""Mean and Gaussian smoothing. No database and no web code."""

from __future__ import annotations

import numpy as np


def mean_kernel(size: int) -> np.ndarray:
    """k x k box kernel. Every neighbor has weight 1/k^2.

    g(x, y) = (1/k^2) * sum of f over the k x k window centered at (x, y).
    """
    if size < 1 or size % 2 == 0:
        raise ValueError("Kernel size must be a positive odd integer")
    return np.full((size, size), 1.0 / (size * size), dtype=np.float64)


def gaussian_kernel(size: int, sigma: float) -> np.ndarray:
    """k x k Gaussian kernel, normalized so the weights sum to 1.

    The continuous form is
        G(x, y) = exp(-(x^2 + y^2) / (2 sigma^2)) / (2 pi sigma^2).
    On a discrete window the constant is replaced by dividing by the sum,
    which keeps the overall brightness of the photo stable.

    Sigma controls the spread. A very small sigma leaves the photo almost
    unchanged. A large sigma inside a small window behaves more like a mean filter.
    """
    if size < 1 or size % 2 == 0:
        raise ValueError("Kernel size must be a positive odd integer")
    if sigma <= 0:
        raise ValueError("Sigma must be positive")
    radius = size // 2
    ax = np.arange(-radius, radius + 1, dtype=np.float64)
    xx, yy = np.meshgrid(ax, ax)
    kernel = np.exp(-(xx * xx + yy * yy) / (2.0 * sigma * sigma))
    kernel /= kernel.sum()
    return kernel


def convolve2d(image: np.ndarray, kernel: np.ndarray) -> np.ndarray:
    """2D convolution with reflect padding.

    Implemented as a weighted sum of shifted copies of the image, which is
    the definition of discrete convolution. Reflect padding avoids a dark
    frame from zero-padding at the borders.
    """
    image = np.asarray(image, dtype=np.float64)
    kernel = np.asarray(kernel, dtype=np.float64)
    height, width = kernel.shape
    if height % 2 == 0 or width % 2 == 0:
        raise ValueError("Kernel size must be odd")
    pad_y, pad_x = height // 2, width // 2
    padded = np.pad(image, ((pad_y, pad_y), (pad_x, pad_x)), mode="reflect")
    out = np.zeros(image.shape, dtype=np.float64)
    for i in range(height):
        for j in range(width):
            weight = kernel[i, j]
            if weight == 0:
                continue
            out += weight * padded[i:i + image.shape[0], j:j + image.shape[1]]
    return out


def apply_kernel_rgb(image: np.ndarray, kernel: np.ndarray) -> np.ndarray:
    """Apply one kernel independently to each RGB channel."""
    image = np.asarray(image, dtype=np.float64)
    out = np.empty_like(image, dtype=np.float64)
    for channel in range(image.shape[2]):
        out[:, :, channel] = convolve2d(image[:, :, channel], kernel)
    return np.clip(out, 0.0, 255.0)
