"""Measure the effect of the Resize antialias setting on a CPU tensor."""

import argparse
import inspect
import json
import platform
import warnings
from pathlib import Path

import torch
import torchvision
from torchvision.transforms import InterpolationMode, v2


def run():
    rows = torch.arange(11, device='cpu')[:, None]
    columns = torch.arange(13, device='cpu')[None, :]
    image = ((rows + columns) % 2).to(torch.float32).unsqueeze(0)
    settings = {'size': (4, 5), 'interpolation': InterpolationMode.BILINEAR}
    with torch.inference_mode(), warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter('always')
        default = v2.Resize(**settings)(image)
        disabled = v2.Resize(**settings, antialias=False)(image)
        enabled = v2.Resize(**settings, antialias=True)(image)
        legacy_none = v2.Resize(**settings, antialias=None)(image)
    difference = (enabled - disabled).abs()
    if not difference.count_nonzero().item():
        raise RuntimeError('input failed to distinguish the two explicit antialias settings')
    return {
        'python': platform.python_version(),
        'torch': torch.__version__,
        'torchvision': torchvision.__version__,
        'device': str(image.device),
        'input': {'pattern': 'alternating 0 and 1 checkerboard', 'shape': list(image.shape),
                  'dtype': str(image.dtype)},
        'output_shape': list(enabled.shape),
        'interpolation': 'bilinear',
        'signature_default': repr(inspect.signature(v2.Resize).parameters['antialias'].default),
        'same_as_explicit_true': torch.equal(default, enabled),
        'same_as_explicit_false': torch.equal(default, disabled),
        'none_same_as_explicit_false': torch.equal(legacy_none, disabled),
        'changed_pixels_true_vs_false': difference.count_nonzero().item(),
        'total_pixels': difference.numel(),
        'max_absolute_difference': difference.max().item(),
        'mean_absolute_difference': difference.mean().item(),
        'explicit_true': enabled[0].tolist(),
        'explicit_false': disabled[0].tolist(),
        'warnings': [str(item.message) for item in captured],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = json.dumps(run(), indent=2) + '\n'
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result, encoding='utf-8')
    else:
        print(result, end='')


if __name__ == '__main__':
    main()
