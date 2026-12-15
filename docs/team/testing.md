# [任务 #5](https://github.com/zmyyy668/open-source-software/issues/5) 实现跨仓库排名稳定性对比与 Markdown 实验报告

**分支** [feature/testing](https://github.com/jin-tian666/open-source-software/tree/feature/testing)　**合并目标** main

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
git switch feature/testing                 # 远端已有分支
git switch -c feature/testing --no-track origin/main    # 尚无分支
```

检查 git branch --show-current 输出为 `feature/testing`。下面两条命令只设置本仓库。请先替换占位文字，邮箱使用本人 [GitHub Emails](https://github.com/settings/emails) 中的已验证邮箱或完整 noreply 地址。Git 推送时也要登录本人账号。

```powershell
git config --local user.name "本人的 GitHub 用户名"
git config --local user.email "替换为本人已关联的提交邮箱"
git var GIT_AUTHOR_IDENT
```

## 2. 复制给 Codex

在 Codex 打开刚才的 open-source-software 目录，复制下面整段。

```text
请在 zmyyy668/open-source-software 的 feature/testing 分支完成「实现跨仓库排名稳定性对比与 Markdown 实验报告」。先读 README.md、REPOLENS.md 和相关源码，检查 git status -sb 与当前分支。如果分支不符或存在冲突，先告诉我，不要丢弃任何已有改动。请直接实现、测试和写文档。
限定提交文件为 compare.py test_compare.py docs/compare.md。临时产物放 output/，不要改动其他模块或已提交的 demo 数据。
阅读 demo/data.json、demo.py 和 metrics.summarize。实现 python compare.py demo/data.json --top 5 --out output/compare。按项目、终点哈希和源码目录分组，以实际 transitions 最大的窗口为基准；同分沿用热点分降序、路径升序。计算前 K 名交集个数、Jaccard 相似度、入榜与出榜文件、共同文件的名次变化。分别输出 summary.csv 和 report.md，写清分母、正负号含义和实际窗口长度。处理空集合、小于 K 个文件、非法 K、缺失字段，并为路径做好 CSV 与 Markdown 转义。
使用临时输出目录，测试不依赖联网或相邻 Git 仓库。
对 demo/data.json 断言 Flask 50 对 200 的前五交集为 4，Requests 为 5，且六组均有记录。
加入同分排序、不同终点、空窗口和异常输入测试，文档解释重合度与排名变化的区别。
运行 python -m unittest -v 和本任务的专项验证。遇到失败先排查修复。总结实际改动、命令、结果、未验证项和一个我能亲自复核的示例，向我解释核心实现。请保留本地改动供我审查，不要代我提交、推送、发 PR 或修改 Git 身份。
```

## 3. 验收清单

- [ ] 使用临时输出目录，测试不依赖联网或相邻 Git 仓库。
- [ ] 对 demo/data.json 断言 Flask 50 对 200 的前五交集为 4，Requests 为 5，且六组均有记录。
- [ ] 加入同分排序、不同终点、空窗口和异常输入测试，文档解释重合度与排名变化的区别。

## 4. 本人检查与提交

按文档亲自运行示例，核对结果，理解改动后再操作。发现失败请先修复。确认当前分支和作者正确，暂存后检查所有新增文件的内容。

```powershell
python -m unittest -v
git status -sb
git add -- compare.py test_compare.py docs/compare.md
git diff --cached --check
git diff --cached
```

确认只包含本人负责的改动，再运行以下命令。若推送被拒，请先核对邀请、登录账号与远端分支，不要强制推送。

```powershell
git commit -m "feat: 导出跨窗口排名稳定性实验报告"
git log -1 --format="%h %an <%ae> %s"
git push -u origin feature/testing
```

[打开分支对比并创建 PR](https://github.com/zmyyy668/open-source-software/compare/main...feature/testing?expand=1)。确认 base 为 main，compare 为 feature/testing。写明功能、运行命令、实测输出、本人完成的检查、AI 辅助范围与已知限制。在正文单独写一行 `Closes #5`。请组长 zmyyy668 审查合并。后续修复继续提交到本分支，保留 PR 和提交链接作为课程记录。
