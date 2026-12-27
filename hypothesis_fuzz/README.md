# hypothesis 版 TorchVision 几何变换系统性模糊测试

本目录对应“真实 Bug 发现与提交”方向：把仓库根目录里只使用标准库 `random`、仅覆盖水平翻转的 [fuzz_horizontal_flip.py](../fuzz_horizontal_flip.py) 升级为基于 [hypothesis](https://hypothesis.readthedocs.io/) 的系统性属性测试，覆盖 `transforms.v2` 的八个常用几何变换类（`CenterCrop`、`Pad`、`RandomAffine`、`RandomCrop`、`RandomHorizontalFlip`、`RandomResizedCrop`、`RandomRotation`、`Resize`）。

每个变换测试一到两条**可精确判定**的不变量（输出尺寸、恒等、对合、幂等），并用一条故意写错的控制项验证搜索器确实能发现反例。它只在真实安装的 torch/torchvision 上运行，不依赖联网，也不修改仓库已有文件。

## 文件清单

| 文件 | 内容 |
| --- | --- |
| `fuzz_transforms.py` | 基于 hypothesis 的独立模糊测试器，提供确定性输入构造、各变换检查函数、`PROPERTIES` 清单、`run_property`/`run_all`/`build_report`/`write_report` 与命令行入口 |
| `test_fuzz_transforms.py` | 8 项单元测试，覆盖全部性质的小样例模糊搜索、反例控制项、检查函数直调、输入构造、报告统计与 CLI 输出 |
| `requirements.txt` | 唯一直接依赖：`hypothesis==6.179.0`（另需本机已装 torch 与 torchvision） |
| `evidence/fuzz-report.json` | 机器可读的逐性质模糊测试结果与汇总 |
| `evidence/fuzz-report.md` | 与 JSON 同源的人类可读 Markdown 报告 |
| `evidence/test-run.txt` | 单元测试记录 |

## 安装与运行

需要 Python 3.10 或更新版本，并已安装 torch 与 torchvision。hypothesis 单独安装：

```powershell
python -m pip install -r hypothesis_fuzz/requirements.txt
python hypothesis_fuzz/fuzz_transforms.py --out-dir hypothesis_fuzz/evidence
python -m unittest discover -s hypothesis_fuzz -p "test_*.py" -v
```

脚本用 `hypothesis.find` 在每个变换的策略空间里搜索违反不变量的输入，`--max-examples`（默认 200）控制每条性质尝试的样例数上限，`derandomize=True` 保证结果可复现。它在标准输出打印 Markdown 表格，并把 `fuzz-report.json` 与 `fuzz-report.md` 写入 `--out-dir`。

## 被测不变量

| 编号 | 变换 | 不变量 |
| --- | --- | --- |
| `centercrop_size_idempotence` | CenterCrop | 输出恰为 `(crop_h, crop_w)`（不足时补齐），幂等 |
| `resize_size_samesize_identity` | Resize | 输出恰为给定尺寸，同尺寸最近邻缩放为恒等 |
| `hflip_involution_image_bbox_mask` | RandomHorizontalFlip | 翻转两次恢复图像、XYXY 检测框与掩码 |
| `vflip_involution_image_bbox_mask` | RandomVerticalFlip | 翻转两次恢复图像、XYXY 检测框与掩码 |
| `randomcrop_size_fullcrop_identity` | RandomCrop | 裁剪输出恰为目标尺寸，整图裁剪为恒等 |
| `pad_size_zeropad_identity` | Pad | 输出为输入加四周填充，零填充为恒等 |
| `randomrotation_zero_keeps_size` | RandomRotation | 0 度旋转保持输出尺寸 |
| `randomaffine_identity_keeps_size` | RandomAffine | 恒等仿射保持输出尺寸 |
| `randomresizedcrop_size` | RandomResizedCrop | `scale=(1,1)`、`ratio=(1,1)` 时输出恰为目标尺寸 |
| `hflip_identity_negative_control` | （反例控制） | 故意断言“水平翻转等于恒等”，应被搜索到反例 |

输入图像为确定性构造的 `float32` 三通道张量，检测框与掩码亦为确定性构造并满足 `tv_tensors.BoundingBoxes`/`Mask` 的合法约束。搜索到违反不变量的输入即视为潜在缺陷，`hypothesis.find` 会收缩到最小反例。

## 真实结果

在 Python 3.14.4、torch 2.14.0+cpu、torchvision 0.29.1+cpu、hypothesis 6.179.0 下，每条性质最多 200 个样例，得到：

| 检查项 | 结果 |
| --- | ---: |
| 待测性质总数 | 10 |
| 未发现反例（9 条正确性质） | 9 |
| 反例（1 条故意写错的控制项） | 1 |
| 期望结论全部命中 | 是 |

完整逐条结果见 `evidence/fuzz-report.json` 与 `evidence/fuzz-report.md`。反例控制项命中（最小反例 `(h=1, w=2)`）说明：若把“翻转等于恒等”这类错误实现当作正确语义，搜索器会给出具体反例，从而在真实运行时上发现语义错误。

本轮在八个类的这些不变量上**没有观察到可复现的上游缺陷**，结论限于本机版本与测试覆盖的不变量；这延续了仓库既有翻转模糊测试的结论，并把覆盖从 1 个类扩展到 8 个类、从 `random` 采样升级为 hypothesis 的系统化生成与收缩。

独立运行测试：

```text
python -m unittest discover -s hypothesis_fuzz -p "test_*.py" -v
Ran 8 tests
OK
```

完整输出见 `evidence/test-run.txt`。测试需要本机已安装 torch 与 torchvision；除这两个运行依赖外，单元测试只依赖 hypothesis。

## 范围与边界

本模块验证的是几何变换的**输出尺寸与恒等/对合/幂等**等可精确判定的代数性质，不涉及插值、抗锯齿、颜色空间等连续量，也不断言特定随机种子下的具体取值。这些边界与仓库静态分析器一致；本模块是对随机模糊测试的补充而非替代：hypothesis 负责系统化生成与收缩，真实运行时负责执行被分析变换。
