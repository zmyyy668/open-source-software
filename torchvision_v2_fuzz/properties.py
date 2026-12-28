"""Hypothesis properties and independent oracles for the fixed v0.29.1 scope."""

from __future__ import annotations

from dataclasses import dataclass
import random
import warnings
from typing import Any, Callable

from hypothesis import strategies as st
from hypothesis.strategies import SearchStrategy
import numpy as np
from PIL import Image
import torch
import torch.nn.functional as F
from torchvision import tv_tensors
from torchvision.transforms import AutoAugmentPolicy, v2


@dataclass(frozen=True)
class Property:
    id: str
    transform: str
    group: str
    boundary: bool
    strategy: SearchStrategy
    check: Callable[..., None]
    description: str
    oracle: str
    directed: tuple[tuple[Any, ...], ...] = ()


def _reset(seed: int = 0) -> None:
    torch.manual_seed(seed)
    random.seed(seed)


def _image(h: int, w: int, c: int = 3, dtype: torch.dtype = torch.float32) -> torch.Tensor:
    values = torch.arange(c * h * w, dtype=torch.int64).reshape(c, h, w)
    if dtype == torch.uint8:
        return (values * 37 % 256).to(dtype)
    return (values.remainder(256).to(torch.float32) / 255.0).to(dtype)


def _sequence_image(h: int, w: int, c: int = 3) -> torch.Tensor:
    return torch.arange(c * h * w, dtype=torch.float32).reshape(c, h, w)


def _pil(h: int, w: int, mode: str = "RGB") -> Image.Image:
    channels = 3 if mode == "RGB" else 1
    array = (np.arange(h * w * channels, dtype=np.uint32) * 37 % 256).astype("uint8")
    array = array.reshape(h, w, channels) if mode == "RGB" else array.reshape(h, w)
    return Image.fromarray(array, mode=mode)


def _assert_close(actual: torch.Tensor, expected: torch.Tensor, atol: float = 0.0, rtol: float = 0.0) -> None:
    torch.testing.assert_close(actual, expected, atol=atol, rtol=rtol)


def _assert_image(actual: torch.Tensor, expected: torch.Tensor) -> None:
    assert actual.shape == expected.shape, (actual.shape, expected.shape)
    assert actual.dtype == expected.dtype, (actual.dtype, expected.dtype)
    assert torch.equal(actual, expected), "pixel values differ from the independent oracle"


# ---------------------------------------------------------------------------
# Geometry (18 public concrete transforms)
# ---------------------------------------------------------------------------

_center_case = st.tuples(
    st.integers(2, 9), st.integers(2, 9), st.integers(1, 9), st.integers(1, 9)
).filter(lambda v: v[2] <= v[0] and v[3] <= v[1])


def _check_center(v: tuple[int, ...]) -> None:
    h, w, ch, cw = v
    image = _sequence_image(h, w)
    expected = image[:, int(round((h - ch) / 2.0)):int(round((h - ch) / 2.0)) + ch,
                     int(round((w - cw) / 2.0)):int(round((w - cw) / 2.0)) + cw]
    _assert_image(v2.CenterCrop((ch, cw))(image), expected)


def _check_elastic(v: tuple[int, int, int]) -> None:
    h, w, seed = v
    _reset(seed)
    image = _sequence_image(h, w)
    out = v2.ElasticTransform(alpha=0.0, sigma=5.0, interpolation="nearest")(image)
    _assert_image(out, image)


_crop_case = st.tuples(
    st.integers(2, 9), st.integers(2, 9), st.integers(1, 9), st.integers(1, 9)
).filter(lambda v: v[2] <= v[0] and v[3] <= v[1])


def _check_five_crop(v: tuple[int, ...]) -> None:
    h, w, ch, cw = v
    image = _sequence_image(h, w)
    top, left = int(round((h - ch) / 2.0)), int(round((w - cw) / 2.0))
    expected = (
        image[:, :ch, :cw], image[:, :ch, w - cw:], image[:, h - ch:, :cw],
        image[:, h - ch:, w - cw:], image[:, top:top + ch, left:left + cw],
    )
    out = v2.FiveCrop((ch, cw))(image)
    assert len(out) == 5
    for index, (actual, target) in enumerate(zip(out, expected)):
        _assert_image(actual, target)


_pad_case = st.tuples(*([st.integers(1, 8)] * 2 + [st.integers(0, 3)] * 4 + [st.integers(-2, 3)]))


def _check_pad(v: tuple[int, ...]) -> None:
    h, w, pl, pt, pr, pb, fill = v
    image = _sequence_image(h, w)
    out = v2.Pad((pl, pt, pr, pb), fill=fill)(image)
    expected = torch.full((3, h + pt + pb, w + pl + pr), float(fill), dtype=image.dtype)
    expected[:, pt:pt + h, pl:pl + w] = image
    _assert_image(out, expected)


_pad_boundary_case = st.tuples(*([st.integers(3, 10)] * 2 + [st.integers(-2, 3)] * 4 + [st.integers(-2, 3)])).filter(
    lambda v: v[0] + v[3] + v[5] >= 1 and v[1] + v[2] + v[4] >= 1
)


def _check_pad_boundary(v: tuple[int, ...]) -> None:
    h, w, pl, pt, pr, pb, fill = v
    image = _sequence_image(h, w)
    out = v2.Pad((pl, pt, pr, pb), fill=fill)(image)
    expected = F.pad(image, (pl, pr, pt, pb), mode="constant", value=float(fill))
    _assert_image(out, expected)


_affine_case = st.tuples(st.integers(1, 9), st.integers(1, 9), st.integers(0, 1), st.integers(0, 10_000))


def _check_affine(v: tuple[int, ...]) -> None:
    h, w, c, seed = v
    _reset(seed)
    image = _sequence_image(h, w, 1 if c == 0 else 3)
    out = v2.RandomAffine(degrees=0.0, interpolation="nearest")(image)
    _assert_image(out, image)


_random_crop_case = st.tuples(
    st.integers(2, 9), st.integers(2, 9), st.integers(1, 9), st.integers(1, 9), st.integers(0, 10_000)
).filter(lambda v: v[2] <= v[0] and v[3] <= v[1])


def _check_random_crop(v: tuple[int, ...]) -> None:
    h, w, ch, cw, seed = v
    _reset(seed)
    image = _sequence_image(h, w)
    out = v2.RandomCrop((ch, cw))(image)
    assert tuple(out.shape) == (3, ch, cw), (out.shape, (3, ch, cw))
    matches = [
        torch.equal(out, image[:, top:top + ch, left:left + cw])
        for top in range(h - ch + 1) for left in range(w - cw + 1)
    ]
    assert any(matches), "output is not any contiguous valid crop of the input"


@st.composite
def _flip_box_case(draw: Any) -> tuple[int, ...]:
    h, w = draw(st.integers(1, 10)), draw(st.integers(1, 10))
    x0 = draw(st.integers(0, w - 1))
    x1 = draw(st.integers(x0 + 1, w))
    y0 = draw(st.integers(0, h - 1))
    y1 = draw(st.integers(y0 + 1, h))
    return h, w, x0, y0, x1, y1


def _flip_sample(h: int, w: int, raw_boxes: list[list[float]]) -> tuple[Any, ...]:
    boxes = tv_tensors.BoundingBoxes(torch.tensor(raw_boxes, dtype=torch.float32), format="XYXY", canvas_size=(h, w))
    masks = torch.zeros((len(raw_boxes), h, w), dtype=torch.uint8)
    for index, (x0, y0, x1, y1) in enumerate(raw_boxes):
        masks[index, int(y0):int(y1), int(x0):int(x1)] = 1
    mask_tensor = tv_tensors.Mask(masks)
    points = torch.tensor([[raw_boxes[0][0], raw_boxes[0][1]], [raw_boxes[0][2] - 1, raw_boxes[0][3] - 1]], dtype=torch.float32)
    keypoints = tv_tensors.KeyPoints(points, canvas_size=(h, w))
    image = tv_tensors.Image(_image(h, w))
    return image, boxes, mask_tensor, keypoints


