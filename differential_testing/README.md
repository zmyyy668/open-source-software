# 跨版本差分测试：同一批输入的语义回归套件

本目录对应“跨版本差分测试”方向：固定一批与版本无关的确定性输入，用固定随机种子跑一组变换配方，把每个输出做成可复现的“快照”（形状、统计量与原始字节 SHA-256），再对两份快照逐项 diff。它同时是一个**语义回归测试套件**——把某一版本的快照固化为基线后，任何行为变化都会在 diff 或单元测试中暴露。

本模块只在真实安装的 torch/torchvision 上运行，不依赖联网，也不修改仓库已有文件。

## 文件清单

| 文件 | 内容 |
| --- | --- |
| `cross_version_diff.py` | 差分测试框架，提供确定性输入、变换配方、`build_snapshot`/`signature`/`diff_snapshots`/`pixelwise_max_abs_diff` 与命令行入口 |
| `test_cross_version_diff.py` | 13 项单元测试，覆盖快照确定性、黄金基线回归、antialias 差异命中、非敏感配方不变、报告数值复现、签名稳定性、CLI、同参数逐像素对照、输出元数据变化和原生默认值快照 |
| `requirements.txt` | 无新增 pip 依赖（运行依赖任意已安装的 torch/torchvision） |
| `evidence/snapshot-antialias-none.json` | 代表 v0.16.2 语义（`antialias=None`）的完整快照 |
| `evidence/snapshot-antialias-true.json` | 代表 v0.17.2 及之后语义（`antialias=True`）的完整快照，兼作黄金基线 |
| `evidence/diff-antialias-none-vs-true.json` | 两份快照的逐项差异与逐像素最大绝对差 |
| `evidence/native-default/` | 两个历史发行版的原生默认快照及实际输出差分报告 |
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

## 两个历史发行版的原生默认值对照

在两个独立的 Windows x64 CPU 环境中安装对应的 PyTorch 和 TorchVision。实验使用 Python 3.11.18、NumPy 1.26.4 和 Pillow 11.3.0。下面从仓库根目录运行 PowerShell 命令。

```powershell
py -3.11 -m venv .venv-tv016
py -3.11 -m venv .venv-tv017
.\.venv-tv016\Scripts\python.exe -m pip install torch==2.1.2+cpu torchvision==0.16.2+cpu --index-url https://download.pytorch.org/whl/cpu
.\.venv-tv017\Scripts\python.exe -m pip install torch==2.2.2+cpu torchvision==0.17.2+cpu --index-url https://download.pytorch.org/whl/cpu
.\.venv-tv016\Scripts\python.exe -m pip install numpy==1.26.4 pillow==11.3.0
.\.venv-tv017\Scripts\python.exe -m pip install numpy==1.26.4 pillow==11.3.0
.\.venv-tv016\Scripts\python.exe differential_testing/cross_version_diff.py --snapshot differential_testing/evidence/native-default/torchvision-0.16.2.json
.\.venv-tv017\Scripts\python.exe differential_testing/cross_version_diff.py --snapshot differential_testing/evidence/native-default/torchvision-0.17.2.json
.\.venv-tv017\Scripts\python.exe differential_testing/cross_version_diff.py --diff differential_testing/evidence/native-default/torchvision-0.16.2.json differential_testing/evidence/native-default/torchvision-0.17.2.json
```

`--snapshot PATH` 只运行当前安装版本，构造缩放变换时省略 `antialias`，其余配方保持固定。0.16.2 会发出默认行为变更提示。快照记录实际安装版本、构造函数的默认值、各配方使用的种子以及输入签名。比较两份原生快照时会核对输入签名。

实测两个环境的 3 张输入张量签名逐项一致。30 个配方与输入组合中有 **9 项输出变化、21 项完全相同**。变化集中在 `Resize`、`RandomResizedCrop` 和包含 `Resize` 的组合配方，输出尺寸和 dtype 均一致。两版的原生默认结果还分别与各自环境中显式传入 `False` 和 `True` 时逐项一致。比较按输出字节、尺寸和 dtype 判断，表格中的统计量差值四舍五入到六位小数。

