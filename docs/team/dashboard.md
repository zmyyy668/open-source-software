# [任务 #4](https://github.com/zmyyy668/open-source-software/issues/4) 为离线看板加入深色模式和趋势图交互

**分支** [feature/dashboard](https://github.com/jin-tian666/open-source-software/tree/feature/dashboard)　**合并目标** main　**建议负责人** Agrlovehc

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
git switch feature/dashboard                 # 远端已有分支
git switch -c feature/dashboard --no-track origin/main    # 尚无分支
```

检查 git branch --show-current 输出为 `feature/dashboard`。下面两条命令只设置本仓库。请先替换占位文字，邮箱使用本人 [GitHub Emails](https://github.com/settings/emails) 中的已验证邮箱或完整 noreply 地址。Git 推送时也要登录本人账号。

```powershell
git config --local user.name "Agrlovehc"
git config --local user.email "替换为本人已关联的提交邮箱"
git var GIT_AUTHOR_IDENT
```

## 2. 复制给 Codex

在 Codex 打开刚才的 open-source-software 目录，复制下面整段。

```text
请在 zmyyy668/open-source-software 的 feature/dashboard 分支完成「为离线看板加入深色模式和趋势图交互」。先读 README.md、REPOLENS.md 和相关源码，检查 git status -sb 与当前分支。如果分支不符或存在冲突，先告诉我，不要丢弃任何已有改动。请直接实现、测试和写文档。
限定提交文件为 view.html view.js style.css smoke.cjs docs/dashboard.md。临时产物放 output/，不要改动其他模块或已提交的 demo 数据。
阅读 view.html、view.js、style.css、smoke.cjs 和 analyze.dashboard。增加浅色、深色、跟随系统三个主题，尽可能保存选择，存储不可用时仍可工作。调整趋势图、表格、弹窗与焦点颜色。支持键盘左右切换月份并读出数值，触摸点击也能查看；仅一个月或无数据时要可用。保留原有四个视图、窗口切换、筛选和 CSV 导出。用 demo/data.json 与 analyze.dashboard 在 output/dashboard 生成临时 HTML，输出目录先创建。禁止用 CDN 或依赖相邻样本仓库。让 smoke.cjs 支持传入临时 HTML 路径并保留默认行为。
以 390 和 1440 像素宽度验证主题、键盘、触摸及无页面横向溢出。
新增浏览器回归断言并运行 node smoke.cjs output/dashboard/index.html，说明实际测试环境。
在文档写出生成与验收步骤；不要覆盖 demo，下游由组长统一重新生成。
运行 python -m unittest -v 和本任务的专项验证。遇到失败先排查修复。总结实际改动、命令、结果、未验证项和一个我能亲自复核的示例，向我解释核心实现。请保留本地改动供我审查，不要代我提交、推送、发 PR 或修改 Git 身份。
```

## 3. 验收清单

- [ ] 以 390 和 1440 像素宽度验证主题、键盘、触摸及无页面横向溢出。
- [ ] 新增浏览器回归断言并运行 node smoke.cjs output/dashboard/index.html，说明实际测试环境。
- [ ] 在文档写出生成与验收步骤；不要覆盖 demo，下游由组长统一重新生成。

## 4. 本人检查与提交

按文档亲自运行示例，核对结果，理解改动后再操作。发现失败请先修复。确认当前分支和作者正确，暂存后检查所有新增文件的内容。

```powershell
python -m unittest -v
git status -sb
git add -- view.html view.js style.css smoke.cjs docs/dashboard.md
git diff --cached --check
git diff --cached
```

确认只包含本人负责的改动，再运行以下命令。若推送被拒，请先核对邀请、登录账号与远端分支，不要强制推送。

```powershell
git commit -m "feat: 支持离线看板深色模式与趋势交互"
git log -1 --format="%h %an <%ae> %s"
git push -u origin feature/dashboard
```

[打开分支对比并创建 PR](https://github.com/zmyyy668/open-source-software/compare/main...feature/dashboard?expand=1)。确认 base 为 main，compare 为 feature/dashboard。写明功能、运行命令、实测输出、本人完成的检查、AI 辅助范围与已知限制。在正文单独写一行 `Closes #4`。请组长 zmyyy668 审查合并。后续修复继续提交到本分支，保留 PR 和提交链接作为课程记录。
