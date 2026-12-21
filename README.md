# 开源软件演化分析

本仓库包含两项可分别复现的研究。所有命令均在仓库根目录执行。

- [TorchVision 图像变换 API 演化分析](#基于-python-ast-的-torchvision-图像变换-api-演化分析) · [报告初稿](course-report-draft.md) · [实验记录](evidence/)
- [RepoLens 仓库维护热点分析](REPOLENS.md) · [离线看板](demo/index.html) · [课程报告](report.html) · [分工与提交教程](TEAM.md)

克隆仓库后用浏览器打开 HTML 文件。运行 `python -m unittest -v` 可检查两个模块的标准库测试。

# 基于 Python AST 的 TorchVision 图像变换 API 演化分析

课程作业分析 TorchVision `transforms.v2` 在 `v0.15.2`、`v0.16.2` 和 `v0.17.2` 的八个常用几何变换类，比较公开构造函数的参数、种类、顺序和默认值。分析阶段只读取 Python 源码，运行时实验使用独立环境。

## 运行静态分析

需要 Python 3.10 或以上版本，静态分析和单元测试使用标准库。每个 `--source` 接受一个仓库检出目录或官方发布页的 `Source code (zip)`，按时间先后传入。源码 ZIP 独立下载，提交中仅包含原创工具和分析证据。

| Git 标签 | Git 提交 | 官方发布页 |
| --- | --- | --- |
| `v0.15.2` | `fa99a5360fbcd1683311d57a76fcc0e7323a4c1e` | [TorchVision 0.15.2](https://github.com/pytorch/vision/releases/tag/v0.15.2) |
| `v0.16.2` | `c6f39778e636ec40a69bdbc74386818c57a65af3` | [TorchVision 0.16.2](https://github.com/pytorch/vision/releases/tag/v0.16.2) |
| `v0.17.2` | `c1d70fe1aa3f37ecdc809311f6c238df900dfd19` | [TorchVision 0.17.2](https://github.com/pytorch/vision/releases/tag/v0.17.2) |

```text
python compare_transforms.py --source v0.15.2=vision-0.15.2.zip --source v0.16.2=vision-0.16.2.zip --source v0.17.2=vision-0.17.2.zip --out-dir evidence
python -m unittest -v
```

`signatures.csv` 记录所有提取到的参数和构造函数源码行号。`api-diff.csv` 记录相邻版本差异，一个参数同时发生多种变化时有多行。参数重排按两版共同参数的相对次序比较。`required=true` 表示必填，`default=None` 表示源码显式默认值为 `None`。位置从 1 开始且跳过实例接收参数。CSV 使用适合 Excel 读入的 UTF-8 BOM。

分析范围由 `compare_transforms.py` 中的 `CLASSES` 固定。工具解析包入口的显式导出、同模块简单别名、直接定义和单一命名基类的构造函数。默认值以 AST 还原的表达式比较，类型注解、运行时动态导出和实现语义不在静态比较范围内。