def _check_flip(v: tuple[int, ...], horizontal: bool) -> None:
    h, w, x0, y0, x1, y1 = v
    image, boxes, masks, keypoints = _flip_sample(h, w, [[float(x0), float(y0), float(x1), float(y1)]])
    snapshot = (image.clone(), boxes.clone(), masks.clone(), keypoints.clone())
    transform = v2.RandomHorizontalFlip(p=1.0) if horizontal else v2.RandomVerticalFlip(p=1.0)
    out_image, out_boxes, out_masks, out_keypoints = transform(image, boxes, masks, keypoints)
    if horizontal:
        expected_image = torch.flip(image, dims=(-1,))
        mapped = [w - x1, y0, w - x0, y1]
        expected_points = torch.tensor([[w - 1 - float(x0), float(y0)], [w - 1 - (float(x1) - 1), float(y1) - 1]])
    else:
        expected_image = torch.flip(image, dims=(-2,))
        mapped = [x0, h - y1, x1, h - y0]
        expected_points = torch.tensor([[float(x0), h - 1 - float(y0)], [float(x1) - 1, h - 1 - (float(y1) - 1)]])
    _assert_image(out_image, expected_image)
    assert isinstance(out_boxes, tv_tensors.BoundingBoxes) and isinstance(out_masks, tv_tensors.Mask)
    assert isinstance(out_keypoints, tv_tensors.KeyPoints)
    assert out_boxes.format.name == "XYXY" and out_boxes.canvas_size == (h, w)
    assert out_keypoints.canvas_size == (h, w)
    _assert_image(out_masks.as_subclass(torch.Tensor), torch.flip(masks.as_subclass(torch.Tensor), dims=(-2 if not horizontal else -1,)))
    _assert_close(out_boxes.as_subclass(torch.Tensor), torch.tensor([mapped], dtype=torch.float32))
    _assert_close(out_keypoints.as_subclass(torch.Tensor), expected_points)
    again = transform(out_image, out_boxes, out_masks, out_keypoints)
    _assert_image(again[0], snapshot[0].as_subclass(torch.Tensor))
    _assert_close(again[1].as_subclass(torch.Tensor), snapshot[1].as_subclass(torch.Tensor))
    _assert_image(again[2].as_subclass(torch.Tensor), snapshot[2].as_subclass(torch.Tensor))
    _assert_close(again[3].as_subclass(torch.Tensor), snapshot[3].as_subclass(torch.Tensor))
    for before, after in zip(snapshot, (image, boxes, masks, keypoints)):
        assert torch.equal(before.as_subclass(torch.Tensor), after.as_subclass(torch.Tensor)), "input was mutated"


_flip_boundary_case = st.tuples(st.integers(2, 12), st.integers(2, 12), st.integers(0, 3), st.integers(0, 10_000))


def _check_flip_boundary(v: tuple[int, ...], horizontal: bool) -> None:
    h, w, variant, _seed = v
    if variant == 0:
        raw = [[0.0, 0.0, float(w), float(h)]]
    elif variant == 1:
        raw = [[0.0, 0.0, 1.0, 1.0], [float(w - 1), float(h - 1), float(w), float(h)]]
    elif variant == 2:
        raw = [[0.0, 0.0, float(w), 1.0], [0.0, float(h - 1), float(w), float(h)]]
    else:
        raw = [[0.0, 0.0, float(w) / 2, float(h) / 2], [float(w) / 2, 0.0, float(w), float(h) / 2], [0.0, float(h) / 2, float(w), float(h)]]
    image, boxes, masks, keypoints = _flip_sample(h, w, raw)
    transform = v2.RandomHorizontalFlip(p=1.0) if horizontal else v2.RandomVerticalFlip(p=1.0)
    out_image, out_boxes, out_masks, out_keypoints = transform(image, boxes, masks, keypoints)
    if horizontal:
        expected_image = torch.flip(image, dims=(-1,))
        expected = [[w - x1, y0, w - x0, y1] for x0, y0, x1, y1 in raw]
        mask_dim, points = -1, [[w - 1 - x, y] for x, y in keypoints.tolist()]
    else:
        expected_image = torch.flip(image, dims=(-2,))
        expected = [[x0, h - y1, x1, h - y0] for x0, y0, x1, y1 in raw]
        mask_dim, points = -2, [[x, h - 1 - y] for x, y in keypoints.tolist()]
    _assert_image(out_image, expected_image)
    _assert_image(out_masks.as_subclass(torch.Tensor), torch.flip(masks.as_subclass(torch.Tensor), dims=(mask_dim,)))
    _assert_close(out_boxes.as_subclass(torch.Tensor), torch.tensor(expected, dtype=torch.float32))
    _assert_close(out_keypoints.as_subclass(torch.Tensor), torch.tensor(points, dtype=torch.float32))
    assert out_boxes.canvas_size == (h, w) and out_keypoints.canvas_size == (h, w)


def _check_hflip(v: tuple[int, ...]) -> None:
    _check_flip(v, True)


def _check_vflip(v: tuple[int, ...]) -> None:
    _check_flip(v, False)


def _check_hflip_boundary(v: tuple[int, ...]) -> None:
    _check_flip_boundary(v, True)


def _check_vflip_boundary(v: tuple[int, ...]) -> None:
    _check_flip_boundary(v, False)


_iou_case = st.tuples(st.integers(8, 16), st.integers(8, 16), st.integers(0, 2), st.integers(0, 20_000))


def _check_iou_crop(v: tuple[int, ...]) -> None:
    h, w, variant, seed = v
    _reset(seed)
    image = tv_tensors.Image(_image(h, w, dtype=torch.uint8))
    if variant == 0:
        boxes = [[w * 0.2, h * 0.2, w * 0.8, h * 0.8], [0.0, 0.0, max(2.0, w * 0.25), max(2.0, h * 0.25)]]
    elif variant == 1:
        boxes = [[0.0, 0.0, w / 2, h / 2], [w / 2, h / 2, float(w), float(h)]]
    else:
        boxes = [[1.0, 1.0, w - 1.0, h - 1.0], [0.0, h - 2.0, 2.0, h - 0.5], [w - 2.0, 0.5, float(w), 2.0]]
    bbox = tv_tensors.BoundingBoxes(torch.tensor(boxes, dtype=torch.float32), format="XYXY", canvas_size=(h, w))
    labels = torch.arange(1, len(boxes) + 1, dtype=torch.int64)
    out_image, out_boxes, out_labels = v2.RandomIoUCrop(trials=40)(image, bbox, labels)
    out_boxes, out_labels = v2.SanitizeBoundingBoxes()(out_boxes, out_labels)
    assert isinstance(out_boxes, tv_tensors.BoundingBoxes)
    oh, ow = out_image.shape[-2:]
    assert 1 <= oh <= h and 1 <= ow <= w
    assert out_boxes.canvas_size == (oh, ow), (out_boxes.canvas_size, (oh, ow))
    assert out_boxes.format.name == "XYXY"
    assert len(out_boxes) == len(out_labels) and len(out_boxes) >= 1
    values = out_boxes.as_subclass(torch.Tensor)
    assert bool((values[:, 0] >= 0).all() and (values[:, 1] >= 0).all()), values
    assert bool((values[:, 2] <= ow + 1e-4).all() and (values[:, 3] <= oh + 1e-4).all()), values
    assert bool((values[:, 2] > values[:, 0]).all() and (values[:, 3] > values[:, 1]).all()), values


def _check_iou_crop_boundary(v: tuple[int, ...]) -> None:
    _check_iou_crop(v)


_perspective_case = st.tuples(st.integers(2, 8), st.integers(2, 8), st.integers(0, 20_000))


def _check_perspective(v: tuple[int, ...]) -> None:
    h, w, seed = v
    _reset(seed)
    image = _sequence_image(h, w)
    out = v2.RandomPerspective(distortion_scale=0.0, p=1.0, interpolation="nearest")(image)
    _assert_image(out, image)


_random_resize_case = st.tuples(st.integers(1, 8), st.integers(1, 8), st.integers(2, 8), st.integers(3, 10)).filter(
    lambda v: v[2] < v[3]
)


