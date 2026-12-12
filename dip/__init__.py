"""Digital image processing for the face archive.

This package does not know about logins, the database, or web pages.
The scan steps are:

1. Center-crop the portrait to a square and resize it.
2. Smooth it with a mean filter, a Gaussian filter, or the mean filter
   followed by the Gaussian filter.
3. Turn the smoothed portrait into grayscale.
4. Score it with zero-mean normalized cross-correlation (ZNCC).

Mean and Gaussian kernels are symmetric, so convolution and correlation
with these kernels are the same operation.
"""

from dip.check import self_check
from dip.filters import apply_kernel_rgb, convolve2d, gaussian_kernel, mean_kernel
from dip.pipeline import DISPLAY_SIZE, MATCH_SIZE, apply_mode, kernels_for
from dip.prepare import RESAMPLE, center_square, prepare_array
from dip.similarity import absolute_difference, gray_to_rgb, to_gray, zncc

__all__ = [
    "DISPLAY_SIZE",
    "MATCH_SIZE",
    "RESAMPLE",
    "absolute_difference",
    "apply_kernel_rgb",
    "apply_mode",
    "center_square",
    "convolve2d",
    "gaussian_kernel",
    "gray_to_rgb",
    "kernels_for",
    "mean_kernel",
    "prepare_array",
    "self_check",
    "to_gray",
    "zncc",
]
