"""Fixed v0.29.1 coverage denominator and its mapping to property checks."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Entry:
    name: str
    group: str
    inputs: str
    parameters: str
    properties: tuple[str, ...]
    note: str = ""


GROUPS = (
    ("geometry", 18),
    ("color", 12),
    ("misc", 10),
    ("augmentation", 4),
    ("auto_augmentation", 4),
    ("container", 4),
    ("meta", 4),
    ("type_conversion", 4),
    ("temporal", 1),
    ("deprecated", 1),
)


def _entry(name: str, group: str, inputs: str, parameters: str, properties: str | tuple[str, ...], note: str = "") -> Entry:
    return Entry(name, group, inputs, parameters, (properties,) if isinstance(properties, str) else properties, note)


ENTRIES = (
    _entry("CenterCrop", "geometry", "CPU Tensor", "size", "geometry.center_crop.centered_pixels"),
    _entry("ElasticTransform", "geometry", "CPU Tensor", "alpha, sigma, interpolation", "geometry.elastic.zero_displacement_identity", "small-image limits handled separately"),
    _entry("FiveCrop", "geometry", "CPU Tensor", "size", "geometry.five_crop.exact_views"),
    _entry("Pad", "geometry", "CPU Tensor", "padding, fill", ("geometry.pad.constant_reference", "geometry.pad.boundary_constant"), "constant mode; boundary adds signed padding"),
    _entry("RandomAffine", "geometry", "CPU Tensor", "degrees, interpolation", "geometry.affine.zero_degrees_identity"),
    _entry("RandomCrop", "geometry", "CPU Tensor", "size", "geometry.random_crop.contiguous_pixels"),
    _entry("RandomHorizontalFlip", "geometry", "CPU Tensor, BoundingBoxes, Mask, KeyPoints", "p, width", ("geometry.hflip.xyxy_mask_roundtrip", "geometry.hflip.boundary_xyxy_keypoints"), "p=1 for exact tests"),
    _entry("RandomIoUCrop", "geometry", "CPU Tensor/tv_tensors.Image, BoundingBoxes, labels", "sampler_options, trials", ("geometry.iou_crop.sanitized", "geometry.iou_crop.boundary_sanitized"), "always followed by SanitizeBoundingBoxes"),
    _entry("RandomPerspective", "geometry", "CPU Tensor", "distortion_scale, p, interpolation", "geometry.perspective.zero_distortion_identity"),
    _entry("RandomResize", "geometry", "CPU Tensor", "min_size, max_size", ("geometry.random_resize.square_in_range", "geometry.random_resize.equal_bounds"), "second property is a separately triaged edge candidate"),
    _entry("RandomResizedCrop", "geometry", "CPU Tensor", "size, scale, ratio, interpolation", "geometry.resized_crop.full_region_identity"),
    _entry("RandomRotation", "geometry", "CPU Tensor", "degrees, interpolation", "geometry.rotation.zero_degrees_identity"),
    _entry("RandomShortestSize", "geometry", "CPU Tensor", "min_size, interpolation", "geometry.shortest_size.exact_reference"),
    _entry("RandomVerticalFlip", "geometry", "CPU Tensor, BoundingBoxes, Mask, KeyPoints", "p, height", ("geometry.vflip.xyxy_mask_roundtrip", "geometry.vflip.boundary_xyxy_keypoints"), "p=1 for exact tests"),
    _entry("RandomZoomOut", "geometry", "CPU Tensor", "side_range, p", "geometry.zoom_out.fixed_side_shape"),
    _entry("Resize", "geometry", "CPU Tensor", "size, interpolation", ("geometry.resize.nearest_reference", "geometry.resize.boundary_nearest_reference"), "antialias=None for nearest"),
    _entry("ScaleJitter", "geometry", "CPU Tensor", "target_size, scale_range, interpolation", "geometry.scale_jitter.fixed_scale_square"),
    _entry("TenCrop", "geometry", "CPU Tensor", "size, vertical_flip", "geometry.ten_crop.exact_views"),
    _entry("ColorJitter", "color", "CPU Tensor", "brightness", "color.jitter.fixed_half_brightness"),
    _entry("Grayscale", "color", "CPU Tensor", "num_output_channels", "color.grayscale.luminance"),
    _entry("RandomAdjustSharpness", "color", "CPU Tensor", "sharpness_factor, p", "color.adjust_sharpness.identity_factor"),
    _entry("RandomAutocontrast", "color", "CPU Tensor", "p", "color.autocontrast.disabled_identity"),
    _entry("RandomChannelPermutation", "color", "CPU Tensor", "channel count", "color.channel_permutation.bijection"),
    _entry("RandomEqualize", "color", "CPU Tensor", "p", "color.equalize.disabled_identity"),
    _entry("RandomGrayscale", "color", "CPU Tensor", "p", "color.random_grayscale.enabled_luminance"),
    _entry("RandomInvert", "color", "CPU Tensor", "p", "color.invert.enabled_complement"),
    _entry("RandomPhotometricDistort", "color", "CPU Tensor", "p", "color.photometric_distort.disabled_identity"),
    _entry("RandomPosterize", "color", "CPU Tensor uint8", "bits, p", "color.posterize.bitmask_reference"),
    _entry("RandomSolarize", "color", "CPU Tensor uint8", "threshold, p", "color.solarize.threshold_reference"),
    _entry("RGB", "color", "CPU Tensor RGB", "none", "color.rgb.rgb_passthrough"),
    _entry("ConvertImageDtype", "misc", "CPU Tensor", "dtype", "misc.convert_image_dtype.uint8_to_float"),
    _entry("GaussianBlur", "misc", "CPU Tensor", "kernel_size", "misc.gaussian_blur.unit_kernel_identity"),
    _entry("GaussianNoise", "misc", "CPU Tensor", "sigma, clip", "misc.gaussian_noise.zero_sigma_identity"),
    _entry("Identity", "misc", "CPU Tensor, tv_tensors.Image", "none", "misc.identity.value_and_type"),
    _entry("Lambda", "misc", "tv_tensors.Image with plain value", "lambd, types", "misc.lambda.type_selective"),
    _entry("LinearTransformation", "misc", "CPU Tensor", "transformation_matrix, mean_vector", "misc.linear_transformation.exact_formula"),
    _entry("Normalize", "misc", "CPU Tensor", "mean, std", "misc.normalize.exact_formula"),
    _entry("SanitizeBoundingBoxes", "misc", "BoundingBoxes, labels", "min_size, min_area", "misc.sanitize_bboxes.filters_invalid_and_labels"),
    _entry("SanitizeKeyPoints", "misc", "KeyPoints", "canvas_size", "misc.sanitize_keypoints.filters_outside"),
    _entry("ToDtype", "misc", "CPU Tensor", "dtype, scale", "misc.to_dtype.scale_and_cast"),
    _entry("CutMix", "augmentation", "CPU image batch and one-hot labels", "num_classes", "augmentation.cutmix.batch_label_invariants", "CPU batch"),
    _entry("JPEG", "augmentation", "CPU uint8 image batch", "quality", "augmentation.jpeg.shape_dtype_range"),
    _entry("MixUp", "augmentation", "CPU image batch and one-hot labels", "num_classes", "augmentation.mixup.convex_and_labels"),
    _entry("RandomErasing", "augmentation", "CPU Tensor", "p, scale, ratio, value", "augmentation.random_erasing.erases_pixels"),
    _entry("AugMix", "auto_augmentation", "CPU Tensor RGB", "severity", "auto_augmentation.augmix.valid_output"),
    _entry("AutoAugment", "auto_augmentation", "CPU Tensor RGB", "policy", "auto_augmentation.auto_augment.valid_output"),
    _entry("RandAugment", "auto_augmentation", "CPU Tensor RGB", "num_ops, magnitude", "auto_augmentation.rand_augment.valid_output"),
    _entry("TrivialAugmentWide", "auto_augmentation", "CPU Tensor RGB", "num_magnitude_bins", "auto_augmentation.trivial.valid_output"),
    _entry("Compose", "container", "CPU Tensor", "transforms order", "container.compose.ordered_application"),
    _entry("RandomApply", "container", "CPU Tensor", "transforms, p", "container.random_apply.extreme_probabilities"),
    _entry("RandomChoice", "container", "CPU Tensor", "transforms, p", "container.random_choice.one_hot_selection"),
    _entry("RandomOrder", "container", "CPU Tensor", "transforms", "container.random_order.permutation_membership"),
    _entry("ClampBoundingBoxes", "meta", "BoundingBoxes", "clamping_mode", "meta.clamp_bboxes.within_canvas"),
    _entry("ClampKeyPoints", "meta", "KeyPoints", "canvas_size", "meta.clamp_keypoints.within_canvas"),
    _entry("ConvertBoundingBoxFormat", "meta", "BoundingBoxes", "format", "meta.convert_bboxes.exact_format_math"),
    _entry("SetClampingMode", "meta", "BoundingBoxes", "clamping_mode", "meta.set_clamping_mode.attribute_only"),
    _entry("PILToTensor", "type_conversion", "PIL RGB/L", "none", "type_conversion.pil_to_tensor.values"),
    _entry("ToImage", "type_conversion", "CPU Tensor", "none", "type_conversion.to_image.wraps_without_changes"),
    _entry("ToPILImage", "type_conversion", "CPU Tensor uint8", "mode", "type_conversion.to_pil_image.values"),
    _entry("ToPureTensor", "type_conversion", "tv_tensors.Image", "none", "type_conversion.to_pure_tensor.unwraps"),
    _entry("UniformTemporalSubsample", "temporal", "CPU video Tensor", "num_samples", "temporal.uniform_subsample.frame_provenance"),
    _entry("ToTensor", "deprecated", "PIL RGB/L", "none", "deprecated.to_tensor.pil_conversion"),
)


def validate_inventory() -> dict[str, int]:
    from .properties import PROPERTIES

    counts = {name: sum(entry.group == name for entry in ENTRIES) for name, _ in GROUPS}
    expected = dict(GROUPS)
    if counts != expected or len(ENTRIES) != sum(expected.values()):
        raise RuntimeError(f"inventory count mismatch: {counts} != {expected}")
    for entry in ENTRIES:
        for property_id in entry.properties:
            if property_id not in PROPERTIES:
                raise RuntimeError(f"{entry.name}: missing property {property_id}")
            property_ = PROPERTIES[property_id]
            if property_.transform != entry.name or property_.group != entry.group:
                raise RuntimeError(f"{entry.name}: property mapping mismatch for {property_id}")
    if len({entry.name for entry in ENTRIES}) != len(ENTRIES):
        raise RuntimeError("duplicate public names in inventory")
    return counts


def validate_runtime() -> None:
    import torchvision
    from torchvision.transforms import v2

    if torchvision.__version__.split("+")[0] != "0.29.1":
        raise RuntimeError(f"expected torchvision 0.29.1, got {torchvision.__version__}")
    missing = [entry.name for entry in ENTRIES if not callable(getattr(v2, entry.name, None))]
    if missing:
        raise RuntimeError(f"not callable in installed v2: {missing}")


def rows() -> list[dict[str, object]]:
    return [asdict(entry) for entry in ENTRIES]