def _check_random_resize(v: tuple[int, ...]) -> None:
    h, w, lo, hi = v
    _reset(lo * 31 + hi)
    out = v2.RandomResize(lo, hi, interpolation="nearest", antialias=None)(_sequence_image(h, w))
    assert tuple(out.shape)[1:] == (out.shape[-1], out.shape[-1])
    side = out.shape[-1]
    assert lo <= side <= hi, (lo, side, hi)
    assert out.dtype == torch.float32


def _check_random_resize_equal(v: tuple[int, int, int, int]) -> None:
    h, w, side, seed = v
    _reset(seed)
    out = v2.RandomResize(side, side, interpolation="nearest", antialias=None)(_sequence_image(h, w))
    assert tuple(out.shape) == (3, side, side), (out.shape, (3, side, side))


_rrc_case = st.tuples(st.integers(1, 10), st.integers(1, 10), st.integers(0, 20_000))


def _check_resized_crop(v: tuple[int, ...]) -> None:
    h, w, seed = v
    _reset(seed)
    image = _sequence_image(h, w)
    out = v2.RandomResizedCrop((h, w), scale=(1.0, 1.0), ratio=(w / h, w / h), interpolation="nearest", antialias=None)(image)
    _assert_image(out, image)


_rotation_case = st.tuples(st.integers(1, 9), st.integers(1, 9), st.integers(0, 20_000))


def _check_rotation(v: tuple[int, ...]) -> None:
    h, w, seed = v
    _reset(seed)
    image = _sequence_image(h, w)
    out = v2.RandomRotation(0.0, interpolation="nearest", expand=False)(image)
    _assert_image(out, image)


_shortest_case = st.tuples(st.integers(1, 9), st.integers(1, 9), st.integers(1, 10))


def _check_shortest(v: tuple[int, int, int]) -> None:
    h, w, n = v
    _reset(w * 101 + h * 7 + n)
    out = v2.RandomShortestSize([n], interpolation="nearest", antialias=None)(_sequence_image(h, w))
    ratio = n / min(h, w)
    expected_hw = (int(h * ratio), int(w * ratio))
    assert tuple(out.shape) == (3, *expected_hw), (out.shape, (3, *expected_hw))


_zoom_case = st.tuples(st.integers(1, 8), st.integers(1, 8), st.integers(1, 3), st.integers(0, 20_000))


def _check_zoom_out(v: tuple[int, ...]) -> None:
    h, w, side, seed = v
    _reset(seed)
    image = _sequence_image(h, w)
    out = v2.RandomZoomOut(side_range=(float(side), float(side)), p=1.0)(image)
    assert tuple(out.shape) == (3, h * side, w * side), (out.shape, (3, h * side, w * side))
    assert out.dtype == image.dtype
    assert torch.isfinite(out).all()


_resize_case = st.tuples(st.integers(1, 8), st.integers(1, 8), st.integers(1, 9), st.integers(1, 9), st.integers(1, 3))


def _check_resize(v: tuple[int, ...]) -> None:
    h, w, oh, ow, c = v
    image = _sequence_image(h, w, c)
    out = v2.Resize((oh, ow), interpolation="nearest", antialias=None)(image)
    expected = F.interpolate(image.unsqueeze(0), size=(oh, ow), mode="nearest").squeeze(0)
    _assert_image(out, expected)


_resize_boundary_case = st.tuples(st.integers(1, 12), st.integers(1, 12), st.integers(1, 14), st.integers(1, 14), st.integers(1, 3), st.integers(0, 1))


def _check_resize_boundary(v: tuple[int, ...]) -> None:
    h, w, oh, ow, c, use_uint8 = v
    image = _image(h, w, c, dtype=torch.uint8 if use_uint8 else torch.float32)
    out = v2.Resize((oh, ow), interpolation="nearest", antialias=None)(image)
    reference = image.unsqueeze(0).to(torch.float32) if use_uint8 else image.unsqueeze(0)
    expected = F.interpolate(reference, size=(oh, ow), mode="nearest").squeeze(0)
    if use_uint8:
        expected = expected.to(torch.uint8)
    _assert_image(out, expected)


_scale_jitter_case = st.tuples(st.integers(1, 8), st.integers(1, 8), st.integers(0, 20_000))


def _check_scale_jitter(v: tuple[int, ...]) -> None:
    d, n, seed = v
    _reset(seed)
    image = _sequence_image(d, d)
    out = v2.ScaleJitter((n, n), scale_range=(1.0, 1.0), interpolation="nearest", antialias=None)(image)
    expected = F.interpolate(image.unsqueeze(0), size=(n, n), mode="nearest").squeeze(0)
    _assert_image(out, expected)


_ten_crop_case = st.tuples(
    st.integers(2, 9), st.integers(2, 9), st.integers(1, 9), st.integers(1, 9), st.integers(0, 1)
).filter(lambda v: v[2] <= v[0] and v[3] <= v[1])


def _check_ten_crop(v: tuple[int, ...]) -> None:
    h, w, ch, cw, vertical = v
    image = _sequence_image(h, w)
    top, left = int(round((h - ch) / 2.0)), int(round((w - cw) / 2.0))
    base = (
        image[:, :ch, :cw], image[:, :ch, w - cw:], image[:, h - ch:, :cw],
        image[:, h - ch:, w - cw:], image[:, top:top + ch, left:left + cw],
    )
    flipped = torch.flip(image, dims=(-2 if vertical else -1,))
    mirrored_base = (
        flipped[:, :ch, :cw], flipped[:, :ch, w - cw:], flipped[:, h - ch:, :cw],
        flipped[:, h - ch:, w - cw:], flipped[:, top:top + ch, left:left + cw],
    )
    expected = base + mirrored_base
    out = v2.TenCrop((ch, cw), vertical_flip=bool(vertical))(image)
    assert len(out) == 10
    for actual, target in zip(out, expected):
        _assert_image(actual, target)


# ---------------------------------------------------------------------------
# Color (12)
# ---------------------------------------------------------------------------

_hw_seed_case = st.tuples(st.integers(1, 9), st.integers(1, 9), st.integers(0, 20_000))


def _check_color_jitter(v: tuple[int, ...]) -> None:
    h, w, seed = v
    _reset(seed)
    image = _image(h, w)
    out = v2.ColorJitter(brightness=(0.5, 0.5))(image)
    _assert_close(out, image * 0.5, atol=1e-6, rtol=0.0)


def _check_grayscale(v: tuple[int, ...]) -> None:
    h, w, channels = v
    image = _image(h, w)
    out = v2.Grayscale(num_output_channels=channels)(image)
    grey = 0.2989 * image[0] + 0.5870 * image[1] + 0.1140 * image[2]
    expected = grey.unsqueeze(0).expand(channels, -1, -1).clone()
    assert out.shape == (channels, h, w)
    _assert_close(out, expected, atol=2e-6, rtol=0.0)


def _check_adjust_sharpness(v: tuple[int, ...]) -> None:
    h, w, seed = v
    _reset(seed)
    image = _image(h, w)
    _assert_image(v2.RandomAdjustSharpness(sharpness_factor=1.0, p=1.0)(image), image)


def _check_autocontrast(v: tuple[int, ...]) -> None:
    h, w, seed = v
    _reset(seed)
    image = _image(h, w)
    _assert_image(v2.RandomAutocontrast(p=0.0)(image), image)


def _check_channel_permutation(v: tuple[int, ...]) -> None:
    h, w, seed = v
    _reset(seed)
    image = _sequence_image(h, w, 4)
    out = v2.RandomChannelPermutation()(image)
    assert out.shape == image.shape
    matched: list[int | None] = []
    remaining = set(range(image.shape[0]))
    for actual in out:
        candidates = [index for index in remaining if torch.equal(actual, image[index])]
        assert candidates, "output channel is not an unchanged input channel"
        chosen = candidates[0]
        remaining.remove(chosen)
        matched.append(chosen)
    assert not remaining and len(matched) == image.shape[0]


