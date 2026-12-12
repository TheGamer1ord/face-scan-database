"""Small numeric checks for the filters and the correlation score."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from dip.filters import convolve2d, gaussian_kernel, mean_kernel
from dip.pipeline import apply_mode, kernels_for
from dip.prepare import prepare_array
from dip.similarity import to_gray, zncc


def self_check() -> None:
    mean = mean_kernel(5)
    gauss = gaussian_kernel(5, 1.2)
    assert mean.shape == (5, 5)
    assert abs(mean.sum() - 1.0) < 1e-12
    assert abs(gauss.sum() - 1.0) < 1e-12
    assert gauss[2, 2] == gauss.max()

    flat = np.full((21, 21), 128.0)
    assert np.allclose(convolve2d(flat, mean), flat)
    assert np.allclose(convolve2d(flat, gauss), flat)

    impulse = np.zeros((21, 21))
    impulse[10, 10] = 255.0
    spread = convolve2d(impulse, mean_kernel(3))
    assert abs(spread[10, 10] - (255.0 / 9.0)) < 1e-6
    assert spread[10, 10] < 255.0

    color = np.zeros((15, 15, 3))
    color[..., 0] = 10
    color[..., 1] = 80
    color[..., 2] = 200
    kernels = kernels_for("both", 3, 1.0)
    stages = apply_mode(color, "both", kernels)
    assert np.allclose(stages["final"], color, atol=1e-6)

    portrait = Image.new("RGB", (70, 40), (30, 60, 90))
    draw = ImageDraw.Draw(portrait)
    draw.rectangle((5, 5, 40, 30), fill=(220, 40, 40))
    draw.ellipse((30, 8, 65, 36), fill=(240, 220, 80))
    left = to_gray(prepare_array(portrait, 32))
    right = to_gray(prepare_array(portrait, 32))
    assert zncc(left, right) > 0.999

    other = np.zeros_like(left)
    other[::2, :] = 255
    assert zncc(left, left) > zncc(left, other)
    print("dip self-check passed")
