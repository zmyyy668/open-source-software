# 提交历史挖掘拓展（独立模块）

本文件夹是「历史提交挖掘」方向的拓展模块。文件夹内**全部是新增文件**，可直接 `git add` 提交到仓库，不修改仓库中任何已存在的文件。

## 文件清单

| 文件 | 内容 |
| --- | --- |
| `commit_evolution.py` | 提交历史挖掘工具，核心类 `QwertyMiner`（满足课程 qwerty 命名要求） |
| `test_commit_evolution.py` | 挖掘工具的单元测试 |
| `evidence/commit-*.csv` | 按月提交、作者、提交意图分类统计 |
| `evidence/commit-summary.json` | 两条路径的总体指标与正式版本标签时间线 |
| `evidence/commit-releases.csv` | 61 个正式版本标签（不含 -rc/-beta）及日期 |
| `evidence/commit-evolution.png` | 汇总图：月提交频率、月改动行数、累计增长、作者分布 |

## 运行

需要 Python 3.10+（标准库 + matplotlib）和一份本地 Git 克隆。GitHub 直连不可用时用 Gitee 镜像：

```text
git clone --filter=blob:none --bare https://gitee.com/mirrors/vision.git vision.git
python commit_evolution.py --repo vision.git \
    --path torchvision/transforms/ --path torchvision/transforms/v2/ \
    --out-dir evidence
python -m unittest -v test_commit_evolution
```

> 首次跑 `--numstat` 时需按需拉取文件内容，速度较慢，多跑几次即可缓存完成。

## 主要结论

- `transforms/`（2017–2026）：534 次提交、151 名作者、新增 28165 / 删除 12041 行、修复占比 26.6%，峰值月份 2023-08。
- `transforms/v2/`（2023–2026）：179 次提交、38 名作者、新增 15132 / 删除 5239 行、修复占比 23.5%，峰值月份 2023-08。
- 前 3 名作者（Nicolas Hug、vfdev、Philip Meier）合计约 48% 的提交；61 个正式版本标签平均约两个月一个，发布节奏长期稳定。
