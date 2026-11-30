"""Reproducible CPU property tests for TorchVision v2 horizontal flips."""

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


@dataclass(frozen=True)
class Case:
    name: str
    height: int
    width: int
    boxes: tuple[tuple[int, int, int, int], ...]
    phase: int = 0


EDGE_CASES = (
    Case('edge:single-pixel-canvas', 1, 1, ((0, 0, 1, 1),)),
    Case('edge:single-row', 1, 6, ((0, 0, 1, 1), (4, 0, 6, 1))),
    Case('edge:single-column', 5, 1, ((0, 1, 1, 5),)),
    Case('edge:odd-left-corner', 3, 7, ((0, 0, 1, 1),)),
    Case('edge:even-right-corner', 3, 8, ((7, 2, 8, 3),)),
    Case('edge:full-canvas', 4, 9, ((0, 0, 9, 4),)),
    Case('edge:empty-target', 4, 7, ()),
    Case('edge:adjacent-boxes', 2, 5, ((0, 0, 2, 2), (2, 0, 5, 2))),
    Case('edge:overlapping-boxes', 7, 10, ((1, 1, 7, 6), (6, 2, 10, 7))),
)


def random_cases(seed, count):
    rng = random.Random(seed)
    for index in range(count):
        height, width = rng.randint(1, 24), rng.randint(1, 32)
        boxes = []
        for _ in range(rng.randint(0, 5)):
            x0, x1 = sorted(rng.sample(range(width + 1), 2))
            y0, y1 = sorted(rng.sample(range(height + 1), 2))
            boxes.append((x0, y0, x1, y1))
        yield Case(f'{seed}:{index}', height, width, tuple(boxes), rng.randrange(256))


def masks_for(boxes, height, width):
    masks = torch.zeros((len(boxes), height, width), dtype=torch.uint8)
    for index, (x0, y0, x1, y1) in enumerate(boxes):
        masks[index, y0:y1, x0:x1] = 1
    return masks


def check(output, image, boxes, masks, canvas, stage):
    if not isinstance(output[0], tv_tensors.Image):
        raise AssertionError(f'{stage}: Image type changed')
    out_boxes, out_masks = output[1]['boxes'], output[1]['masks']
    if not isinstance(out_boxes, tv_tensors.BoundingBoxes) or not isinstance(out_masks, tv_tensors.Mask):
        raise AssertionError(f'{stage}: target types changed')
    if out_boxes.format != tv_tensors.BoundingBoxFormat.XYXY or out_boxes.canvas_size != canvas:
        raise AssertionError(f'{stage}: bounding box metadata changed')
    for name, actual, expected in (
        ('image', output[0], image), ('boxes', out_boxes, boxes), ('masks', out_masks, masks),
    ):
        torch.testing.assert_close(actual.as_subclass(torch.Tensor), expected, rtol=0, atol=0,
                                   msg=lambda message: f'{stage} {name}: {message}')


def exercise(case, flip):
    height, width = case.height, case.width
    canvas = (height, width)
    image = ((torch.arange(3 * height * width).reshape(3, height, width) * 37 + case.phase) % 256).to(torch.uint8)
    boxes = torch.tensor(case.boxes, dtype=torch.int64).reshape(-1, 4)
    masks = masks_for(case.boxes, height, width)
    sample = (tv_tensors.Image(image.clone()), {
        'boxes': tv_tensors.BoundingBoxes(boxes.clone(), format='XYXY', canvas_size=canvas),
        'masks': tv_tensors.Mask(masks.clone()),
    })
    mirror = tuple((width - x1, y0, width - x0, y1) for x0, y0, x1, y1 in case.boxes)
    expected_image = image.index_select(-1, torch.arange(width - 1, -1, -1))
    expected_boxes = torch.tensor(mirror, dtype=torch.int64).reshape(-1, 4)
    expected_masks = masks_for(mirror, height, width)

    once = flip(sample)
    check(once, expected_image, expected_boxes, expected_masks, canvas, 'single flip')
    check(flip(once), image, boxes, masks, canvas, 'double flip')
    check(sample, image, boxes, masks, canvas, 'original input')


def count_coverage(cases):
    counts = Counter()
    for case in cases:
        h, w = case.height, case.width
        boxes = case.boxes
        counts['odd_width' if w % 2 else 'even_width'] += 1
        counts['non_square'] += h != w
        counts['single_row'] += h == 1
        counts['single_column'] += w == 1
        counts['empty_target'] += not boxes
        counts['multiple_boxes'] += len(boxes) > 1
        counts['has_edge_box'] += any(x0 == 0 or y0 == 0 or x1 == w or y1 == h for x0, y0, x1, y1 in boxes)
        counts['has_single_pixel_box'] += any(x1 - x0 == y1 - y0 == 1 for x0, y0, x1, y1 in boxes)
    return dict(sorted(counts.items()))


def run(cases, seeds, count):
    report = {
        'python': platform.python_version(), 'torch': str(torch.__version__),
        'torchvision': str(torchvision.__version__), 'device': 'cpu',
        'transform': 'v2.RandomHorizontalFlip(p=1)', 'seeds': seeds, 'random_per_seed': count,
        'selected': len(cases), 'executed': 0, 'passed': 0, 'failure': None,
        'properties': ['single_flip_mirror', 'double_flip_identity', 'input_unchanged'],
        'case_set_sha256': sha256(json.dumps([asdict(case) for case in cases], sort_keys=True).encode()).hexdigest(),
    }
    exercised = []
    flip = v2.RandomHorizontalFlip(p=1.0)
    with torch.inference_mode():
        for case in cases:
            exercised.append(case)
            report['executed'] += 1
            try:
                exercise(case, flip)
            except Exception as exc:
                report['failure'] = {'case': asdict(case), 'type': type(exc).__name__, 'message': str(exc)}
                break
            report['passed'] += 1
    report['directed_executed'] = sum(case.name.startswith('edge:') for case in exercised)
    report['generated_executed'] = report['executed'] - report['directed_executed']
    report['coverage'] = count_coverage(exercised)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, action='append', help='default: 42, 123, 2026')
    parser.add_argument('--random-per-seed', type=int, default=96)
    parser.add_argument('--case', help='replay a single case, for example 42:3 or edge:single-row')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    seeds = args.seed or [42, 123, 2026]
    if args.random_per_seed < 0 or len(seeds) != len(set(seeds)):
        parser.error('provide a nonnegative sample count and distinct seeds')
    cases = [*EDGE_CASES]
    for seed in seeds:
        cases.extend(random_cases(seed, args.random_per_seed))
    if args.case:
        cases = [case for case in cases if case.name == args.case]
        if not cases:
            parser.error('case not found with the selected seeds and sample count')
    result = run(cases, seeds, args.random_per_seed)
    encoded = json.dumps(result, indent=2, ensure_ascii=False) + '\n'
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(encoded, encoding='utf-8')
    else:
        print(encoded, end='')
    return 1 if result['failure'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
