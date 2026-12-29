# 基于 Python AST 的 TorchVision 图像变换 API 演化分析

课程作业分析 TorchVision `transforms.v2` 在 `v0.15.2`、`v0.16.2` 和 `v0.17.2` 的八个常用几何变换类，比较公开构造函数的参数、种类、顺序和默认值。分析阶段只读取 Python 源码，运行时实验使用独立环境。

## 运行静态分析

需要 Python 3.10 或以上版本，静态分析和单元测试使用标准库。每个 `--source` 接受一个仓库检出目录或官方发布页的 `Source code (zip)`，按时间先后传入。源码 ZIP 独立下载，提交中仅包含原创工具和分析证据。

| Git 标签 | Git 提交 | 官方发布页 |
| --- | --- | --- |
| `v0.15.2` | `fa99a5360fbcd1683311d57a76fcc0e7323a4c1e` | [TorchVision 0.15.2](https://github.com/pytorch/vision/releases/tag/v0.15.2) |
| `v0.16.2` | `c6f39778e636ec40a69bdbc74386818c57a65af3` | [TorchVision 0.16.2](https://github.com/pytorch/vision/releases/tag/v0.16.2) |
| `v0.17.2` | `c1d70fe1aa3f37ecdc809311f6c238df900dfd19` | [TorchVision 0.17.2](https://github.com/pytorch/vision/releases/tag/v0.17.2) |

将三个源码 ZIP 放在仓库根目录，文件名与下方命令一致。分析结果写入 `repro-output/ast/`，仓库中的 `evidence/` 保留已提交的实验记录。

```text
python compare_transforms.py --source v0.15.2=vision-0.15.2.zip --source v0.16.2=vision-0.16.2.zip --source v0.17.2=vision-0.17.2.zip --out-dir repro-output/ast
python -m unittest -v test_compare_transforms
```

测试命令仅加载 `test_compare_transforms`，Python 标准库即可运行。测试自行生成临时源码样例，可在下载三个 ZIP 之前执行。

`signatures.csv` 记录所有提取到的参数和构造函数源码行号。`api-diff.csv` 记录相邻版本差异，一个参数同时发生多种变化时有多行。参数重排按两版共同参数的相对次序比较。`required=true` 表示必填，`default=None` 表示源码显式默认值为 `None`。位置从 1 开始且跳过实例接收参数。CSV 使用适合 Excel 读入的 UTF-8 BOM。

分析范围由 `compare_transforms.py` 中的 `CLASSES` 固定。工具解析包入口的显式导出、同模块简单别名、直接定义和单一命名基类的构造函数。默认值以 AST 还原的表达式比较，类型注解、运行时动态导出和实现语义不在静态比较范围内。

## 扩展模块的依赖与测试

以下命令从仓库根目录执行。运行时模块使用各自的 Python 环境，完整复现步骤和运行版本见模块文档。

Z3 测试会读取子进程的 UTF-8 输出。在 Windows PowerShell 中运行扩展测试前，可先执行 `$env:PYTHONUTF8 = "1"`，让父进程和子进程都使用 UTF-8。

| 模块 | 依赖 | 测试命令 |
| --- | --- | --- |
| [提交历史挖掘](evolution-extension/README.md) | Python 标准库和 Git。分析真实历史需要本地 Git 克隆，生成图表另需 `matplotlib`。 | `python -m unittest discover -s evolution-extension -v` |
| [LibCST 签名分析](libcst_extension/README.md) | `python -m pip install -r libcst_extension/requirements.txt` | `python -m unittest discover -s libcst_extension -v` |
| [Z3 几何变换符号验证](z3_extension/README.md) | `python -m pip install -r z3_extension/requirements.txt` | `python -m unittest discover -s z3_extension -v` |
| [跨版本差分测试](differential_testing/README.md) | PyTorch 和 TorchVision。完整测试使用 Python 3.14.4、PyTorch 2.14.0+cpu、TorchVision 0.29.1+cpu 的快照基线。历史发行版各用独立的 CPU 环境。 | `python -m unittest discover -s differential_testing -v` |
| [TorchVision v2 属性模糊测试](torchvision_v2_fuzz/README.md) | Python 3.14.4、PyTorch、TorchVision 和 Hypothesis。使用 `python -m pip install -r torchvision_v2_fuzz/requirements-lock.txt` 安装 CPU 环境。 | `python -m torchvision_v2_fuzz.test_harness -v` |
| [图像与标注联合回归](joint_geometry/README.md) | PyTorch 2.14.1+cpu、TorchVision 0.29.1+cpu。复用属性模糊测试的锁定环境。 | `python -m unittest -v joint_geometry.test_regression` |

## v0.29.1 运行时功能模糊测试

独立的 [torchvision_v2_fuzz](torchvision_v2_fuzz/README.md) 模块以 TorchVision v0.29.1 的 62 个公开可调用具体 `transforms.v2` 类为固定分母，使用 Hypothesis 在 CPU 上验证几何、颜色、组合、元数据、类型转换、批级增强和时序性质。先完成 18 个几何类，再覆盖其余 44 个类；锁定环境、逐类结果、控制项和 `RandomResize` 候选处置见该模块文档。
