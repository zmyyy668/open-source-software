"""Check synchronized TorchVision v2 flips, center crops, and resizes on CPU."""

import argparse
from collections import Counter
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path
import platform
import random

import torch
import torchvision
from torchvision import tv_tensors
from torchvision.transforms import v2

from fuzz_horizontal_flip import masks_for


@dataclass(frozen=True)
class Case:
    name: str
    canvas: tuple[int, int]
    crop: tuple[int, int]
    size: tuple[int, int]
    boxes: tuple[tuple[int, int, int, int], ...]


DIRECTED_CASES = (
    Case('clipped-and-removed', (8, 10), (4, 6), (8, 9),
         ((0, 1, 4, 5), (0, 0, 1, 1), (3, 3, 6, 6))),
    Case('empty-target', (7, 9), (4, 6), (3, 8), ()),
    Case('overlapping-instances', (9, 11), (6, 8), (5, 13),
         ((0, 1, 7, 8), (3, 2, 10, 9))),
    Case('full-canvas-box', (4, 6), (4, 6), (8, 12),
         ((0, 0, 6, 4), (4, 1, 6, 4))),
    Case('single-pixel-canvas', (1, 1), (1, 1), (3, 5), ((0, 0, 1, 1),)),
    Case('downsample-drops-mask-pixel', (6, 8), (6, 8), (2, 3), ((7, 0, 8, 1),)),
    Case('single-pixel-output', (7, 10), (3, 4), (1, 1), ((2, 2, 8, 5),)),
)
SEEDS = (42, 2026)
CASES_PER_SEED = 64
BOX_ATOL = 1e-5


def generated_cases(seed):
    rng = random.Random(seed)
    for index in range(CASES_PER_SEED):
        height, width = rng.randint(1, 16), rng.randint(1, 20)
        crop = (rng.randint(1, height), rng.randint(1, width))
        size = (rng.randint(1, 20), rng.randint(1, 24))
        boxes = []
        for _ in range(rng.randint(0, 4)):
            x0, x1 = sorted(rng.sample(range(width + 1), 2))
            y0, y1 = sorted(rng.sample(range(height + 1), 2))
            boxes.append((x0, y0, x1, y1))
        yield Case(f'{seed}:{index}', (height, width), crop, size, tuple(boxes))


def pipeline(case):
    return v2.Compose([
        v2.RandomHorizontalFlip(p=1.0),
        v2.CenterCrop(case.crop),
        v2.Resize(case.size, interpolation=v2.InterpolationMode.NEAREST_EXACT),
    ])


