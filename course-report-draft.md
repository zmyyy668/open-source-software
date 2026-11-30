# 基于 Python AST 的 TorchVision 图像变换 API 演化分析

开源软件基础课程大作业报告初稿

## 摘要

图像变换库的接口演化可能导致相同调用在升级后产生不同的预处理结果。本作业设计了一个基于 Python 抽象语法树的静态分析工具，提取 TorchVision `transforms.v2` 的公开变换类构造参数。从 `v0.15.2`、`v0.16.2`、`v0.17.2` 三个 Git 标签的源码中摘取八个类的相关声明，共提取 93 条参数记录，并用官方文档复核。相邻版本比较发现 `Resize` 和 `RandomResizedCrop` 的 `antialias` 默认值在 `v0.17.2` 中为 `True`，前一个样本 `v0.16.2` 中为 `'warn'`。使用 TorchVision 0.26.0 在 CPU 上缩放合成棋盘格，切换抗锯齿选项后 20 个输出像素全部变化，最大绝对差为 0.3766。

**关键词**　TorchVision、抽象语法树、API 演化、图像预处理

## Abstract

Changes in a library interface can alter the preprocessing output of existing code. This project uses Python AST to extract 93 constructor parameter records from source excerpts of eight public TorchVision `transforms.v2` classes in tags `v0.15.2`, `v0.16.2`, and `v0.17.2`. The official documentation serves as a cross-check. The `antialias` defaults for `Resize` and `RandomResizedCrop` change from `'warn'` in `v0.16.2` to `True` in `v0.17.2`. A separate CPU experiment with TorchVision 0.26.0 shows that switching antialiasing changes all 20 output pixels of a downsampled checkerboard, with a maximum absolute difference of 0.3766 on the `[0, 1]` scale.

**Keywords**　TorchVision, abstract syntax tree, API evolution, image preprocessing

## 1 引言与需求分析

TorchVision 的变换接口用于图像分类、目标检测与分割等任务。`transforms.v2` 提供的变换可处理图像、检测框和掩码等输入。在依赖升级时，构造函数是否还接受相同的参数，以及省略参数时行为是否变化，都是维护预处理代码时需要核对的问题。[1]

本项目选择 `CenterCrop`、`Pad`、`RandomAffine`、`RandomCrop`、`RandomHorizontalFlip`、`RandomResizedCrop`、`RandomRotation` 和 `Resize`。工具需接受多个按版本排序的源码输入，定位公开类的构造函数，并导出参数名称、类型类别、顺序、必填状态、默认值和来源位置。这里的参数类别指仅限位置、位置或关键字、仅限关键字及可变参数等调用形式。

## 2 总体设计

工具以命令行方式运行。读入层接收本地检出目录或 ZIP 压缩包，AST 层从 `torchvision/transforms/v2/__init__.py` 解析显式导出，找到变换类和构造函数。对缺少直接构造函数的类，沿受支持的单一命名基类解析继承。来源与分析结果共同存放在签名清单中。

差异检查先对齐同名类，再按同名参数比较，并按相邻版本输出变化。参数位置变化由两版共有参数的相对顺序判定。这样在已有参数前新增一个参数时，原有参数整体移动一格，仍然可以辨认它们之间的顺序是否改变。

## 3 工具实现

`compare_transforms.py` 使用 `ast.parse` 取得模块结构，读取类与函数节点。它把位置参数的默认值按右对齐分配到对应参数，再独立处理仅限关键字参数及其默认值。`ast.unparse` 把默认表达式还原为文本，保留显式默认值 `None` 和必填参数之间的差别。[2]

`signatures.csv` 是逐参数清单，`api-diff.csv` 是相邻版本变化清单，`source-index.csv` 把每个构造函数链接到固定 Git 提交和源码行号。文档对照结果另有 `document-source-index.csv`。分析覆盖所选类的构造接口及源码中的默认表达式。动态导出、类型注解变化和实现行为变化可通过其他方式研究。

## 4 测试与结果

### 4.1 工具功能验证

| 测试 | 验证内容 | 结果 |
| --- | --- | --- |
| ZIP 输入与继承 | 显式导出、别名、基类构造函数和五种参数形式 | 通过 |
| 差异规则 | 类和参数的增删、默认值变化、参数类别和相对顺序 | 通过 |
| 命令行路径 | 从两个输入生成签名和差异 CSV，并校验字段内容 | 通过 |
| 错误处理 | 输入缺少包入口时退出并保留清晰错误信息 | 通过 |

另在本机 TorchVision 0.26.0 安装目录上运行提取器，八个目标类均可读取。`RandomHorizontalFlip` 的构造函数解析到 `_RandomApplyTransform`，为继承路径提供了真实源码验证。

### 4.2 历史接口对比

历史分析输入来自三个 Git 提交的 `_geometry.py`、`_transform.py` 和包入口。此次提取保留所选类的构造函数原始声明和行号，并用最小类体表示所需继承路径。八个类在每个版本各得到 31 条参数记录，共 93 条，参数值与官方文档复核结果一致。静态比较发现两处相同方向的默认值变化。[3–5、8–10]

| 版本跨度 | 变换 | 参数 | 旧签名默认值 | 新签名默认值 |
| --- | --- | --- | --- | --- |
| `v0.16.2` 到 `v0.17.2` | `RandomResizedCrop` | `antialias` | `'warn'` | `True` |
| `v0.16.2` 到 `v0.17.2` | `Resize` | `antialias` | `'warn'` | `True` |

