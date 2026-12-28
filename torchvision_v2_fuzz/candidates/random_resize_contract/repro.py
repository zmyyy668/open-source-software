"""Standalone reproducer for the documented RandomResize size contract.

Run with the pinned v0.29.1 environment or any environment exposing the same
torchvision API. No project code, Hypothesis, or network access is required.
"""

from __future__ import annotations

import traceback

import torch
import torchvision
from torchvision.transforms import v2


def main() -> int:
    print(f"python: {__import__('sys').version.split()[0]}")
    print(f"torch: {torch.__version__}")
    print(f"torchvision: {torchvision.__version__}")
    image = torch.arange(2, dtype=torch.float32).reshape(1, 1, 2)

    failures = 0
    print("\nCase 1: documented square output")
    try:
        torch.manual_seed(0)
        out = v2.RandomResize(2, 3, interpolation="nearest", antialias=None)(image)
        print(f"input shape: {tuple(image.shape)}")
        print(f"output shape: {tuple(out.shape)}")
        # The docstring says size = uniform_sample(min_size, max_size),
        # output_width = size, and output_height = size.  With [2, 3), the
        # selected integer can only be 2, so the expected shape is (1, 2, 2).
        assert tuple(out.shape) == (1, 2, 2), f"expected (1, 2, 2), got {tuple(out.shape)}"
    except AssertionError:
        failures += 1
        traceback.print_exc()

    print("\nCase 2: min_size == max_size is a valid closed interval")
    try:
        torch.manual_seed(0)
        out = v2.RandomResize(3, 3, interpolation="nearest", antialias=None)(image)
        print(f"output shape: {tuple(out.shape)}")
        assert tuple(out.shape) == (1, 3, 3), f"expected (1, 3, 3), got {tuple(out.shape)}"
    except Exception:
        failures += 1
        traceback.print_exc()

    print(f"\nfailures: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
