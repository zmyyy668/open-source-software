# z3 符号等价性验证报告

工具：z3-solver 5.5.0，Python 3.14.4

| 编号 | 性质 | 期望 | 结果 | 反例 |
| --- | --- | --- | --- | --- |
| hflip_image_involution | 水平翻转两次恢复原列坐标（图像对合） | 成立 | 已证明 | — |
| vflip_image_involution | 垂直翻转两次恢复原行坐标（图像对合） | 成立 | 已证明 | — |
| hflip_vflip_commute | 水平翻转与垂直翻转组合可交换（两种顺序得到相同坐标） | 成立 | 已证明 | — |
| hflip_bbox_involution | 检测框水平翻转两次恢复原框（框对合） | 成立 | 已证明 | — |
| hflip_bbox_width_preserved | 检测框水平翻转保持框宽不变 | 成立 | 已证明 | — |
| hflip_bbox_validity | 合法检测框翻转后仍是合法检测框 | 成立 | 已证明 | — |
| centercrop_idempotent_size | CenterCrop 输出边长幂等（再裁一次结果不变） | 成立 | 已证明 | — |
| hflip_image_identity_negative | 反例演示：假设“水平翻转等于恒等”（有意写错，应被反例推翻） | 不成立 | 反例：W=2, x=1 | 有 |

合计 8 条：已证明 7 条，反例 1 条，期望结论全部命中：是。
