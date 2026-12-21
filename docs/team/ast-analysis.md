# [任务 #3](https://github.com/zmyyy668/open-source-software/issues/3) 检测重复函数并给出可解释的分支复杂度分级

**分支** [feature/ast-analysis](https://github.com/jin-tian666/open-source-software/tree/feature/ast-analysis)　**合并目标** main　**建议负责人** zmyyy668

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
git switch feature/ast-analysis                 # 远端已有分支
git switch -c feature/ast-analysis --no-track origin/main    # 尚无分支
```

检查 git branch --show-current 输出为 `feature/ast-analysis`。下面两条命令只设置本仓库。请先替换占位文字，邮箱使用本人 [GitHub Emails](https://github.com/settings/emails) 中的已验证邮箱或完整 noreply 地址。Git 推送时也要登录本人账号。

```powershell
git config --local user.name "zmyyy668"
git config --local user.email "替换为本人已关联的提交邮箱"
git var GIT_AUTHOR_IDENT
```

## 2. 复制给 Codex

在 Codex 打开刚才的 open-source-software 目录，复制下面整段。

```text
请在 zmyyy668/open-source-software 的 feature/ast-analysis 分支完成「检测重复函数并给出可解释的分支复杂度分级」。先读 README.md、REPOLENS.md 和相关源码，检查 git status -sb 与当前分支。如果分支不符或存在冲突，先告诉我，不要丢弃任何已有改动。请直接实现、测试和写文档。
限定提交文件为 quality.py test_quality.py docs/quality.md。临时产物放 output/，不要改动其他模块或已提交的 demo 数据。
阅读 metrics.definitions，复用现有分支计分方式，不改变已有热点分数。实现 python quality.py . --out output/quality，静态扫描指定目录下的 Python 文件，忽略 .git、虚拟环境和生成目录，不导入被分析代码。按去除函数首个文档字符串后的函数体 AST 结构分组，保留标识符和常量，忽略位置、注释、格式、函数名；排除空体、pass 和仅有省略号的占位实现。按文件、限定名、行号对齐复杂度，1–5 为低、6–10 为中、11 及以上为高，说明这是项目约定。生成 functions.csv、duplicates.json 以及解析失败清单。
测试跨文件重复、同名方法、嵌套与异步函数、不同常量和占位函数。
验证 5、6、10、11 四个分界值，语法错误不阻止其余文件分析。
文档包含一组可复查样例并说明误报场景。
运行 python -m unittest -v 和本任务的专项验证。遇到失败先排查修复。总结实际改动、命令、结果、未验证项和一个我能亲自复核的示例，向我解释核心实现。请保留本地改动供我审查，不要代我提交、推送、发 PR 或修改 Git 身份。
```

## 3. 验收清单

- [ ] 测试跨文件重复、同名方法、嵌套与异步函数、不同常量和占位函数。
- [ ] 验证 5、6、10、11 四个分界值，语法错误不阻止其余文件分析。
- [ ] 文档包含一组可复查样例并说明误报场景。

## 4. 本人检查与提交

按文档亲自运行示例，核对结果，理解改动后再操作。发现失败请先修复。确认当前分支和作者正确，暂存后检查所有新增文件的内容。

```powershell
python -m unittest -v
git status -sb
git add -- quality.py test_quality.py docs/quality.md
git diff --cached --check
git diff --cached
```

确认只包含本人负责的改动，再运行以下命令。若推送被拒，请先核对邀请、登录账号与远端分支，不要强制推送。

```powershell
git commit -m "feat: 添加重复函数检测与分支复杂度分级"
git log -1 --format="%h %an <%ae> %s"
git push -u origin feature/ast-analysis
```

[打开分支对比并创建 PR](https://github.com/zmyyy668/open-source-software/compare/main...feature/ast-analysis?expand=1)。确认 base 为 main，compare 为 feature/ast-analysis。写明功能、运行命令、实测输出、本人完成的检查、AI 辅助范围与已知限制。在正文单独写一行 `Closes #3`。组长 zmyyy668 提交自己的 PR 时，请 jin-tian666 交叉审查后再合并。后续修复继续提交到本分支，保留 PR 和提交链接作为课程记录。