def reference(case, image, masks):
    # Invert the resize, crop and flip to address the original pixel grid.
    height, width = case.canvas
    crop_h, crop_w = case.crop
    out_h, out_w = case.size
    top, left = round((height - crop_h) / 2), round((width - crop_w) / 2)
    rows = top + (2 * torch.arange(out_h) + 1) * crop_h // (2 * out_h)
    cols = width - 1 - (left + (2 * torch.arange(out_w) + 1) * crop_w // (2 * out_w))
    expected_image = image[:, rows[:, None], cols]
    expected_masks = masks[:, rows[:, None], cols]

    # XYXY boxes use continuous edges. Pixel-center rounding only applies to rasters.
    boxes = []
    coverage = set()
    if not case.boxes:
        coverage.add('empty_target')
    if len(case.boxes) > 1:
        coverage.add('multiple_instances')
    for index, (x0, y0, x1, y1) in enumerate(case.boxes):
        translated = (width - x1 - left, y0 - top, width - x0 - left, y1 - top)
        clipped = tuple(
            min(max(edge, 0), limit)
            for edge, limit in zip(translated, (crop_w, crop_h, crop_w, crop_h))
        )
        x0, y0, x1, y1 = clipped
        if x0 == x1 or y0 == y1:
            coverage.add('box_degenerate_after_crop')
        else:
            if clipped != translated:
                coverage.add('box_partially_clipped')
            if not expected_masks[index].any():
                coverage.add('nondegenerate_box_with_empty_mask')
        boxes.append((x0 * out_w / crop_w, y0 * out_h / crop_h,
                      x1 * out_w / crop_w, y1 * out_h / crop_h))
    expected_boxes = torch.tensor(boxes, dtype=torch.float32).reshape(-1, 4)
    return expected_image, expected_boxes, expected_masks, coverage


def exercise(case, transform=None):
    height, width = case.canvas
    masks = masks_for(case.boxes, height, width)
    pattern = torch.arange(2 * height * width).reshape(2, height, width)
    image = torch.cat((masks.any(dim=0, keepdim=True).to(torch.uint8) * 255,
                       ((pattern * 37 + 11) % 256).to(torch.uint8)))
    boxes = torch.tensor(case.boxes, dtype=torch.float32).reshape(-1, 4)
    sample = (tv_tensors.Image(image.clone()), {
        'boxes': tv_tensors.BoundingBoxes(boxes.clone(), format='XYXY', canvas_size=case.canvas,
                                         clamping_mode='hard'),
        'masks': tv_tensors.Mask(masks.clone()),
    })
    expected_image, expected_boxes, expected_masks, coverage = reference(case, image, masks)
    apply = pipeline(case) if transform is None else transform
    output_image, target = apply(sample)
    output_boxes, output_masks = target['boxes'], target['masks']

    if not isinstance(output_image, tv_tensors.Image) or not isinstance(output_masks, tv_tensors.Mask):
        raise AssertionError('image or mask tensor type changed')
    if not isinstance(output_boxes, tv_tensors.BoundingBoxes):
        raise AssertionError('bounding box tensor type changed')
    if output_boxes.canvas_size != case.size or output_boxes.format != tv_tensors.BoundingBoxFormat.XYXY:
        raise AssertionError('bounding box metadata does not match the resized canvas')
    torch.testing.assert_close(output_image.as_subclass(torch.Tensor), expected_image,
                               rtol=0, atol=0,
                               msg=lambda details: f'image differs from the pixel-center reference: {details}')
    torch.testing.assert_close(output_boxes.as_subclass(torch.Tensor), expected_boxes,
                               rtol=0, atol=BOX_ATOL,
                               msg=lambda details: f'boxes differ from the edge-coordinate reference: {details}')
    torch.testing.assert_close(output_masks.as_subclass(torch.Tensor), expected_masks,
                               rtol=0, atol=0,
                               msg=lambda details: f'masks differ from the pixel-center reference: {details}')
    mask_union = output_masks.any(dim=0).to(torch.uint8) * 255
    torch.testing.assert_close(output_image[0], mask_union, rtol=0, atol=0,
                               msg='image foreground differs from the union of instance masks')
    return coverage


def run():
    cases = list(DIRECTED_CASES)
    for seed in SEEDS:
        cases.extend(generated_cases(seed))
    coverage = Counter()
    passed = 0
    failure = None
    with torch.inference_mode():
        for case in cases:
            try:
                coverage.update(exercise(case))
            except (AssertionError, RuntimeError) as error:
                failure = {'case': asdict(case), 'type': type(error).__name__, 'message': str(error)}
                break
            passed += 1

    return {
        'python': platform.python_version(),
        'torch': str(torch.__version__),
        'torchvision': str(torchvision.__version__),
        'device': 'cpu',
        'pipeline': ['RandomHorizontalFlip(p=1)', 'CenterCrop', 'Resize(NEAREST_EXACT)'],
        'cases': len(cases),
        'executed': passed + int(failure is not None),
        'passed': passed,
        'directed_cases': [case.name for case in DIRECTED_CASES],
        'seeds': list(SEEDS),
        'cases_per_seed': CASES_PER_SEED,
        'coverage_among_passed_cases': dict(sorted(coverage.items())),
        'box_atol': BOX_ATOL,
        'case_set_sha256': sha256(json.dumps([asdict(case) for case in cases], sort_keys=True).encode()).hexdigest(),
        'failure': failure,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    report = run()
    result = json.dumps(report, indent=2, ensure_ascii=False) + '\n'
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result, encoding='utf-8', newline='\n')
    else:
        print(result, end='')
    return 1 if report['failure'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
