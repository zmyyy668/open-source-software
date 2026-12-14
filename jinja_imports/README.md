# 基于 AST 和 Graphviz 的 Jinja 模块依赖演化分析

比较 Jinja 三个版本的包内静态导入，观察模块间依赖边的增删，以及把 `TYPE_CHECKING` 导入计入后对循环检测的影响。

| Jinja 版本 | 固定 Git 提交 |
| --- | --- |
| [3.0.3](https://github.com/pallets/jinja/releases/tag/3.0.3) | `2a48dd898d72f1a119ee923996e70aa43da04ea4` |
| [3.1.0](https://github.com/pallets/jinja/releases/tag/3.1.0) | `84c0e2cf4e58655032930aeb200b979e3c6f5f32` |
| [3.1.6](https://github.com/pallets/jinja/releases/tag/3.1.6) | `15206881c006c79667fe5154fe80c01c65410679` |

## 运行

在课程仓库根目录运行。需要 Git、Python 3.10 或更新版本及可从命令行调用的 Graphviz `dot`。分析程序使用 Python 标准库，直接读取 Jinja 的 Git 快照。所附结果由 Python 3.14.4 和 Graphviz 16.1.3 生成。 [Graphviz 下载](https://graphviz.org/download/)

```powershell
git clone --no-checkout https://github.com/pallets/jinja.git ../jinja-upstream
py jinja_imports/analyze.py --repo ../jinja-upstream --out jinja_imports/results
dot -Tsvg jinja_imports/results/dependency.dot -o jinja_imports/results/dependency.svg
py -m unittest discover -v
```

## 统计口径

- 节点是 `src/jinja2` 中的 Python 模块，包的 `__init__.py` 用包名表示。边从导入方指向被导入方。工具用源码树识别包内模块，解析显式绝对导入和相对导入。对 `from P import Q`，存在 `P.Q` 模块时指向它，否则指向显式指定的模块 `P`。
- 顶层直接导入记为 `module_top_level`。模块级 `if TYPE_CHECKING` 真分支内的导入记为 `type_checking`，识别通过 `typing` 导入的名称和别名。函数内部、其他条件分支及 `else` 里的导入记为 `local_or_conditional`。
- 基础图只取顶层直接导入。对照图在此基础上加入类型检查导入。同一方向的模块对在每张图内只计一条边。循环分量是含至少两个模块的强连通分量，或含自环的单个模块。
- 分析范围限于源码中的显式导入。动态导入、隐式包初始化和实际执行顺序超出该口径。对照图中的分量表示静态路径互相可达。

## 实测结果

| 版本 | 模块数 | 顶层直接边 | 计入类型检查后的边 | 循环分量数（基础图 / 对照图） |
| --- | ---: | ---: | ---: | ---: |
| 3.0.3 | 25 | 65 | 85 | 0 / 1 |
| 3.1.0 | 25 | 64 | 84 | 0 / 1 |
| 3.1.6 | 25 | 64 | 84 | 0 / 1 |

从 3.0.3 到 3.1.0，唯一变化的模块依赖是包入口删除了对 `jinja2.filters` 的顶层边。3.0.3 的入口通过三个导入语句建立这条边。3.1.0 与 3.1.6 的模块对及导入位置类别一致，个别导入语句仍有变动。 [3.0.3 源码](https://github.com/pallets/jinja/blob/2a48dd898d72f1a119ee923996e70aa43da04ea4/src/jinja2/__init__.py#L17-L19) · [3.1.0 源码](https://github.com/pallets/jinja/blob/84c0e2cf4e58655032930aeb200b979e3c6f5f32/src/jinja2/__init__.py#L14-L21)

三个版本的对照图各有一个包含 17 个模块的循环分量。以 3.1.6 为例，`environment.py` 在第 18–19 行直接导入 `compiler`，`compiler.py` 在第 29 行通过类型检查分支导入 `Environment`，两条边构成一个可直接复核的环。 [environment.py](https://github.com/pallets/jinja/blob/15206881c006c79667fe5154fe80c01c65410679/src/jinja2/environment.py#L18-L19) · [compiler.py](https://github.com/pallets/jinja/blob/15206881c006c79667fe5154fe80c01c65410679/src/jinja2/compiler.py#L26-L29)

| 产物 | 内容 |
| --- | --- |
| [imports.csv](results/imports.csv) | 各版本的导入记录，含提交、导入双方、源码路径、行号和类别 |
| [summary.csv](results/summary.csv) | 每个版本两张图的节点、边和循环统计 |
| [changes.csv](results/changes.csv) | 相邻版本按导入方、被导入方和类别去重后的差异 |
| [cycles.csv](results/cycles.csv) | 每个循环分量中的模块 |
| [dependency.dot](results/dependency.dot) · [SVG](results/dependency.svg) | Jinja 3.1.6 的包内导入图。蓝色实线代表顶层导入，橙色虚线代表计入类型检查导入后在对照图中新增的边 |
