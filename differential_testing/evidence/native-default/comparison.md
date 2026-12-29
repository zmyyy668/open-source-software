# TorchVision 差分测试报告

- 基线为 TorchVision `0.16.2+cpu`，PyTorch `2.1.2+cpu`，antialias 模式为 `default`。
- 对照为 TorchVision `0.17.2+cpu`，PyTorch `2.2.2+cpu`，antialias 模式为 `default`。

输出变化或缺失 **9 / 30** 项。

| 项 | 变化 | mean 差 | min 差 | max 差 |
| --- | --- | --- | --- | --- |
| compose_flip_resize\|checkerboard_11x13 | 是 | 0.014442 | 0.223413 | -0.374439 |
| compose_flip_resize\|gradient_8x8 | 是 | 0.0 | 0.028491 | -0.028491 |
| compose_flip_resize\|pattern_16x20 | 是 | 0.018664 | 0.260416 | -0.278273 |
| randomresizedcrop\|checkerboard_11x13 | 是 | 0.0 | 0.0875 | -0.0875 |
| randomresizedcrop\|gradient_8x8 | 是 | 0.0 | 0.0 | 0.0 |
| randomresizedcrop\|pattern_16x20 | 是 | -0.002194 | 0.075727 | -0.151125 |
| resize\|checkerboard_11x13 | 是 | 0.014442 | 0.223413 | -0.374439 |
| resize\|gradient_8x8 | 是 | 0.0 | 0.02849 | -0.028491 |
| resize\|pattern_16x20 | 是 | 0.018664 | 0.260416 | -0.278273 |
