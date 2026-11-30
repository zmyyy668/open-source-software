# 验证证据与来源

| 文件 | 内容 |
| --- | --- |
| `tagged-source/source-index.csv` | 三个 Git 标签、固定提交和 24 个构造函数的原始源码链接 |
| `tagged-source/signatures.csv` | 实际 Git 标签声明的 93 条 AST 参数记录 |
| `tagged-source/api-diff.csv` | 相邻 Git 标签中检测到的两条差异 |
| `document-source-index.csv` | 八个类在三个官方文档版本中的来源链接和文档文本行位置 |
| `signatures.csv` | 对官方文档展示的构造函数声明执行 AST 分析后的参数清单 |
| `api-diff.csv` | 对上表相邻版本执行程序比较的结果 |
| `resize-cpu.json` | 本机 TorchVision 0.26.0 的 CPU 实验，包含四种参数设置、差值指标和 `True`/`False` 输出像素 |
| `test-run.txt` | AST 分析器单元测试和本机 TorchVision 源码验证记录 |

`tagged-source` 是主结果。分析输入来自三个固定提交，保留选定的原始构造声明和 Git 文件行号，并用最小类体表示所需的导出和继承链。`source-index.csv` 指向每一处源码。官方文档的 `docs-0.15`、`docs-0.16`、`docs-0.17` 提供独立复核。文档表中的 `source_*` 是文档提取输入的位置，实际公开文档链接以 `document-source-index.csv` 为准。两套结果中，93 个参数的名称、类别、顺序、必填状态和默认值逐项一致。

此方法得到 93 条参数记录和两条默认值变化。`Resize` 和 `RandomResizedCrop` 的 `antialias` 在官方文档展示的 Python 签名中从 `'warn'` 变成 `True`。0.16 的 `Resize` 文档解释了默认运行行为按 `None` 处理，`None` 对 Tensor 等同于禁用抗锯齿。

实验在本机 TorchVision 0.26.0 的同一 CPU 环境显式切换参数，隔离抗锯齿选项对输出的影响。脚本也可以在匹配历史发行版的独立环境中分别运行。

```text
python -m unittest -v
python resize_experiment.py --output evidence/resize-cpu.json
```
