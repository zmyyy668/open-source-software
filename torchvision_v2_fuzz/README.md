# TorchVision v0.29.1 62 类 Hypothesis 功能测试

本目录从课程仓库删除旧模糊测试后的基线 `05ce9c6` 独立建立，不恢复旧性质或旧结果。固定分母为 TorchVision **v0.29.1** 的 62 个公开可调用具体 `transforms.v2` 名称；基类、枚举、工具函数和 `functional` 不计入。

| 组 | 数量 |
| --- | ---: |
| geometry | 18 |
| color | 12 |
| misc | 10 |
| augmentation | 4 |
| auto_augmentation | 4 |
| container | 4 |
| meta | 4 |
| type_conversion | 4 |
| temporal | 1 |
| deprecated（含 `ToTensor`） | 1 |
| **合计** | **62** |

## 实测结果

环境为 Windows x64、Python 3.14.4、torch 2.14.1+cpu、torchvision 0.29.1+cpu、Hypothesis 6.179.0，仅 CPU。完整版本与基线见 [environment.json](environment.json)、[requirements-lock.txt](requirements-lock.txt)，逐性质预算、实际调用、反例和定向样例见 [COVERAGE.md](evidence/COVERAGE.md) 与 [coverage.json](evidence/coverage.json)。

- 几何关口先完成 18/18 类：24 条性质中 22 条通过，2 条得到 `RandomResize` 反例。
- 随后完成其余 44/44 类：44 条性质全部通过。
- 全量 62/62 类、68 条性质有当前代码和环境下的正式结果：66 条通过、2 条反例、0 条运行器错误。两条反例都来自 `RandomResize`，详见[候选记录](candidates/random_resize_contract/README.md)。
- 每条性质先跑最多 25 个生成样例冒烟，再跑正式预算；普通正式性质最多 300 个，5 条指定边界性质最多 1,000 个。另有定向样例单独计数。`generated_calls` 包含失败后的收缩重放，因此并不等于“生成样例数”；部分有限策略实际调用低于上限。
- 控制项的已知反例分别收缩到 7、2、3，证明生成、检出和收缩链路有效；控制项单列在 [controls.json](evidence/controls.json)，不计入 62 类覆盖或真实缺陷统计。
- `RandomResize` 的文档契约/等值端点问题已独立复现于 0.29.1、0.29.2 和当前 nightly，并提报为 [pytorch/vision#9811](https://github.com/pytorch/vision/issues/9811)。它属于文档/参数边界缺陷候选，不是已确认的未实现功能回归；本轮没有提交改变既有输出语义的修复 PR。

## 文件与判定

- `inventory.py` 是 62 行固定清单，逐项记录公开名称、来源组、适用输入、关键参数与性质 ID；导入时校验分组数量、性质映射和实际安装版本中的可调用性。v2 顶层没有可直接依赖的 `__all__`，因此分母不是由本机 `dir(v2)` 反推。
- `properties.py` 为每类提供至少一条可推翻性质，另含 5 条边界性质和 1 条 `RandomResize` 等值范围性质。判定使用显式公式、手工分配/切片、独立 PyTorch 原语或文档支持的不变量；连续量采用有依据的容差，例如亮度和灰度计算容差 `1e-6`/`2e-6`。
- `campaign.py` 用 Hypothesis `find` 搜索反例并收缩，保存预算、实际调用次数、定向样例、完整异常栈和结果。正式几何证据同时是进入其余 44 类的机械门禁；全量报告拒绝缺失、重复或代码/环境哈希不一致的结果。
- `controls.py` 与 `test_harness.py` 只验证测试器本身，不进入缺陷统计。
- `evidence/manifest.json` 固化清单、性质说明、oracle 与代码哈希。

几何覆盖包括像素、XYXY 检测框、掩码、关键点与画布元数据；水平/纵向翻转的框坐标按 `W-x` / `H-y` 精确校验。`RandomIoUCrop` 只接收图像与检测框的合法样本，并严格按文档在裁剪后调用 `SanitizeBoundingBoxes`。视觉/连续变换使用其文档支持的恒等、值域、通道、组合顺序、批标签或独立公式性质，而不是比较另一套随机采样结果。

## 运行

在仓库根目录，用锁定版本创建隔离环境后运行：

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r torchvision_v2_fuzz\requirements-lock.txt
.\.venv\Scripts\python.exe -m torchvision_v2_fuzz.test_harness -v
.\.venv\Scripts\python.exe -m torchvision_v2_fuzz.controls
.\.venv\Scripts\python.exe -m torchvision_v2_fuzz.campaign run --round geometry --profile smoke
.\.venv\Scripts\python.exe -m torchvision_v2_fuzz.campaign run --round geometry --profile formal
.\.venv\Scripts\python.exe -m torchvision_v2_fuzz.campaign run --round full --profile smoke
.\.venv\Scripts\python.exe -m torchvision_v2_fuzz.campaign run --round full --profile formal
.\.venv\Scripts\python.exe -m torchvision_v2_fuzz.campaign coverage
```

`full` 轮只运行其余 44 类，并要求当前几何正式结果完整。可加 `--only-transform` 或 `--only-property` 复现单个性质，但带过滤的结果文件不会作为门禁或全量覆盖证据。`TORCHDYNAMO_DISABLE=1` 由包初始化设置，规避 torch 2.14.1 在 Python 3.14 上与本任务无关的可选 Dynamo 导入问题；变换本身不使用 Dynamo。

候选独立脚本：

```powershell
.\.venv\Scripts\python.exe -u torchvision_v2_fuzz\candidates\random_resize_contract\repro.py
```

## 边界与未作出的结论

这是有限预算的 CPU 功能测试，不证明全部输入空间正确，也不覆盖 GPU、CUDA、PIL 以外的图像后端、大规模性能或所有跨版本行为。每条性质的输入范围、实际预算和定向样例均可从 manifest 与运行 JSON 追溯。上游已有且本轮查重时存在的相关开放问题（例如旋转扩展后的坐标/画布问题、Elastic 对小数关键点的处理）不作为本套件新发现，也不重复提交 Issue；本轮实际得到的新候选仅为 `RandomResize` 的文档契约与等值范围边界问题，其上游处置见候选记录。