def _check_equalize(v: tuple[int, ...]) -> None:
    h, w, seed = v
    _reset(seed)
    image = _image(h, w)
    _assert_image(v2.RandomEqualize(p=0.0)(image), image)


def _check_random_grayscale(v: tuple[int, ...]) -> None:
    h, w, seed = v
    _reset(seed)
    image = _image(h, w)
    out = v2.RandomGrayscale(p=1.0)(image)
    grey = 0.2989 * image[0] + 0.5870 * image[1] + 0.1140 * image[2]
    expected = grey.unsqueeze(0).expand(3, -1, -1)
    assert out.shape == image.shape
    _assert_close(out, expected, atol=2e-6, rtol=0.0)


def _check_invert(v: tuple[int, ...]) -> None:
    h, w, use_uint8 = v
    image = _image(h, w, dtype=torch.uint8 if use_uint8 else torch.float32)
    out = v2.RandomInvert(p=1.0)(image)
    maximum = 255 if use_uint8 else 1.0
    _assert_image(out, maximum - image if use_uint8 else (maximum - image))


def _check_photometric(v: tuple[int, ...]) -> None:
    h, w, seed = v
    _reset(seed)
    image = _image(h, w)
    _assert_image(v2.RandomPhotometricDistort(p=0.0)(image), image)


def _check_posterize(v: tuple[int, ...]) -> None:
    h, w, bits = v
    image = _image(h, w, dtype=torch.uint8)
    out = v2.RandomPosterize(bits=bits, p=1.0)(image)
    mask = (0xFF << (8 - bits)) & 0xFF
    expected = torch.bitwise_and(image, torch.tensor(mask, dtype=torch.uint8))
    _assert_image(out, expected)


def _check_solarize(v: tuple[int, ...]) -> None:
    h, w, threshold = v
    image = _image(h, w, dtype=torch.uint8)
    out = v2.RandomSolarize(threshold=threshold, p=1.0)(image)
    expected = torch.where(image >= threshold, 255 - image, image)
    _assert_image(out, expected)


def _check_rgb(v: tuple[int, int, int]) -> None:
    h, w, use_uint8 = v
    image = _image(h, w, dtype=torch.uint8 if use_uint8 else torch.float32)
    _assert_image(v2.RGB()(image), image)


# ---------------------------------------------------------------------------
# Misc (10)
# ---------------------------------------------------------------------------

def _check_convert_image_dtype(v: tuple[int, ...]) -> None:
    h, w, seed = v
    _reset(seed)
    image = _image(h, w, dtype=torch.uint8)
    out = v2.ConvertImageDtype(torch.float32)(image)
    assert out.dtype == torch.float32
    _assert_close(out, image.float() / 255.0, atol=1e-6, rtol=0.0)


def _check_gaussian_blur(v: tuple[int, ...]) -> None:
    h, w, seed = v
    _reset(seed)
    image = _image(h, w)
    out = v2.GaussianBlur(kernel_size=1, sigma=(0.1, 2.0))(image)
    _assert_image(out, image)


def _check_gaussian_noise(v: tuple[int, ...]) -> None:
    h, w, seed = v
    _reset(seed)
    image = _image(h, w)
    out = v2.GaussianNoise(mean=0.0, sigma=0.0, clip=True)(image)
    _assert_image(out, image)


def _check_identity(v: tuple[int, ...]) -> None:
    h, w, seed = v
    image = tv_tensors.Image(_image(h, w))
    out = v2.Identity()(image)
    assert type(out) is tv_tensors.Image
    _assert_image(out.as_subclass(torch.Tensor), image.as_subclass(torch.Tensor))


def _check_lambda(v: tuple[int, ...]) -> None:
    h, w, value = v
    image = tv_tensors.Image(_image(h, w))
    out_image, out_value = v2.Lambda(lambda x: x + 1, tv_tensors.Image)(image, value)
    assert out_value == value and type(out_value) is int
    _assert_image(out_image.as_subclass(torch.Tensor), image.as_subclass(torch.Tensor) + 1)


def _check_linear_transformation(v: tuple[int, int, int, int]) -> None:
    h, w, c, factor = v
    dim = c * h * w
    image = torch.arange(dim, dtype=torch.float32).reshape(c, h, w) / 7.0
    matrix = torch.eye(dim, dtype=torch.float32) * factor + torch.arange(dim * dim, dtype=torch.float32).reshape(dim, dim) / 100.0
    mean = torch.arange(dim, dtype=torch.float32) * 0.25
    out = v2.LinearTransformation(matrix, mean)(image)
    expected = ((image.reshape(-1) - mean) @ matrix).reshape_as(image)
    _assert_close(out, expected, atol=2e-4, rtol=0.0)


def _check_normalize(v: tuple[int, ...]) -> None:
    h, w, c, offset = v
    image = torch.arange(c * h * w, dtype=torch.float32).reshape(c, h, w) / 31.0
    mean = torch.arange(c, dtype=torch.float32) * 0.2 + offset / 10.0
    std = torch.arange(c, dtype=torch.float32) * 0.3 + 0.5
    out = v2.Normalize(mean.tolist(), std.tolist())(image)
    expected = (image - mean[:, None, None]) / std[:, None, None]
    _assert_close(out, expected, atol=1e-5, rtol=0.0)


def _check_sanitize_bboxes(v: tuple[int, int]) -> None:
    h, w = v
    raw = [[0.0, 0.0, w * 0.8, h * 0.8], [0.0, 0.0, 0.0, 2.0], [1.0, 1.0, 1.5, 1.5],
           [-1.0, 0.0, 2.0, 2.0], [0.0, 0.0, float(w), float(h)]]
    boxes = tv_tensors.BoundingBoxes(torch.tensor(raw, dtype=torch.float32), format="XYXY", canvas_size=(h, w))
    labels = torch.tensor([10, 11, 12, 13, 14], dtype=torch.int64)
    out_boxes, out_labels = v2.SanitizeBoundingBoxes()(boxes, labels)
    expected = torch.tensor([raw[0], raw[4]], dtype=torch.float32)
    _assert_close(out_boxes.as_subclass(torch.Tensor), expected)
    assert torch.equal(out_labels, torch.tensor([10, 14], dtype=torch.int64))
    assert out_boxes.canvas_size == (h, w)


def _check_sanitize_keypoints(v: tuple[int, int]) -> None:
    h, w = v
    points = torch.tensor([[-1.0, 0.0], [0.0, 0.0], [float(w), float(h)], [float(w) + 1.0, 1.0], [1.0, float(h) + 1.0], [1.0, 1.0]])
    keypoints = tv_tensors.KeyPoints(points, canvas_size=(h, w))
    out = v2.SanitizeKeyPoints()(keypoints)
    assert isinstance(out, tv_tensors.KeyPoints) and out.canvas_size == (h, w)
    _assert_close(out.as_subclass(torch.Tensor), points[[1, 5]])


def _check_to_dtype(v: tuple[int, ...]) -> None:
    h, w, seed = v
    _reset(seed)
    image = _image(h, w, dtype=torch.uint8)
    scaled = v2.ToDtype(torch.float32, scale=True)(image)
    unscaled = v2.ToDtype(torch.float32, scale=False)(image)
    assert scaled.dtype == unscaled.dtype == torch.float32
    _assert_close(scaled, image.float() / 255.0, atol=1e-6, rtol=0.0)
    _assert_image(unscaled, image.float())


# ---------------------------------------------------------------------------
# Augmentation (4)
# ---------------------------------------------------------------------------

_batch_case = st.tuples(st.integers(2, 4), st.integers(4, 9), st.integers(4, 9), st.integers(0, 20_000))


def _batch(h: int, w: int, b: int, dtype: torch.dtype = torch.float32) -> torch.Tensor:
    values = torch.arange(b * 3 * h * w, dtype=torch.int64).reshape(b, 3, h, w)
    if dtype == torch.uint8:
        return (values * 13 % 256).to(dtype)
    return values.to(dtype) / float(max(1, b * 3 * h * w))


def _labels(b: int, classes: int = 4) -> torch.Tensor:
    labels = torch.zeros((b, classes), dtype=torch.float32)
    labels[torch.arange(b), torch.arange(b) % classes] = 1.0
    return labels