旧签名中的 `'warn'` 是源码层面的默认表达式。0.16 的 `Resize` 文档说明旧版默认行为按 `None` 处理，对 Tensor 相当于关闭抗锯齿。0.17 的签名和说明都采用 `True`。这项变更让显式设置 `antialias` 成为维护预处理行为的一个具体手段。[6–7]

### 4.3 Resize 的 CPU 对照实验

实验固定输入为 `1×11×13` 的 `float32` 棋盘格，像素为 0 或 1。使用 CPU 的双线性 `Resize`，输出尺寸设为 `4×5`，分别运行省略参数、显式传入 `False`、`True` 和 `None` 四种情况。环境为 Python 3.12.14、PyTorch 2.11.0+cu128、TorchVision 0.26.0+cu128，输入和输出均位于 CPU。

| 指标 | 实测结果 |
| --- | --- |
| 默认输出与 `True` 一致 | 是 |
| `None` 输出与 `False` 一致 | 是 |
| `True` 与 `False` 的不同像素数 | 20 / 20 |
| 最大绝对像素差，像素值范围 `[0, 1]` | 0.3766 |
| 平均绝对像素差，像素值范围 `[0, 1]` | 0.1300 |

该实验在同一环境中隔离了一个参数的影响。棋盘格含有高频交替结构，测试结论限定在设置的图像、尺寸和插值模式。历史版本中的默认行为通过官方文档核验，跨版本同环境的数值对照仍可作为后续补充。

### 4.4 水平翻转的属性模糊测试

使用 TorchVision 0.26.0，在 CPU 上测试 `RandomHorizontalFlip(p=1)` 对同一结构中的图像、`XYXY` 检测框和实例掩码的同步变换。[11] 采用 Python 标准库 `random` 生成输入，以种子 42、123、2026 各生成 96 个样例，另加入 9 个定向边界样例。输入为三通道 `uint8` 图像，尺寸范围为高 1–24、宽 1–32。每个样例含 0–5 个画布内有效整数检测框，每个掩码由对应框覆盖的像素构造。

每个样例检查三项属性。翻转一次后，图像列应倒序，检测框横坐标应变为 `(W-x_max, W-x_min)`，掩码应与独立构造的预期镜像坐标一致。翻转两次后，三种数据应恢复原值。两次调用结束后，输入本身应保持原值。测试同时检查检测框坐标格式和画布尺寸。

| 统计项 | 样例数 |
| --- | ---: |
| 随机样例 / 定向样例 | 288 / 9 |
| 执行 / 通过 | 297 / 297 |
| 奇数宽度 / 偶数宽度 | 158 / 139 |
| 至少含一个贴边框 | 214 |
| 至少含一个单像素框 | 30 |
| 空标注 | 43 |
| 多框 | 195 |

覆盖项可以重叠。相同种子复跑得到一致的结果文件，单样例 `42:3` 回放通过。用一个始终返回原输入的测试替身模拟错误实现时，单次翻转断言成功报错，说明这项断言可以识别不执行翻转的情况。本轮没有观察到可复现的上游功能缺陷，结论限于本机版本和测试覆盖的输入。生成脚本为 [fuzz_horizontal_flip.py](fuzz_horizontal_flip.py)，完整环境信息、覆盖计数和样例集指纹见 [flip-fuzz-cpu.json](evidence/flip-fuzz-cpu.json)。

```text
python fuzz_horizontal_flip.py --output evidence/flip-fuzz-cpu.json
python fuzz_horizontal_flip.py --case 42:3
```

## 5 结论

静态分析器能够生成可追溯的构造参数清单与相邻版本差异。三个标签的样本中，两处变化集中在缩放相关变换的 `antialias` 默认值。CPU 试验给出了这一类改变影响像素输出的实例。水平翻转测试为图像、检测框和掩码建立了可回放的属性检查，297 个合法输入样例均通过。

## 参考文献

1. [TorchVision 0.16 图像变换文档](https://docs.pytorch.org/vision/0.16/transforms.html)
2. [Python AST 标准库文档](https://docs.python.org/3/library/ast.html)
3. [TorchVision 0.15 几何变换源码展示](https://docs.pytorch.org/vision/0.15/_modules/torchvision/transforms/v2/_geometry.html)
4. [TorchVision 0.16 几何变换源码展示](https://docs.pytorch.org/vision/0.16/_modules/torchvision/transforms/v2/_geometry.html)
5. [TorchVision 0.17 几何变换源码展示](https://docs.pytorch.org/vision/0.17/_modules/torchvision/transforms/v2/_geometry.html)
6. [TorchVision 0.16 Resize](https://docs.pytorch.org/vision/0.16/generated/torchvision.transforms.v2.Resize.html)
7. [TorchVision 0.17 Resize](https://docs.pytorch.org/vision/0.17/generated/torchvision.transforms.v2.Resize.html)
8. [TorchVision v0.15.2 几何变换源码](https://github.com/pytorch/vision/blob/fa99a5360fbcd1683311d57a76fcc0e7323a4c1e/torchvision/transforms/v2/_geometry.py)
9. [TorchVision v0.16.2 几何变换源码](https://github.com/pytorch/vision/blob/c6f39778e636ec40a69bdbc74386818c57a65af3/torchvision/transforms/v2/_geometry.py)
10. [TorchVision v0.17.2 几何变换源码](https://github.com/pytorch/vision/blob/c1d70fe1aa3f37ecdc809311f6c238df900dfd19/torchvision/transforms/v2/_geometry.py)
11. [TorchVision 0.26 目标检测和分割变换示例](https://docs.pytorch.org/vision/0.26/auto_examples/transforms/plot_transforms_e2e.html)
