# RepoLens 五人协作计划

## GitHub 账号名单

- **组长** [zmyyy668](https://github.com/zmyyy668)
- **仓库所有者** [jin-tian666](https://github.com/jin-tian666)
- [qdjia](https://github.com/qdjia)
- [agrlovehc](https://github.com/agrlovehc)
- 第五位成员待补充

## 当前开发任务

任务编号采用新仓库的 #2 至 #5。下表列出计划开发分支，迁移期间四个分支的副本保存在 [迁移 Fork](https://github.com/jin-tian666/open-source-software/branches)。若目标仓库尚未创建对应分支，合并迁移 PR 后按教程从 main 建立。

每位成员先接受仓库邀请，再点对应教程，完成第 1 节后将第 2 节整段复制给 Codex。组长 zmyyy668 负责审核、集成和课程交付。组长本人提交的 PR 由 jin-tian666 交叉审查。下表记录任务安排，实际贡献以代码和评审记录为准。

|成员|GitHub 任务|开发分支|操作指南|
|---|---|---|---|
|qdjia|[#2 统计 Git 代码增删量并生成每日提交热力图](https://github.com/zmyyy668/open-source-software/issues/2)|feature/git-analysis|[提示词与提交教程](docs/team/git-analysis.md)|
|zmyyy668|[#3 检测重复函数并给出可解释的分支复杂度分级](https://github.com/zmyyy668/open-source-software/issues/3)|feature/ast-analysis|[提示词与提交教程](docs/team/ast-analysis.md)|
|Agrlovehc|[#4 为离线看板加入深色模式和趋势图交互](https://github.com/zmyyy668/open-source-software/issues/4)|feature/dashboard|[提示词与提交教程](docs/team/dashboard.md)|
||[#5 实现跨仓库排名稳定性对比与 Markdown 实验报告](https://github.com/zmyyy668/open-source-software/issues/5)|feature/testing|[提示词与提交教程](docs/team/testing.md)|

组长检查每个 PR 的 Files changed、测试记录和提交作者，在本地复现后优先选择 Create a merge commit 保留原提交。看板源码合并后由组长运行 python demo.py 更新离线演示，执行 python verify.py 和 node smoke.cjs 验证。报告中据实补充成员信息和提交链接。

## 集成与课程交付

参见 [集成检查与打包命令](REPOLENS.md#组长集成与交付)。合并前记录每个 PR 的提交作者、复现输入和实测结果。报告中的成员贡献栏仅填写本人已完成并能解释的内容。提交前补全姓名、学号及真实工作记录，按课程要求在元旦前提交电子版和纸质版。