def _check_cutmix(v: tuple[int, ...]) -> None:
    b, h, w, seed = v
    _reset(seed)
    images, labels = _batch(h, w, b), _labels(b)
    min_value, max_value = float(images.min()), float(images.max())
    out_images, out_labels = v2.CutMix(num_classes=4)(images, labels)
    assert out_images.shape == images.shape and out_labels.shape == labels.shape
    assert bool((out_images >= min_value - 1e-6).all() and (out_images <= max_value + 1e-6).all())
    _assert_close(out_labels.sum(dim=-1), torch.ones(b), atol=1e-5)
    assert bool((out_labels >= 0).all())


def _check_jpeg(v: tuple[int, ...]) -> None:
    b, h, w, quality, seed = v
    _reset(seed)
    images = _batch(h, w, b, dtype=torch.uint8)
    out = v2.JPEG(quality)(images)
    assert out.shape == images.shape and out.dtype == torch.uint8
    assert int(out.min()) >= 0 and int(out.max()) <= 255


def _check_mixup(v: tuple[int, ...]) -> None:
    b, h, w, seed = v
    _reset(seed)
    images, labels = _batch(h, w, b), _labels(b)
    min_value, max_value = float(images.min()), float(images.max())
    out_images, out_labels = v2.MixUp(num_classes=4)(images, labels)
    assert out_images.shape == images.shape and out_labels.shape == labels.shape
    assert bool((out_images >= min_value - 1e-6).all() and (out_images <= max_value + 1e-6).all())
    _assert_close(out_labels.sum(dim=-1), torch.ones(b), atol=1e-5)
    assert bool((out_labels >= 0).all())


def _check_random_erasing(v: tuple[int, ...]) -> None:
    h, w, seed, value = v
    _reset(seed)
    image = torch.ones((3, h, w), dtype=torch.float32)
    out = v2.RandomErasing(p=1.0, scale=(0.1, 0.2), ratio=(1.0, 1.0), value=value)(image)
    assert out.shape == image.shape and out.dtype == image.dtype
    assert bool((out == value).any()), "p=1 must erase at least one pixel"
    assert bool((out == 1.0).any()), "erasing must not overwrite the whole image at this scale"
    assert set(out.unique().tolist()).issubset({1.0, float(value)})


# ---------------------------------------------------------------------------
# Automatic augmentation (4)
# ---------------------------------------------------------------------------

_auto_case = st.tuples(st.integers(6, 12), st.integers(6, 12), st.integers(0, 20_000))


def _valid_auto_output(out: torch.Tensor, image: torch.Tensor) -> None:
    assert out.shape == image.shape and out.dtype == image.dtype
    assert bool(torch.isfinite(out).all())
    assert float(out.min()) >= -1e-6 and float(out.max()) <= 1.0 + 1e-6


def _check_augmix(v: tuple[int, ...]) -> None:
    h, w, seed = v
    _reset(seed)
    image = _image(h, w)
    _valid_auto_output(v2.AugMix()(image), image)


def _check_auto_augment(v: tuple[int, ...]) -> None:
    h, w, policy = v
    image = _image(h, w)
    choices = (AutoAugmentPolicy.IMAGENET, AutoAugmentPolicy.CIFAR10, AutoAugmentPolicy.SVHN)
    _reset(policy * 100 + h * 10 + w)
    _valid_auto_output(v2.AutoAugment(policy=choices[policy])(image), image)


def _check_rand_augment(v: tuple[int, ...]) -> None:
    h, w, num_ops, magnitude, seed = v
    _reset(seed)
    image = _image(h, w)
    _valid_auto_output(v2.RandAugment(num_ops=num_ops, magnitude=magnitude)(image), image)


def _check_trivial_augment(v: tuple[int, ...]) -> None:
    h, w, bins, seed = v
    _reset(seed)
    image = _image(h, w)
    _valid_auto_output(v2.TrivialAugmentWide(num_magnitude_bins=bins)(image), image)


# ---------------------------------------------------------------------------
# Containers (4)
# ---------------------------------------------------------------------------

_container_case = st.tuples(st.integers(-5, 8), st.integers(0, 20_000))


def _scalar(value: int) -> torch.Tensor:
    return torch.tensor([[[[float(value)]]]], dtype=torch.float32)


def _check_compose(v: tuple[int, int]) -> None:
    value, seed = v
    _reset(seed)
    out = v2.Compose([v2.Lambda(lambda x: x + 1), v2.Lambda(lambda x: x * 2)])(_scalar(value))
    _assert_close(out, _scalar(2 * (value + 1)))


def _check_random_apply(v: tuple[int, int, int]) -> None:
    value, probability, seed = v
    _reset(seed)
    out = v2.RandomApply([v2.Lambda(lambda x: x + 1)], p=float(probability))(_scalar(value))
    expected = value + probability
    _assert_close(out, _scalar(expected))


def _check_random_choice(v: tuple[int, int, int]) -> None:
    value, choice, seed = v
    _reset(seed)
    probabilities = [1.0 if index == choice else 0.0 for index in range(3)]
    out = v2.RandomChoice([v2.Lambda(lambda x: x + 1), v2.Lambda(lambda x: x + 2), v2.Lambda(lambda x: x + 3)], p=probabilities)(_scalar(value))
    _assert_close(out, _scalar(value + choice + 1))


def _check_random_order(v: tuple[int, int]) -> None:
    value, seed = v
    _reset(seed)
    transforms = [v2.Lambda(lambda x: x + 1), v2.Lambda(lambda x: x * 2), v2.Lambda(lambda x: x - 3)]
    out = v2.RandomOrder(transforms)(_scalar(value))
    from itertools import permutations
    possible = []
    for order in permutations(range(3)):
        expected = float(value)
        for index in order:
            expected = (expected + 1) if index == 0 else (expected * 2 if index == 1 else expected - 3)
        possible.append(torch.tensor([[[[expected]]]], dtype=torch.float32))
    assert any(torch.equal(out, expected) for expected in possible), "output is not any permutation of the three transforms"


# ---------------------------------------------------------------------------
# Metadata (4)
# ---------------------------------------------------------------------------

_meta_bbox_case = st.tuples(st.integers(2, 10), st.integers(2, 10), st.integers(0, 1))


def _check_clamp_bboxes(v: tuple[int, ...]) -> None:
    h, w, _variant = v
    raw = torch.tensor([[-2.0, -1.0, w + 2.0, h + 1.0], [1.0, 1.0, w + 1.0, h + 1.0]], dtype=torch.float32)
    boxes = tv_tensors.BoundingBoxes(raw, format="XYXY", canvas_size=(h, w))
    out = v2.ClampBoundingBoxes()(boxes)
    expected = raw.clone()
    expected[:, 0::2] = expected[:, 0::2].clamp(0, w)
    expected[:, 1::2] = expected[:, 1::2].clamp(0, h)
    assert isinstance(out, tv_tensors.BoundingBoxes) and out.canvas_size == (h, w) and out.format.name == "XYXY"
    _assert_close(out.as_subclass(torch.Tensor), expected)


def _check_clamp_keypoints(v: tuple[int, int]) -> None:
    h, w = v
    raw = torch.tensor([[-2.0, -1.0], [w + 2.0, h + 3.0], [1.0, 1.0], [float(w), float(h)]], dtype=torch.float32)
    keypoints = tv_tensors.KeyPoints(raw, canvas_size=(h, w))
    out = v2.ClampKeyPoints()(keypoints)
    expected = torch.stack([raw[:, 0].clamp(0, w - 1), raw[:, 1].clamp(0, h - 1)], dim=-1)
    assert isinstance(out, tv_tensors.KeyPoints) and out.canvas_size == (h, w)
    _assert_close(out.as_subclass(torch.Tensor), expected)


_convert_bbox_case = st.tuples(st.integers(2, 10), st.integers(2, 10), st.integers(0, 100), st.integers(0, 100), st.integers(1, 100), st.integers(1, 100))


