# LibCST 版 TorchVision `transforms.v2` 构造签名分析

本目录对应“libcst/z3 升级”方向：把仓库原有的 AST 构造签名分析移植到 LibCST。它是独立新增模块，不修改仓库已有文件；命令行参数、CSV 字段、排序和取值口径与原分析器一致，可直接替换使用。本模块只做静态分析，不导入或执行被分析的 TorchVision 源码。

## 文件清单

| 文件 | 内容 |
| --- | --- |
| `analyze_transforms_cst.py` | 基于 LibCST 的独立分析器，提供 `Sources`、`analyze`、`inventory`、`compare` 和命令行入口 |
| `verify_against_ast.py` | 自动对照脚本：在同一输入上运行原 AST 分析器与 LibCST 分析器，比较结果行及生成的 CSV 字节 |
| `test_analyze_transforms_cst.py` | 13 项单元测试，覆盖符号解析、全部参数种类、规范化默认值、CLI、异常处理和对照报告 |
| `requirements.txt` | 唯一直接依赖：`libcst==1.10.0` |
| `evidence/signatures.csv` | LibCST 从三个真实发行版 ZIP 提取的 93 条参数记录 |
| `evidence/api-diff.csv` | 上述记录经 LibCST 版比较器得到的 2 条相邻版本差异 |
| `evidence/parity-report.json` | 原 AST 基线与 LibCST 版的逐行一致性、CSV 哈希、环境和输入归档信息 |
| `evidence/test-run.txt` | 单元测试记录 |

## 安装与运行

需要 Python 3.10 或更新版本。三个版本的源码来自官方发行页的 `Source code (zip)`，下载后按时间先后传给 `--source`，等号左侧是任意版本标签，右侧是本地路径。

```powershell
python -m pip install -r libcst_extension/requirements.txt
python libcst_extension/analyze_transforms_cst.py `
    --source v0.15.2=vision-0.15.2.zip `
    --source v0.16.2=vision-0.16.2.zip `
    --source v0.17.2=vision-0.17.2.zip `
    --out-dir libcst_extension/evidence
python libcst_extension/verify_against_ast.py `
    --source v0.15.2=vision-0.15.2.zip `
    --source v0.16.2=vision-0.16.2.zip `
    --source v0.17.2=vision-0.17.2.zip `
    --output libcst_extension/evidence/parity-report.json
python -m unittest discover -s libcst_extension -p "test_*.py" -v
```

`--source` 同样接受本地解压后的仓库检出目录。`--out-dir` 默认仍为 `evidence`，CSV 使用与原分析器相同的 UTF-8 BOM 和 `\n` 换行。

## LibCST 实现口径

- **输入隔离**：`Sources` 从目录或 ZIP 中只收集 `torchvision/transforms/v2` 下的 `.py` 文件；归档中的重复包树、缺失入口或模块越界均报错。ZIP 中的 PEP 263 编码声明和普通源码文件均按原编码读取。
- **符号解析**：从包入口 `__init__.py` 的显式 `from … import …`、模块内简单别名赋值和直接类定义反向查找绑定，支持相对导入层级及 `import X as Y` 别名。找不到导出的私有名字会被忽略，未解析的重导出会报错。
- **构造函数**：取类中最后一个同步 `def __init__`；不存在时只沿唯一的命名基类递归解析，并对循环继承、缺失基类及不支持的继承形式给出 `SourceError`。异步 `def` 不属于原有 AST 口径，因此不作为同步构造函数。
- **参数清单**：按位置或关键字、仅限位置、仅限关键字、可变位置和可变关键字分类；跳过第一个位置参数（实例接收者），裸 `*` 不产生参数，`*args` 和 `**kwargs` 的 `required` 固定为 `false`。位置从 1 开始。
- **来源行号**：用 LibCST `MetadataWrapper` 和 `PositionProvider` 定位 `__init__` 名称，报告与 `def` 同一行的 1 起始行号，等价于原分析器的 `ast.FunctionDef.lineno`。
- **默认值文本**：从 LibCST 表达式节点递归还原。数字统一为十进制表示、字符串采用 `repr`、二元运算补空格、元组始终带括号、调用参数按位置/解包/关键字排列，使真实输入上的文本与原 `ast.unparse` 一致。常见字面量、容器、属性、调用、下标、算术/布尔/比较/条件表达式均有规则；更少见的表达式保留 CST 原文作为回退。
- **差异规则**：沿用原口径，按同名类、同名参数比较增删、参数种类、必填状态、默认值及共有参数相对顺序；同一参数多项变化时逐项输出。

静态范围仍限定为所选八个类的构造接口。类型注解、动态导出、实现语义和运行时行为不在本模块范围内；这些边界与原 AST 分析器相同。对于原分析器未规范化的罕见默认表达式或多余括号，LibCST 回退路径可能保留源码拼写，因此“逐字节一致”的结论限定于下列三个实测发行版和测试覆盖的表达式。

## 真实发行版实测

输入为从以下官方发布页取得并校验过的完整源码 ZIP（GitHub 会为标签动态打包，本机下载文件的字节数和 SHA-256 已固定在对照报告中）：

- TorchVision [v0.15.2](https://github.com/pytorch/vision/releases/tag/v0.15.2)，Git 提交 `fa99a5360fbcd1683311d57a76fcc0e7323a4c1e`
- TorchVision [v0.16.2](https://github.com/pytorch/vision/releases/tag/v0.16.2)，Git 提交 `c6f39778e636ec40a69bdbc74386818c57a65af3`
- TorchVision [v0.17.2](https://github.com/pytorch/vision/releases/tag/v0.17.2)，Git 提交 `c1d70fe1aa3f37ecdc809311f6c238df900dfd19`

在 Python 3.12.13、LibCST 1.10.0 下，LibCST 与仓库原 AST 分析器对真实源码得到的结果如下：

| 检查项 | 原 AST 基线 | LibCST 版 | 结论 |
| --- | ---: | ---: | --- |
| 三版参数清单行数 | 93 | 93 | 每行逐字段一致 |
| 相邻版本差异行数 | 2 | 2 | 每行逐字段一致 |
| `signatures.csv` SHA-256 | `0ba93048…66b68` | `0ba93048…66b68` | 两文件字节级一致 |
| `api-diff.csv` SHA-256 | `50870c6c…fe66ea` | `50870c6c…fe66ea` | 两文件字节级一致 |

`evidence/parity-report.json` 记录了完整哈希、输入归档的字节数/SHA-256、Python 与 LibCST 版本以及不一致列表（本次为空，`"passed": true`）。三个版本各 31 条记录，结论与原报告相同：从 `v0.16.2` 到 `v0.17.2`，`RandomResizedCrop.antialias` 和 `Resize.antialias` 的默认表达式由 `'warn'` 变为 `True`；输出位置见 `evidence/signatures.csv` 的 `source_path` 与 `source_line` 列。

独立运行测试：

```text
python -m unittest discover -s libcst_extension -p "test_*.py" -v
Ran 13 tests
OK
```

完整运行输出见 `evidence/test-run.txt`。测试使用临时目录与合成源码包，不依赖联网、邻近仓库或安装 PyTorch。实现只依赖 LibCST，`verify_against_ast.py` 额外复用仓库里的原分析器作为对照基线。
