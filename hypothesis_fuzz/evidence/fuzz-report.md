# hypothesis 模糊测试报告

hypothesis 6.179.0，torch 2.14.0+cpu，torchvision 0.29.1+cpu，每性质最多 200 个样例

| 编号 | 性质 | 期望 | 结果 | 反例 |
| --- | --- | --- | --- | --- |
| centercrop_size_idempotence | CenterCrop 输出尺寸与幂等 | 成立 | 未发现反例 | — |
| resize_size_samesize_identity | Resize 输出尺寸与同尺寸最近邻恒等 | 成立 | 未发现反例 | — |
| hflip_involution_image_bbox_mask | 水平翻转两次恢复图像/检测框/掩码 | 成立 | 未发现反例 | — |
| vflip_involution_image_bbox_mask | 垂直翻转两次恢复图像/检测框/掩码 | 成立 | 未发现反例 | — |
| randomcrop_size_fullcrop_identity | RandomCrop 输出尺寸与整图恒等 | 成立 | 未发现反例 | — |
| pad_size_zeropad_identity | Pad 输出尺寸与零填充恒等 | 成立 | 未发现反例 | — |
| randomrotation_zero_keeps_size | RandomRotation(0) 保持尺寸 | 成立 | 未发现反例 | — |
| randomaffine_identity_keeps_size | RandomAffine(0) 保持尺寸 | 成立 | 未发现反例 | — |
| randomresizedcrop_size | RandomResizedCrop 输出尺寸 | 成立 | 未发现反例 | — |
| hflip_identity_negative_control | 反例控制：错误断言水平翻转为恒等 | 不成立 | 反例：(1, 2) | 有 |

合计 10 条：未发现反例 9 条，反例 1 条，期望结论全部命中：是。
