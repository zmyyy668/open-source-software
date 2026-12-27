# z3-solver 版 TorchVision 几何变换组合符号等价性验证

本目录对应“libcst/z3 升级”方向中的 z3 部分：把仓库里随机模糊测试（[fuzz_horizontal_flip.py](../fuzz_horizontal_flip.py)）得到的统计结论升级为**全称量化的符号证明**。它用 [z3-solver](https://github.com/Z3Prover/z3) 对 `transforms.v2` 中水平翻转、垂直翻转和中心裁剪的坐标变换建立整数算术模型，证明若干组合的代数性质（对合、可交换、宽度保持、有效性、幂等），并用一条故意写错的“翻转等于恒等”性质演示反例发现。

本模块只依赖 z3-solver，不导入也不执行被分析的 TorchVision 源码；模型与 TorchVision 实现语义的对应关系见下文。它是独立新增模块，不修改仓库已有文件。

## 文件清单

| 文件 | 内容 |
| --- | --- |
| `symbolic_equivalence.py` | 基于 z3 的独立验证器，提供坐标模型、`build_properties`、`run_property`、`run_all`、`build_report`、`write_report` 和命令行入口 |
| `test_symbolic_equivalence.py` | 6 项单元测试，覆盖全部性质证明、反例控制项、报告统计、Markdown 渲染与 CLI 输出 |
| `requirements.txt` | 唯一直接依赖：`z3-solver==5.5.0.0` |
| `evidence/verification-report.json` | 机器可读的逐条性质验证结果与汇总 |
| `evidence/verification-report.md` | 与 JSON 同源的人类可读 Markdown 报告 |
| `evidence/test-run.txt` | 单元测试记录 |

## 安装与运行

需要 Python 3.10 或更新版本。仅需安装 z3-solver：

```powershell
python -m pip install -r z3_extension/requirements.txt
python z3_extension/symbolic_equivalence.py --out-dir z3_extension/evidence
python -m unittest discover -s z3_extension -p "test_*.py" -v
```

脚本在标准输出打印 Markdown 表格，并把 `verification-report.json` 和 `verification-report.md` 写入 `--out-dir`（默认 `z3_extension/evidence`）。

## 坐标模型与 TorchVision 语义的对应

本模块只对“坐标”建立整数算术模型，不涉及插值和像素值。三者与 `transforms.v2` 的实现语义一一对应：

- **图像水平翻转**：`F.hflip` 沿宽度倒序排列，对 0 起始列索引 `x ∈ [0, W-1]`，映射为 `x ↦ W-1-x`。
- **图像垂直翻转**：`F.vflip` 沿高度倒序排列，对行索引 `y ∈ [0, H-1]`，映射为 `y ↦ H-1-y`。
- **XYXY 检测框水平翻转**：TorchVision 采用连续坐标约定 `[0, W]`，`[x_min, x_max] ↦ [W-x_max, W-x_min]`（与 [fuzz_horizontal_flip.py](../fuzz_horizontal_flip.py) 断言的 `(W-x_max, W-x_min)` 一致）。
- **CenterCrop 输出边长**：每维输出 `min(输入边长, 裁剪边长)`。

## 验证的性质

| 编号 | 性质 | 期望结论 |
| --- | --- | --- |
| `hflip_image_involution` | 水平翻转两次恢复原列坐标 | 成立 |
| `vflip_image_involution` | 垂直翻转两次恢复原行坐标 | 成立 |
| `hflip_vflip_commute` | 水平与垂直翻转组合可交换（两种顺序结果一致） | 成立 |
| `hflip_bbox_involution` | 检测框水平翻转两次恢复原框 | 成立 |
| `hflip_bbox_width_preserved` | 检测框水平翻转保持框宽 | 成立 |
| `hflip_bbox_validity` | 合法检测框翻转后仍是合法框 | 成立 |
| `centercrop_idempotent_size` | CenterCrop 输出边长幂等 | 成立 |
| `hflip_image_identity_negative` | 反例演示：错误假设“水平翻转等于恒等” | 不成立 |

“成立”的性质通过检查 `Not(formula)` 不可满足来证明：公式中的符号为自由常量，不存在使公式为假的取值即等价于全称成立。“不成立”的性质可满足，模型给出具体反例（例如 `hflip_image_identity_negative` 的反例 `W=2, x=1`），用于演示验证器能识别错误假设。

## 真实结果

在 Python 3.14.4、z3-solver 5.5.0 下运行，得到：

| 检查项 | 结果 |
| --- | ---: |
| 待验证性质总数 | 8 |
| 已证明（含 7 条正确性质） | 7 |
| 反例（1 条故意写错的控制项） | 1 |
| 期望结论全部命中 | 是 |

完整逐条结果见 `evidence/verification-report.json` 与 `evidence/verification-report.md`。反例控制项命中说明：若把“翻转等于恒等”这类错误实现当作等价关系，符号验证器会给出具体坐标反例，从而在无需运行 TorchVision 的情况下发现语义错误。

独立运行测试：

```text
python -m unittest discover -s z3_extension -p "test_*.py" -v
Ran 6 tests
OK
```

完整输出见 `evidence/test-run.txt`。测试不依赖联网、邻近仓库或安装 PyTorch，只依赖 z3-solver。

## 范围与边界

本模块验证的是坐标级代数性质，不涉及插值、抗锯齿、颜色空间、类型注解或运行时动态导出；这些边界与仓库静态分析器一致。全称证明的结论限定在模型刻画的整数坐标语义内，是对随机模糊测试统计结论的补充而非替代：模糊测试在真实运行时上给出样例证据，z3 在模型上给出全称保证。