[0.16.2 快照](evidence/native-default/torchvision-0.16.2.json) · [0.17.2 快照](evidence/native-default/torchvision-0.17.2.json) · [跨版本差分报告](evidence/native-default/comparison.md)

## 生成升级兼容性报告

命令行工具只需 Python 3.10 或以上版本的标准库。它按版本关联 AST 差异表和两份原生默认值快照。从仓库根目录运行：

```text
python differential_testing/compatibility_report.py --api-diff evidence/tagged-source/api-diff.csv --before differential_testing/evidence/native-default/torchvision-0.16.2.json --after differential_testing/evidence/native-default/torchvision-0.17.2.json --out repro-output/compatibility-report.md
python -m unittest discover -s differential_testing -p "test_compatibility_report.py" -v
```

[生成示例](evidence/native-default/compatibility-report.md)列出了 2 项静态默认值变化及 9 项运行输出变化。报告将配方与其中使用的变换关联，并标记尚未关联的输出差异。

对于这次升级，显式传入 `antialias=False` 可作为保留旧输出的迁移设置。两个 CPU 环境中的对照显示，0.16.2 的原生结果与该版本显式传入 `False` 的结果一致，0.17.2 的原生结果与该版本显式传入 `True` 的结果一致。另一次[同环境参数对照](evidence/diff-antialias-none-vs-true.json)展示了切换抗锯齿对这些输入的影响。迁移后可用实际项目的输入核对输出。

## 输入批与配方

输入批为三个与版本无关的确定性张量（三通道 float32）：

- `checkerboard_11x13`：高频棋盘格（下采样时对 antialias 最敏感，对应报告实验输入）。
- `gradient_8x8`：平滑渐变。
- `pattern_16x20`：周期模式。

配方覆盖八个几何变换类，随机项统一在 `torch.manual_seed(0)` 下执行：`resize`、`randomresizedcrop`、`centercrop`、`randomcrop`、`randomhorizontalflip`、`randomverticalflip`、`pad`、`randomrotation`、`randomaffine`、`compose_flip_resize`。其中只有 resize 族（`resize`、`randomresizedcrop`、`compose_flip_resize`）受 antialias 影响，其余配方对 antialias 不敏感，用作“应保持不变”的对照。

## 同一环境显式切换 antialias 的结果

在 Python 3.14.4、torch 2.14.0+cpu、torchvision 0.29.1+cpu 下运行：

- 逐项 diff 命中的变化**只出现在 resize 族**（`resize`、`randomresizedcrop`、`compose_flip_resize`），其余 7 个配方全部不变，符合预期。
- `resize|checkerboard_11x13` 的逐像素最大绝对差为 **0.376587**，与报告 [course-report-draft.md](../course-report-draft.md) 4.3 节记录的 0.3766 一致，复现了 `antialias` 默认值变更对下采样输出的具体影响。

计算逐像素差时，两组参数按相同的随机序列执行，确保每个输入使用相同的裁剪位置。棋盘格的 `RandomResizedCrop` 最大绝对像素差为 **0.0875**。

完整逐项结果见 `evidence/diff-antialias-none-vs-true.json`，快照见 `evidence/snapshot-antialias-*.json`。`snapshot-antialias-true.json` 兼作语义回归基线：单元测试 `test_snapshot_matches_golden_baseline` 断言当前版本重跑结果与基线逐字节一致，未来若 torchvision 改变 resize 行为，该测试会失败以提示回归。

完整差分套件含 0.29.1 快照的精确基线比较，在对应基线环境运行。两个历史环境也可以分别运行原生快照相关测试，给同一条命令追加 `-k native -k different_input`。

```text
python -m unittest discover -s differential_testing -p "test_*.py" -v
Ran 13 tests
OK
```

完整输出见 `evidence/test-run.txt`。测试需要本机已安装 torch 与 torchvision，无其他依赖。

## 范围与边界

本模块做的是**输出级**差分：固定输入 + 固定种子的实际前向输出对比，不涉及源码、类型注解或动态导出。结论限定在列出的输入批与配方上；其它输入或配方下的差异需扩展 `INPUTS`/`RECIPES` 后重跑。旧版二进制的真实运行未在本机执行，`antialias=None` 是依据仓库静态分析结论对 v0.16.2 语义的参数化等价表示。
