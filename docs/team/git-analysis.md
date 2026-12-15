# [任务 #2](https://github.com/zmyyy668/open-source-software/issues/2) 统计 Git 代码增删量并生成每日提交热力图

**分支** [feature/git-analysis](https://github.com/jin-tian666/open-source-software/tree/feature/git-analysis)　**合并目标** main　**建议负责人** qdjia

## 1. 准备工作

迁移合并后开始开发。请使用本人 GitHub 账号并确认拥有目标仓库写权限。安装 Git 与 Python 3.11+。首次下载请在新目录执行以下命令。

```powershell
git clone https://github.com/zmyyy668/open-source-software.git
cd open-source-software
```

已有新仓库副本时直接进入根目录，先确认 git remote -v 指向 zmyyy668/open-source-software，工作区干净。远端已有任务分支则跟踪该分支，否则从最新 main 创建。

```powershell
git fetch origin
git branch -r
# 以下两条命令二选一
git switch feature/git-analysis                 # 远端已有分支
git switch -c feature/git-analysis --no-track origin/main    # 尚无分支
```

检查 git branch --show-current 输出为 `feature/git-analysis`。下面两条命令只设置本仓库。请先替换占位文字，邮箱使用本人 [GitHub Emails](https://github.com/settings/emails) 中的已验证邮箱或完整 noreply 地址。Git 推送时也要登录本人账号。

```powershell
git config --local user.name "qdjia"
git config --local user.email "替换为本人已关联的提交邮箱"
git var GIT_AUTHOR_IDENT
```

## 2. 复制给 Codex

在 Codex 打开刚才的 open-source-software 目录，复制下面整段。

```text
请在 zmyyy668/open-source-software 的 feature/git-analysis 分支完成「统计 Git 代码增删量并生成每日提交热力图」。先读 README.md、REPOLENS.md 和相关源码，检查 git status -sb 与当前分支。如果分支不符或存在冲突，先告诉我，不要丢弃任何已有改动。请直接实现、测试和写文档。
限定提交文件为 churn.py test_churn.py docs/churn.md。临时产物放 output/，不要改动其他模块或已提交的 demo 数据。
阅读 metrics.py 的 snapshot 和 analyze.py 的命令行约定。新增独立命令 python churn.py . --prefix . --limit 200 --out output/churn，支持本地仓库。沿第一父历史比较相邻快照，合并提交仅与第一父比较，最早快照不计新增。用 git numstat 的 NUL 分隔格式读取指定目录下 .py 路径，关闭重命名检测，跳过二进制记录并报告数量。按提交者日期汇总新增行、删除行和有效提交数，同次提交改多个文件只计一次。生成 daily.csv 和无需联网的 heatmap.html，提供日期、图例、零提交日和悬停提示。
临时 Git 仓库覆盖初始快照、跨日、合并、含空格路径、整文件删除。
用已知增删行数断言 CSV 和按日去重结果，单提交仓库展示空状态。
文档给出复现命令、统计口径和一次实测对照。
运行 python -m unittest -v 和本任务的专项验证。遇到失败先排查修复。总结实际改动、命令、结果、未验证项和一个我能亲自复核的示例，向我解释核心实现。请保留本地改动供我审查，不要代我提交、推送、发 PR 或修改 Git 身份。
```

## 3. 验收清单

- [ ] 临时 Git 仓库覆盖初始快照、跨日、合并、含空格路径、整文件删除。
- [ ] 用已知增删行数断言 CSV 和按日去重结果，单提交仓库展示空状态。
- [ ] 文档给出复现命令、统计口径和一次实测对照。

## 4. 本人检查与提交

按文档亲自运行示例，核对结果，理解改动后再操作。发现失败请先修复。确认当前分支和作者正确，暂存后检查所有新增文件的内容。

```powershell
python -m unittest -v
git status -sb
git add -- churn.py test_churn.py docs/churn.md
git diff --cached --check
git diff --cached
```

确认只包含本人负责的改动，再运行以下命令。若推送被拒，请先核对邀请、登录账号与远端分支，不要强制推送。

```powershell
git commit -m "feat: 统计主线代码增删量并生成提交热力图"
git log -1 --format="%h %an <%ae> %s"
git push -u origin feature/git-analysis
```

[打开分支对比并创建 PR](https://github.com/zmyyy668/open-source-software/compare/main...feature/git-analysis?expand=1)。确认 base 为 main，compare 为 feature/git-analysis。写明功能、运行命令、实测输出、本人完成的检查、AI 辅助范围与已知限制。在正文单独写一行 `Closes #2`。请组长 zmyyy668 审查合并。后续修复继续提交到本分支，保留 PR 和提交链接作为课程记录。
