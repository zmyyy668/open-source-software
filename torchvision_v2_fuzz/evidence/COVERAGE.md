# v0.29.1 62 类覆盖与正式运行结果

- 覆盖：62/62 个公开可调用具体变换名称
- 正式性质：68 条；通过 66，反例 2，运行器错误 0
- 预算为 Hypothesis 生成样例上限；`generated_calls` 是该性质判定主体的实际调用次数（含失败后的收缩重放），定向样例另计。
- 反例需要按候选处置记录解释；控制项不在本表和缺陷统计内。

| 组 | 公开名称 | 性质 | 结果 | 预算 | 实际调用 | 定向 |
| --- | --- | --- | --- | ---: | ---: | ---: |
| geometry | `CenterCrop` | `geometry.center_crop.centered_pixels` | pass | 300 | 300 | 0 |
| geometry | `ElasticTransform` | `geometry.elastic.zero_displacement_identity` | pass | 300 | 300 | 0 |
| geometry | `FiveCrop` | `geometry.five_crop.exact_views` | pass | 300 | 300 | 0 |
| geometry | `Pad` | `geometry.pad.constant_reference` | pass | 300 | 300 | 0 |
| geometry | `Pad` | `geometry.pad.boundary_constant` | pass | 1000 | 1000 | 3 |
| geometry | `RandomAffine` | `geometry.affine.zero_degrees_identity` | pass | 300 | 300 | 0 |
| geometry | `RandomCrop` | `geometry.random_crop.contiguous_pixels` | pass | 300 | 300 | 0 |
| geometry | `RandomHorizontalFlip` | `geometry.hflip.xyxy_mask_roundtrip` | pass | 300 | 300 | 0 |
| geometry | `RandomHorizontalFlip` | `geometry.hflip.boundary_xyxy_keypoints` | pass | 1000 | 1000 | 4 |
| geometry | `RandomIoUCrop` | `geometry.iou_crop.sanitized` | pass | 300 | 300 | 0 |
| geometry | `RandomIoUCrop` | `geometry.iou_crop.boundary_sanitized` | pass | 1000 | 1000 | 3 |
| geometry | `RandomPerspective` | `geometry.perspective.zero_distortion_identity` | pass | 300 | 300 | 0 |
| geometry | `RandomResize` | `geometry.random_resize.square_in_range` | counterexample | 300 | 22 | 0 |
| geometry | `RandomResize` | `geometry.random_resize.equal_bounds` | counterexample | 300 | 53 | 0 |
| geometry | `RandomResizedCrop` | `geometry.resized_crop.full_region_identity` | pass | 300 | 300 | 0 |
| geometry | `RandomRotation` | `geometry.rotation.zero_degrees_identity` | pass | 300 | 300 | 0 |
| geometry | `RandomShortestSize` | `geometry.shortest_size.exact_reference` | pass | 300 | 300 | 0 |
| geometry | `RandomVerticalFlip` | `geometry.vflip.xyxy_mask_roundtrip` | pass | 300 | 300 | 0 |
| geometry | `RandomVerticalFlip` | `geometry.vflip.boundary_xyxy_keypoints` | pass | 1000 | 1000 | 4 |
| geometry | `RandomZoomOut` | `geometry.zoom_out.fixed_side_shape` | pass | 300 | 300 | 0 |
| geometry | `Resize` | `geometry.resize.nearest_reference` | pass | 300 | 300 | 0 |
| geometry | `Resize` | `geometry.resize.boundary_nearest_reference` | pass | 1000 | 1000 | 4 |
| geometry | `ScaleJitter` | `geometry.scale_jitter.fixed_scale_square` | pass | 300 | 300 | 0 |
| geometry | `TenCrop` | `geometry.ten_crop.exact_views` | pass | 300 | 300 | 0 |
| color | `ColorJitter` | `color.jitter.fixed_half_brightness` | pass | 300 | 300 | 0 |
| color | `Grayscale` | `color.grayscale.luminance` | pass | 300 | 162 | 0 |
| color | `RandomAdjustSharpness` | `color.adjust_sharpness.identity_factor` | pass | 300 | 300 | 0 |
| color | `RandomAutocontrast` | `color.autocontrast.disabled_identity` | pass | 300 | 300 | 0 |
| color | `RandomChannelPermutation` | `color.channel_permutation.bijection` | pass | 300 | 300 | 0 |
| color | `RandomEqualize` | `color.equalize.disabled_identity` | pass | 300 | 300 | 0 |
| color | `RandomGrayscale` | `color.random_grayscale.enabled_luminance` | pass | 300 | 300 | 0 |
| color | `RandomInvert` | `color.invert.enabled_complement` | pass | 300 | 162 | 0 |
| color | `RandomPhotometricDistort` | `color.photometric_distort.disabled_identity` | pass | 300 | 300 | 0 |
| color | `RandomPosterize` | `color.posterize.bitmask_reference` | pass | 300 | 300 | 0 |
| color | `RandomSolarize` | `color.solarize.threshold_reference` | pass | 300 | 300 | 0 |
| color | `RGB` | `color.rgb.rgb_passthrough` | pass | 300 | 128 | 0 |
| misc | `ConvertImageDtype` | `misc.convert_image_dtype.uint8_to_float` | pass | 300 | 300 | 0 |
| misc | `GaussianBlur` | `misc.gaussian_blur.unit_kernel_identity` | pass | 300 | 300 | 0 |
| misc | `GaussianNoise` | `misc.gaussian_noise.zero_sigma_identity` | pass | 300 | 300 | 0 |
| misc | `Identity` | `misc.identity.value_and_type` | pass | 300 | 300 | 0 |
| misc | `Lambda` | `misc.lambda.type_selective` | pass | 300 | 300 | 0 |
| misc | `LinearTransformation` | `misc.linear_transformation.exact_formula` | pass | 300 | 90 | 2 |
| misc | `Normalize` | `misc.normalize.exact_formula` | pass | 300 | 300 | 0 |
| misc | `SanitizeBoundingBoxes` | `misc.sanitize_bboxes.filters_invalid_and_labels` | pass | 300 | 64 | 0 |
| misc | `SanitizeKeyPoints` | `misc.sanitize_keypoints.filters_outside` | pass | 300 | 81 | 0 |
| misc | `ToDtype` | `misc.to_dtype.scale_and_cast` | pass | 300 | 300 | 0 |
| augmentation | `CutMix` | `augmentation.cutmix.batch_label_invariants` | pass | 300 | 300 | 0 |
| augmentation | `JPEG` | `augmentation.jpeg.shape_dtype_range` | pass | 300 | 300 | 0 |
| augmentation | `MixUp` | `augmentation.mixup.convex_and_labels` | pass | 300 | 300 | 0 |
| augmentation | `RandomErasing` | `augmentation.random_erasing.erases_pixels` | pass | 300 | 300 | 0 |
| auto_augmentation | `AugMix` | `auto_augmentation.augmix.valid_output` | pass | 300 | 300 | 0 |
| auto_augmentation | `AutoAugment` | `auto_augmentation.auto_augment.valid_output` | pass | 300 | 147 | 0 |
| auto_augmentation | `RandAugment` | `auto_augmentation.rand_augment.valid_output` | pass | 300 | 300 | 0 |
| auto_augmentation | `TrivialAugmentWide` | `auto_augmentation.trivial.valid_output` | pass | 300 | 300 | 0 |
| container | `Compose` | `container.compose.ordered_application` | pass | 300 | 300 | 0 |
| container | `RandomApply` | `container.random_apply.extreme_probabilities` | pass | 300 | 300 | 0 |
| container | `RandomChoice` | `container.random_choice.one_hot_selection` | pass | 300 | 300 | 0 |
| container | `RandomOrder` | `container.random_order.permutation_membership` | pass | 300 | 300 | 0 |
| meta | `ClampBoundingBoxes` | `meta.clamp_bboxes.within_canvas` | pass | 300 | 162 | 0 |
| meta | `ClampKeyPoints` | `meta.clamp_keypoints.within_canvas` | pass | 300 | 81 | 0 |
| meta | `ConvertBoundingBoxFormat` | `meta.convert_bboxes.exact_format_math` | pass | 300 | 300 | 0 |
| meta | `SetClampingMode` | `meta.set_clamping_mode.attribute_only` | pass | 300 | 243 | 0 |
| type_conversion | `PILToTensor` | `type_conversion.pil_to_tensor.values` | pass | 300 | 128 | 0 |
| type_conversion | `ToImage` | `type_conversion.to_image.wraps_without_changes` | pass | 300 | 128 | 0 |
| type_conversion | `ToPILImage` | `type_conversion.to_pil_image.values` | pass | 300 | 128 | 0 |
| type_conversion | `ToPureTensor` | `type_conversion.to_pure_tensor.unwraps` | pass | 300 | 300 | 0 |
| temporal | `UniformTemporalSubsample` | `temporal.uniform_subsample.frame_provenance` | pass | 300 | 300 | 0 |
| deprecated | `ToTensor` | `deprecated.to_tensor.pil_conversion` | pass | 300 | 128 | 0 |
