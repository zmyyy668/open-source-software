# RandomResize 文档契约与等值范围候选

## 结果

正式运行中，`geometry.random_resize.square_in_range` 收缩到 `(h=1, w=2, min_size=2, max_size=3)`：文档描述按 `uniform_sample(min,max)` 采样标量 `size`，并令输出宽、高都等于 `size`；实测输出为 `(1, 2, 4)`，不是方形。`geometry.random_resize.equal_bounds` 收缩到 `(h=1, w=1, size=1)`：`min_size == max_size == 1` 时在 `torch.randint(self.min_size, self.max_size, ())` 抛出 `RuntimeError: random_ expects 'from' to be less than 'to'`。

独立脚本 [repro.py](repro.py) 不导入本项目代码、不依赖 Hypothesis；在 torchvision 0.29.1、0.29.2 和 nightly 0.30.0.dev20261227 上均复现两项现象，日志为 [repro-0.29.1.txt](repro-0.29.1.txt)、[repro-0.29.2.txt](repro-0.29.2.txt) 与 [repro-nightly.txt](repro-nightly.txt)。稳定版验证使用同一 Python 3.14.4 和 torch 2.14.1+cpu；nightly 与稳定版包放入独立目标目录，通过 `PYTHONPATH` 选择，不污染锁定环境。

## 契约核对与分类

- v0.29.1 `RandomResize.__init__` 文档写的是 `size = uniform_sample(min_size, max_size)`、`output_width = size`、`output_height = size`；参数没有声明 `min_size < max_size` 的前提。
- 上游 `test/test_transforms_v2.py::TestRandomResize::test_make_params` 明确断言 `len(params["size"]) == 1` 且 `min_size <= size < max_size`。因此保留长宽比的单元素尺寸列表和半开区间是有测试保护的既有行为，不能把“非方形输出”直接认定为未实现的功能回归；可确认的是公开文档与实现/测试不一致。
- 等值端点下，实现没有给出参数约束，而是深入 `torch.randint` 抛出运行时错误。这是公开边界上的可复现功能/校验问题，但合理的修复方向取决于维护者对 `[min,max]` 还是 `[min,max)` 的意图，以及是否允许等值标签，需要上游先决定。
- 截至验证时，在 `pytorch/vision` 的 Issue/PR 检索中未找到报告该 `RandomResize` 文档/等值端点问题的现有条目；相关的历史 PR #6561（移植 `RandomResize`）和 #7303（文档）不是本问题报告。

## 处置

已按官方 bug 模板（`🐛 Describe the bug` / `Versions`）提交英文 Issue：[pytorch/vision#9811](https://github.com/pytorch/vision/issues/9811)。报告草稿为 [issue-draft.md](issue-draft.md)。因为上游测试保护了与文档不同的行为，本记录把它列为**文档契约不一致 + 等值参数边界缺陷候选**，而不是宣称已确认的新功能回归；未提交改变既有输出语义的猜测性修复 PR。只有在取得上游对契约的确认后，才适合继续提交“修正文档”或“增加明确参数校验”的关联 PR。