def _check_convert_bboxes(v: tuple[int, ...]) -> None:
    h, w, x, y, bw, bh = v
    x, y = x % (w - 1), y % (h - 1)
    x1, y1 = min(float(w), float(x + bw)), min(float(h), float(y + bh))
    x, y = float(x), float(y)
    x0 = max(0.0, x1 - float(bw))
    y0 = max(0.0, y1 - float(bh))
    raw = torch.tensor([[x0, y0, x1, y1]], dtype=torch.float32)
    boxes = tv_tensors.BoundingBoxes(raw, format="XYXY", canvas_size=(h, w))
    xywh = v2.ConvertBoundingBoxFormat("XYWH")(boxes)
    cxcywh = v2.ConvertBoundingBoxFormat("CXCYWH")(boxes)
    assert xywh.format.name == "XYWH" and cxcywh.format.name == "CXCYWH"
    _assert_close(xywh.as_subclass(torch.Tensor), torch.tensor([[x0, y0, x1 - x0, y1 - y0]]), atol=1e-5)
    _assert_close(cxcywh.as_subclass(torch.Tensor), torch.tensor([[(x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0]]), atol=1e-5)


def _check_set_clamping_mode(v: tuple[int, int, int]) -> None:
    h, w, mode_index = v
    mode = ["soft", "hard", None][mode_index]
    raw = torch.tensor([[-1.0, -2.0, w + 1.0, h + 2.0]], dtype=torch.float32)
    boxes = tv_tensors.BoundingBoxes(raw, format="XYXY", canvas_size=(h, w))
    out = v2.SetClampingMode(mode)(boxes)
    assert isinstance(out, tv_tensors.BoundingBoxes)
    assert out.clamping_mode == mode
    _assert_close(out.as_subclass(torch.Tensor), raw)


# ---------------------------------------------------------------------------
# Type conversion (4)
# ---------------------------------------------------------------------------

_pil_case = st.tuples(st.integers(1, 8), st.integers(1, 8), st.integers(0, 1))


def _check_pil_to_tensor(v: tuple[int, ...]) -> None:
    h, w, use_mode_l = v
    mode = "L" if use_mode_l else "RGB"
    image = _pil(h, w, mode)
    out = v2.PILToTensor()(image)
    expected = torch.from_numpy(np.array(image).copy())
    if mode == "RGB":
        expected = expected.permute(2, 0, 1)
    else:
        expected = expected.unsqueeze(0)
    _assert_image(out, expected)


def _check_to_image(v: tuple[int, ...]) -> None:
    h, w, use_uint8 = v
    data = _image(h, w, dtype=torch.uint8 if use_uint8 else torch.float32)
    out = v2.ToImage()(data)
    assert type(out) is tv_tensors.Image
    _assert_image(out.as_subclass(torch.Tensor), data)


def _check_to_pil_image(v: tuple[int, int, int]) -> None:
    h, w, use_mode_l = v
    mode = "L" if use_mode_l else "RGB"
    data = _image(h, w, 1 if use_mode_l else 3, dtype=torch.uint8)
    out = v2.ToPILImage()(data)
    assert isinstance(out, Image.Image) and out.mode == mode
    expected_array = data[0].numpy() if use_mode_l else data.permute(1, 2, 0).numpy()
    assert np.array_equal(np.array(out), expected_array)


def _check_to_pure_tensor(v: tuple[int, int, int]) -> None:
    h, w, seed = v
    data = tv_tensors.Image(_image(h, w))
    out = v2.ToPureTensor()(data)
    assert type(out) is torch.Tensor, type(out)
    _assert_image(out, data.as_subclass(torch.Tensor))


# ---------------------------------------------------------------------------
# Temporal (1)
# ---------------------------------------------------------------------------

_temporal_case = st.tuples(st.integers(1, 3), st.integers(2, 7), st.integers(2, 6), st.integers(0, 20_000)).filter(
    lambda v: v[2] <= v[1]
)


def _check_temporal(v: tuple[int, ...]) -> None:
    c, t, n, seed = v
    _reset(seed)
    video = tv_tensors.Video(torch.arange(t * c * 3 * 4, dtype=torch.float32).reshape(t, c, 3, 4))
    out = v2.UniformTemporalSubsample(n)(video)
    assert type(out) is tv_tensors.Video
    assert tuple(out.shape) == (n, c, 3, 4), (out.shape, (n, c, 3, 4))
    if n == t:
        _assert_image(out.as_subclass(torch.Tensor), video.as_subclass(torch.Tensor))
        return
    frames = video.as_subclass(torch.Tensor).reshape(t, -1)
    out_frames = out.as_subclass(torch.Tensor).reshape(n, -1)
    matched_indices: list[int] = []
    for frame in out_frames:
        matches = [index for index in range(t) if torch.equal(frame, frames[index])]
        assert matches, "subsampled frame is not an unchanged input frame"
        matched_indices.append(matches[0])
    assert matched_indices == sorted(set(matched_indices)), matched_indices


# ---------------------------------------------------------------------------
# Deprecated (1)
# ---------------------------------------------------------------------------

def _check_to_tensor(v: tuple[int, ...]) -> None:
    h, w, use_mode_l = v
    mode = "L" if use_mode_l else "RGB"
    image = _pil(h, w, mode)
    array = np.array(image).astype(np.float32) / 255.0
    expected = torch.from_numpy(array)
    expected = expected.unsqueeze(0) if expected.ndim == 2 else expected.permute(2, 0, 1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        out = v2.ToTensor()(image)
    assert out.dtype == torch.float32
    _assert_close(out, expected, atol=1e-6, rtol=0.0)


def _p(id: str, transform: str, group: str, strategy: SearchStrategy, check: Callable[..., None],
       description: str, oracle: str, boundary: bool = False, directed: tuple[tuple[Any, ...], ...] = ()) -> Property:
    return Property(id, transform, group, boundary, strategy, check, description, oracle, directed)


PROPERTIES: dict[str, Property] = {property_.id: property_ for property_ in (
    _p("geometry.center_crop.centered_pixels", "CenterCrop", "geometry", _center_case, _check_center, "Centered crop equals an independent slice", "explicit rounding plus slicing"),
    _p("geometry.elastic.zero_displacement_identity", "ElasticTransform", "geometry", st.tuples(st.integers(25, 32), st.integers(25, 32), st.integers(0, 20_000)), _check_elastic, "Zero displacement leaves a sufficiently large image unchanged", "documented displacement magnitude and identity"),
    _p("geometry.five_crop.exact_views", "FiveCrop", "geometry", _crop_case, _check_five_crop, "Five crops equal their four corners and center", "independent corner/center slices"),
    _p("geometry.pad.constant_reference", "Pad", "geometry", _pad_case, _check_pad, "Constant pad places the image at the computed offset", "manual allocation and explicit offset"),
    _p("geometry.pad.boundary_constant", "Pad", "geometry", _pad_boundary_case, _check_pad_boundary, "Signed constant padding matches PyTorch F.pad", "torch.nn.functional.pad as an independent primitive", True, ((3, 3, 0, 0, 0, 0, 0), (3, 4, 1, 2, 3, 1, -2), (5, 6, -2, 0, -1, -2, 1))),
    _p("geometry.affine.zero_degrees_identity", "RandomAffine", "geometry", _affine_case, _check_affine, "Zero-degree nearest-neighbour affine keeps pixels", "identity transform contract"),
    _p("geometry.random_crop.contiguous_pixels", "RandomCrop", "geometry", _random_crop_case, _check_random_crop, "RandomCrop returns an exact contiguous crop", "search all legal offsets against the input"),
    _p("geometry.hflip.xyxy_mask_roundtrip", "RandomHorizontalFlip", "geometry", _flip_box_case(), _check_hflip, "Horizontal flip mirrors pixels, XYXY, masks and keypoints and is an involution", "W-x coordinates, reversed slices, independent second flip"),
    _p("geometry.hflip.boundary_xyxy_keypoints", "RandomHorizontalFlip", "geometry", _flip_boundary_case, _check_hflip_boundary, "Boundary boxes, masks and keypoints follow the horizontal flip", "W-x for boxes and W-1-x for integer keypoints; mask slices", True, ((2, 2, 0, 1), (2, 3, 1, 7), (4, 5, 2, 99), (3, 4, 3, 101))),
    _p("geometry.iou_crop.sanitized", "RandomIoUCrop", "geometry", _iou_case, _check_iou_crop, "IoU crop followed by SanitizeBoundingBoxes yields valid boxes and matching labels", "documented required pipeline; canvas and finite positive extents"),
    _p("geometry.iou_crop.boundary_sanitized", "RandomIoUCrop", "geometry", _iou_case, _check_iou_crop_boundary, "Boundary and multiple boxes remain valid after required sanitization", "documented crop-then-sanitize pipeline", True, ((8, 8, 0, 1), (10, 12, 1, 2), (12, 9, 2, 3))),
    _p("geometry.perspective.zero_distortion_identity", "RandomPerspective", "geometry", _perspective_case, _check_perspective, "Zero distortion perspective leaves pixels unchanged", "zero-distortion identity"),
    _p("geometry.random_resize.square_in_range", "RandomResize", "geometry", _random_resize_case, _check_random_resize, "RandomResize returns a square side in the documented interval", "shape and closed documented range", directed=((3, 4, 2, 5), (1, 7, 3, 4))),
    _p("geometry.random_resize.equal_bounds", "RandomResize", "geometry", st.tuples(st.integers(1, 8), st.integers(1, 8), st.integers(1, 12), st.integers(0, 20_000)), _check_random_resize_equal, "A single-point [n,n] range still produces n by n", "closed interval [min_size,max_size]", directed=((5, 7, 4, 0),)),
    _p("geometry.resized_crop.full_region_identity", "RandomResizedCrop", "geometry", _rrc_case, _check_resized_crop, "Full-area aspect-preserving crop resized to the same shape is identity", "full crop with matching aspect ratio and nearest interpolation"),
    _p("geometry.rotation.zero_degrees_identity", "RandomRotation", "geometry", _rotation_case, _check_rotation, "Zero-degree rotation without expansion preserves pixels", "identity angle"),
    _p("geometry.shortest_size.exact_reference", "RandomShortestSize", "geometry", _shortest_case, _check_shortest, "Fixed shortest edge produces the computed rounded dimensions", "ratio n/min(h,w) and integer truncation"),
    _p("geometry.vflip.xyxy_mask_roundtrip", "RandomVerticalFlip", "geometry", _flip_box_case(), _check_vflip, "Vertical flip mirrors pixels, XYXY, masks and keypoints and is an involution", "H-y coordinates, reversed slices, independent second flip"),
    _p("geometry.vflip.boundary_xyxy_keypoints", "RandomVerticalFlip", "geometry", _flip_boundary_case, _check_vflip_boundary, "Boundary boxes, masks and keypoints follow the vertical flip", "H-y for boxes and H-1-y for integer keypoints; mask slices", True, ((2, 2, 0, 1), (2, 3, 1, 7), (4, 5, 2, 99), (3, 4, 3, 101))),
    _p("geometry.zoom_out.fixed_side_shape", "RandomZoomOut", "geometry", _zoom_case, _check_zoom_out, "A fixed side factor scales both spatial dimensions", "documented output_width=input_width*r and height*r"),
    _p("geometry.resize.nearest_reference", "Resize", "geometry", _resize_case, _check_resize, "Nearest resize matches PyTorch interpolation", "torch.nn.functional.interpolate nearest reference"),
    _p("geometry.resize.boundary_nearest_reference", "Resize", "geometry", _resize_boundary_case, _check_resize_boundary, "Boundary nearest resize matches an independent primitive for 1-14 pixel sizes", "torch.nn.functional.interpolate plus integer dtype round-trip", True, ((1, 1, 1, 1, 1, 0), (1, 1, 5, 7, 1, 1), (7, 9, 1, 1, 3, 0), (12, 1, 2, 11, 3, 1))),
    _p("geometry.scale_jitter.fixed_scale_square", "ScaleJitter", "geometry", _scale_jitter_case, _check_scale_jitter, "Square input at fixed unit scale matches nearest resize", "ScaleJitter scale and target formula, torch interpolation"),
    _p("geometry.ten_crop.exact_views", "TenCrop", "geometry", _ten_crop_case, _check_ten_crop, "TenCrop equals five crops plus the requested flips", "independent slices and torch.flip"),
    _p("color.jitter.fixed_half_brightness", "ColorJitter", "color", _hw_seed_case, _check_color_jitter, "A fixed half brightness factor halves every pixel", "explicit multiplicative brightness contract with tolerance 1e-6"),
    _p("color.grayscale.luminance", "Grayscale", "color", st.tuples(st.integers(1, 9), st.integers(1, 9), st.sampled_from([1, 3])), _check_grayscale, "Grayscale matches RGB luminance and channel count", "ITU-R 601 weights 0.2989/0.5870/0.1140"),
    _p("color.adjust_sharpness.identity_factor", "RandomAdjustSharpness", "color", _hw_seed_case, _check_adjust_sharpness, "Factor one with p=1 leaves pixels unchanged", "documented sharpness identity"),
    _p("color.autocontrast.disabled_identity", "RandomAutocontrast", "color", _hw_seed_case, _check_autocontrast, "p=0 does not change pixels", "disabled probability contract"),
    _p("color.channel_permutation.bijection", "RandomChannelPermutation", "color", _hw_seed_case, _check_channel_permutation, "Output channels are an unchanged permutation of input channels", "bijection over independently compared channel tensors"),
    _p("color.equalize.disabled_identity", "RandomEqualize", "color", _hw_seed_case, _check_equalize, "p=0 does not change pixels", "disabled probability contract"),
    _p("color.random_grayscale.enabled_luminance", "RandomGrayscale", "color", _hw_seed_case, _check_random_grayscale, "p=1 converts RGB to luminance while preserving channels", "documented same-channel-count and ITU-R 601 luminance"),
    _p("color.invert.enabled_complement", "RandomInvert", "color", st.tuples(st.integers(1, 9), st.integers(1, 9), st.integers(0, 1)), _check_invert, "p=1 complements uint8 against 255 and float against 1", "explicit dtype maximum subtraction"),
    _p("color.photometric_distort.disabled_identity", "RandomPhotometricDistort", "color", _hw_seed_case, _check_photometric, "p=0 does not change pixels", "disabled probability contract"),
    _p("color.posterize.bitmask_reference", "RandomPosterize", "color", st.tuples(st.integers(1, 8), st.integers(1, 8), st.integers(1, 8)), _check_posterize, "p=1 posterize matches explicit uint8 bit masking", "mask (0xFF << (8-bits)) & 0xFF applied with torch.bitwise_and"),
    _p("color.solarize.threshold_reference", "RandomSolarize", "color", st.tuples(st.integers(1, 8), st.integers(1, 8), st.integers(0, 255)), _check_solarize, "p=1 solarize matches the threshold complement rule", "torch.where(x>=threshold, 255-x, x)"),
    _p("color.rgb.rgb_passthrough", "RGB", "color", st.tuples(st.integers(1, 8), st.integers(1, 8), st.integers(0, 1)), _check_rgb, "Already RGB three-channel input is unchanged", "RGB conversion identity on RGB input"),
    _p("misc.convert_image_dtype.uint8_to_float", "ConvertImageDtype", "misc", _hw_seed_case, _check_convert_image_dtype, "uint8 to float32 scales into [0,1]", "uint8.float()/255 with float32 tolerance 1e-6"),
    _p("misc.gaussian_blur.unit_kernel_identity", "GaussianBlur", "misc", _hw_seed_case, _check_gaussian_blur, "A one-pixel Gaussian kernel is identity", "unit kernel convolution identity"),
    _p("misc.gaussian_noise.zero_sigma_identity", "GaussianNoise", "misc", _hw_seed_case, _check_gaussian_noise, "Zero-sigma noise clipped to [0,1] leaves [0,1] input unchanged", "zero-noise identity"),
    _p("misc.identity.value_and_type", "Identity", "misc", _hw_seed_case, _check_identity, "Identity preserves values and tv_tensor type", "exact value and type comparison"),
    _p("misc.lambda.type_selective", "Lambda", "misc", st.tuples(st.integers(1, 8), st.integers(1, 8), st.integers(0, 10)), _check_lambda, "Lambda applies only to the declared type and leaves other input intact", "explicit x+1 oracle and type selector"),
    _p("misc.linear_transformation.exact_formula", "LinearTransformation", "misc", st.tuples(st.integers(1, 3), st.integers(1, 3), st.integers(1, 2), st.integers(-2, 2)), _check_linear_transformation, "LinearTransformation implements centered row-vector multiplication by the matrix", "direct torch.mm arithmetic and reshape", directed=((1, 1, 1, 2), (2, 2, 1, -1))),
    _p("misc.normalize.exact_formula", "Normalize", "misc", st.tuples(st.integers(1, 8), st.integers(1, 8), st.integers(1, 4), st.integers(0, 5)), _check_normalize, "Normalize applies per-channel (x-mean)/std", "broadcast arithmetic with tolerance 1e-5"),
    _p("misc.sanitize_bboxes.filters_invalid_and_labels", "SanitizeBoundingBoxes", "misc", st.tuples(st.integers(3, 10), st.integers(3, 10)), _check_sanitize_bboxes, "Invalid/tiny boxes are removed together with their labels", "explicit validity predicate and label pairing"),
    _p("misc.sanitize_keypoints.filters_outside", "SanitizeKeyPoints", "misc", st.tuples(st.integers(2, 10), st.integers(2, 10)), _check_sanitize_keypoints, "Keypoints outside canvas bounds are removed", "explicit inclusive bounds and row selection"),
    _p("misc.to_dtype.scale_and_cast", "ToDtype", "misc", _hw_seed_case, _check_to_dtype, "Scale=True divides uint8 by 255 while scale=False only casts", "explicit arithmetic reference for both branches"),
    _p("augmentation.cutmix.batch_label_invariants", "CutMix", "augmentation", _batch_case, _check_cutmix, "CutMix preserves batch shape, pixel bounds, and one-hot label mass", "documented batch contract and convex label sum"),
    _p("augmentation.jpeg.shape_dtype_range", "JPEG", "augmentation", st.tuples(st.integers(1, 3), st.integers(8, 20), st.integers(8, 20), st.integers(1, 100), st.integers(0, 20_000)), _check_jpeg, "JPEG compression preserves uint8 shape and valid pixel values", "shape/dtype/range contract; lossy pixels are not compared"),
    _p("augmentation.mixup.convex_and_labels", "MixUp", "augmentation", _batch_case, _check_mixup, "MixUp blends pixels within source bounds and mixes one-hot labels", "convex combination bounds and label sum"),
    _p("augmentation.random_erasing.erases_pixels", "RandomErasing", "augmentation", st.tuples(st.integers(16, 24), st.integers(16, 24), st.integers(0, 20_000), st.sampled_from([0.0, 2.0, 3.0])), _check_random_erasing, "p=1 erases a proper nonempty rectangle with the requested value", "shape/dtype and presence of both erased and retained pixels"),
    _p("auto_augmentation.augmix.valid_output", "AugMix", "auto_augmentation", _auto_case, _check_augmix, "AugMix preserves shape/dtype and produces finite values in [0,1]", "contract range and finiteness"),
    _p("auto_augmentation.auto_augment.valid_output", "AutoAugment", "auto_augmentation", st.tuples(st.integers(6, 12), st.integers(6, 12), st.integers(0, 2)), _check_auto_augment, "AutoAugment output stays in the valid image contract for three policies", "documented policy enum and output range"),
    _p("auto_augmentation.rand_augment.valid_output", "RandAugment", "auto_augmentation", st.tuples(st.integers(6, 12), st.integers(6, 12), st.integers(0, 3), st.integers(0, 10), st.integers(0, 20_000)), _check_rand_augment, "RandAugment output stays finite and in range for zero to three operations", "documented num_ops/magnitude and output range"),
    _p("auto_augmentation.trivial.valid_output", "TrivialAugmentWide", "auto_augmentation", st.tuples(st.integers(6, 12), st.integers(6, 12), st.integers(2, 31), st.integers(0, 20_000)), _check_trivial_augment, "TrivialAugmentWide output stays finite and in range", "documented magnitude-bin count and output range"),
    _p("container.compose.ordered_application", "Compose", "container", _container_case, _check_compose, "Compose runs transforms in the declared order", "independent evaluation of x+1 then multiply by 2"),
    _p("container.random_apply.extreme_probabilities", "RandomApply", "container", st.tuples(st.integers(-5, 8), st.sampled_from([0, 1]), st.integers(0, 20_000)), _check_random_apply, "RandomApply at p=0 is identity and at p=1 applies every transform", "explicit p=0/p=1 expectations"),
    _p("container.random_choice.one_hot_selection", "RandomChoice", "container", st.tuples(st.integers(-5, 8), st.integers(0, 2), st.integers(0, 20_000)), _check_random_choice, "A one-hot weight vector selects exactly its corresponding transform", "explicit index-to-output mapping"),
    _p("container.random_order.permutation_membership", "RandomOrder", "container", _container_case, _check_random_order, "RandomOrder output is exactly one of the six permutations", "independent evaluation of all permutations"),
    _p("meta.clamp_bboxes.within_canvas", "ClampBoundingBoxes", "meta", _meta_bbox_case, _check_clamp_bboxes, "Bounding boxes are clamped to canvas bounds without altering metadata", "coordinate clamp to [0,W] and [0,H]"),
    _p("meta.clamp_keypoints.within_canvas", "ClampKeyPoints", "meta", st.tuples(st.integers(2, 10), st.integers(2, 10)), _check_clamp_keypoints, "Keypoints are clamped to inclusive pixel bounds", "coordinate clamp to [0,W-1] and [0,H-1]"),
    _p("meta.convert_bboxes.exact_format_math", "ConvertBoundingBoxFormat", "meta", _convert_bbox_case, _check_convert_bboxes, "XYXY to XYWH/CXCYWH conversions follow their defining formulas", "independent width/height/center arithmetic"),
    _p("meta.set_clamping_mode.attribute_only", "SetClampingMode", "meta", st.tuples(st.integers(2, 10), st.integers(2, 10), st.integers(0, 2)), _check_set_clamping_mode, "SetClampingMode changes only metadata clamping_mode", "attribute equality and coordinate preservation"),
    _p("type_conversion.pil_to_tensor.values", "PILToTensor", "type_conversion", _pil_case, _check_pil_to_tensor, "PILToTensor returns CHW uint8 equal to the PIL pixel array", "numpy array conversion and HWC to CHW permutation"),
    _p("type_conversion.to_image.wraps_without_changes", "ToImage", "type_conversion", st.tuples(st.integers(1, 8), st.integers(1, 8), st.integers(0, 1)), _check_to_image, "ToImage wraps a tensor as tv_tensors.Image without changing values", "exact type/value comparison"),
    _p("type_conversion.to_pil_image.values", "ToPILImage", "type_conversion", st.tuples(st.integers(1, 8), st.integers(1, 8), st.integers(0, 1)), _check_to_pil_image, "ToPILImage returns the requested mode and exact uint8 pixels", "numpy array equality and mode check"),
    _p("type_conversion.to_pure_tensor.unwraps", "ToPureTensor", "type_conversion", _hw_seed_case, _check_to_pure_tensor, "ToPureTensor removes tv_tensor metadata/type while preserving values", "exact plain torch.Tensor type and values"),
    _p("temporal.uniform_subsample.frame_provenance", "UniformTemporalSubsample", "temporal", _temporal_case, _check_temporal, "Temporal sampling keeps shape and returns distinct original frames in order", "shape, frame membership, strict ordering, full-sample identity"),
    _p("deprecated.to_tensor.pil_conversion", "ToTensor", "deprecated", _pil_case, _check_to_tensor, "Deprecated ToTensor converts PIL to CHW float32 in [0,1]", "numpy array/255 with float32 tolerance 1e-6"),
)}
