# TorchVision 升级兼容性报告（0.16.2+cpu → 0.17.2+cpu）

## 运行环境与证据

- 基线使用 TorchVision `0.16.2+cpu`、PyTorch `2.1.2+cpu`、Python `3.11.18`，设备为 `cpu`，配方种子为 `0`。
- 对照使用 TorchVision `0.17.2+cpu`、PyTorch `2.2.2+cpu`、Python `3.11.18`，设备为 `cpu`，配方种子为 `0`。

[静态 API 差异表](../../../evidence/tagged-source/api-diff.csv) · [基线快照](torchvision-0.16.2.json) · [对照快照](torchvision-0.17.2.json)

## 静态 API 差异

静态 API 差异 **2** 项。

| 变换 | 参数 | 类型 | 旧值 | 新值 |
| --- | --- | --- | --- | --- |
| `RandomResizedCrop` | `antialias` | `default_changed` | `'warn'` | `True` |
| `Resize` | `antialias` | `default_changed` | `'warn'` | `True` |

## 原生默认值运行差异

输入签名一致，共 **3** 个输入。共 **30** 项运行结果，变化 **9** 项，一致 **21** 项，缺失 **0** 项。

| 配方与输入 | 结果 | 变化字段或缺失位置 | 关联的静态变换 |
| --- | --- | --- | --- |
| `compose_flip_resize\|checkerboard_11x13` | 变化 | SHA-256 | 包含 Resize |
| `compose_flip_resize\|gradient_8x8` | 变化 | SHA-256 | 包含 Resize |
| `compose_flip_resize\|pattern_16x20` | 变化 | SHA-256 | 包含 Resize |
| `randomresizedcrop\|checkerboard_11x13` | 变化 | SHA-256 | RandomResizedCrop |
| `randomresizedcrop\|gradient_8x8` | 变化 | SHA-256 | RandomResizedCrop |
| `randomresizedcrop\|pattern_16x20` | 变化 | SHA-256 | RandomResizedCrop |
| `resize\|checkerboard_11x13` | 变化 | SHA-256 | Resize |
| `resize\|gradient_8x8` | 变化 | SHA-256 | Resize |
| `resize\|pattern_16x20` | 变化 | SHA-256 | Resize |

## 迁移核对

结果适用于快照记录的输入与环境。静态关联表示配方使用了该变换，输出差异的成因需要用显式参数对照来验证。为保留升级前的行为，可显式固定相关参数，再用代表性输入验证结果。
