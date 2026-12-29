# 跨版本差分测试：同一批输入的语义回归套件

本目录对应“跨版本差分测试”方向：固定一批与版本无关的确定性输入，用固定随机种子跑一组变换配方，把每个输出做成可复现的“快照”（形状、统计量与原始字节 SHA-256），再对两份快照逐项 diff。它同时是一个**语义回归测试套件**——把某一版本的快照固化为基线后，任何行为变化都会在 diff 或单元测试中暴露。

本模块只在真实安装的 torch/torchvision 上运行，不依赖联网，也不修改仓库已有文件。

## 文件清单

| 文件 | 内容 |
| --- | --- |
| `cross_version_diff.py` | 差分测试框架，提供确定性输入、变换配方、`build_snapshot`/`signature`/`diff_snapshots`/`pixelwise_max_abs_diff` 与命令行入口 |
| `test_cross_version_diff.py` | 10 项单元测试，覆盖快照确定性、黄金基线回归、antialias 差异命中、非敏感配方不变、报告数值复现、签名稳定性、CLI、同参数逐像素对照和输出元数据变化 |
| `requirements.txt` | 无新增 pip 依赖（运行依赖任意已安装的 torch/torchvision） |
| `evidence/snapshot-antialias-none.json` | 代表 v0.16.2 语义（`antialias=None`）的完整快照 |
| `evidence/snapshot-antialias-true.json` | 代表 v0.17.2 及之后语义（`antialias=True`）的完整快照，兼作黄金基线 |
| `evidence/diff-antialias-none-vs-true.json` | 两份快照的逐项差异与逐像素最大绝对差 |
| `evidence/test-run.txt` | 单元测试记录 |

## 安装与运行

需要 Python 3.10 或更新版本，并已安装 torch 与 torchvision（版本不限——跨版本对照正是通过换版本运行同一脚本实现）：

```powershell
python differential_testing/cross_version_diff.py --out-dir differential_testing/evidence
python -m unittest discover -s differential_testing -p "test_*.py" -v
```

脚本默认生成 `antialias=None` 与 `antialias=True` 两份快照并 diff。也可以对比任意两份已保存的快照：

```powershell
python differential_testing/cross_version_diff.py --diff a.json b.json
```

## 为什么用 antialias 代表跨版本语义

本机只安装了 torchvision 0.29.1，无法执行 0.15/0.16/0.17 的二进制（旧版要求 Python ≤ 3.12）。仓库静态分析（`compare_transforms.py` 与 [course-report-draft.md](../course-report-draft.md)）已经定位到唯一一条真实的语义变更：从 `v0.16.2` 到 `v0.17.2`，`Resize` 与 `RandomResizedCrop` 的 `antialias` 默认值由 `'warn'` 变为 `True`。其中 `'warn'` 对 Tensor 输入等价于关闭抗锯齿（即 `None`）。

因此本模块把版本语义参数化：`antialias=None` 代表 v0.16.2 生效语义，`antialias=True` 代表 v0.17.2 及之后的语义。在同一安装版本上分别以两种语义运行同一批输入再 diff，即可**复现这次真实的历史语义变更**。若要跨二进制版本对照，只需在装有旧版 torchvision 的环境里运行同一脚本生成快照，再 `--diff`。

## 输入批与配方

输入批为三个与版本无关的确定性张量（三通道 float32）：

- `checkerboard_11x13`：高频棋盘格（下采样时对 antialias 最敏感，对应报告实验输入）。
- `gradient_8x8`：平滑渐变。
- `pattern_16x20`：周期模式。

配方覆盖八个几何变换类，随机项统一在 `torch.manual_seed(0)` 下执行：`resize`、`randomresizedcrop`、`centercrop`、`randomcrop`、`randomhorizontalflip`、`randomverticalflip`、`pad`、`randomrotation`、`randomaffine`、`compose_flip_resize`。其中只有 resize 族（`resize`、`randomresizedcrop`、`compose_flip_resize`）受 antialias 影响，其余配方对 antialias 不敏感，用作“应保持不变”的对照。

## 真实结果

在 Python 3.14.4、torch 2.14.0+cpu、torchvision 0.29.1+cpu 下运行：

- 逐项 diff 命中的变化**只出现在 resize 族**（`resize`、`randomresizedcrop`、`compose_flip_resize`），其余 7 个配方全部不变，符合预期。
- `resize|checkerboard_11x13` 的逐像素最大绝对差为 **0.376587**，与报告 [course-report-draft.md](../course-report-draft.md) 4.3 节记录的 0.3766 一致，复现了 `antialias` 默认值变更对下采样输出的具体影响。

计算逐像素差时，两组参数按相同的随机序列执行，确保每个输入使用相同的裁剪位置。棋盘格的 `RandomResizedCrop` 最大绝对像素差为 **0.0875**。

完整逐项结果见 `evidence/diff-antialias-none-vs-true.json`，快照见 `evidence/snapshot-antialias-*.json`。`snapshot-antialias-true.json` 兼作语义回归基线：单元测试 `test_snapshot_matches_golden_baseline` 断言当前版本重跑结果与基线逐字节一致，未来若 torchvision 改变 resize 行为，该测试会失败以提示回归。

独立运行测试：

```text
python -m unittest discover -s differential_testing -p "test_*.py" -v
Ran 10 tests
OK
```

完整输出见 `evidence/test-run.txt`。测试需要本机已安装 torch 与 torchvision，无其他依赖。

## 范围与边界

本模块做的是**输出级**差分：固定输入 + 固定种子的实际前向输出对比，不涉及源码、类型注解或动态导出。结论限定在列出的输入批与配方上；其它输入或配方下的差异需扩展 `INPUTS`/`RECIPES` 后重跑。旧版二进制的真实运行未在本机执行，`antialias=None` 是依据仓库静态分析结论对 v0.16.2 语义的参数化等价表示。
