"""基于 z3-solver 的 TorchVision 几何变换组合符号等价性验证。

本模块对应“libcst/z3 升级”方向中的 z3 部分：把随机模糊测试的统计结论升级为
全称量化的符号证明。它用 z3-solver 对 `transforms.v2` 中水平翻转、垂直翻转和
中心裁剪的坐标变换建立整数算术模型，证明若干代数性质（对合、可交换、宽度保持、
有效性、幂等），并用一条故意写错的“翻转等于恒等”性质演示反例发现。

本模块只依赖 z3-solver，不导入也不执行被分析的 TorchVision 源码；坐标模型与
TorchVision 实现语义的对应关系见目录 README。
"""
from __future__ import annotations

import json
import platform
import sys
from pathlib import Path

import z3
from z3 import And, If, Implies, Int, Ints, Not, Solver, sat, unsat


HERE = Path(__file__).resolve().parent


# --------------------------------------------------------------------------- #
# 坐标变换模型：与 torchvision.transforms.v2 的几何语义一一对应
# --------------------------------------------------------------------------- #
def hflip_x(x, width):
    """水平翻转后像素列坐标：F.hflip 倒序排列，列 x -> width-1-x。"""
    return width - 1 - x


def vflip_y(y, height):
    """垂直翻转后像素行坐标：行 y -> height-1-y。"""
    return height - 1 - y


def hflip_bbox(xmin, xmax, width):
    """XYXY 检测框水平翻转：`[x_min, x_max] -> [width-x_max, width-x_min]`。"""
    return (width - xmax, width - xmin)


def bbox_width(xmin, xmax):
    return xmax - xmin


def hflip_then_vflip(x, y, width, height):
    """先水平后垂直的坐标组合。"""
    return hflip_x(x, width), vflip_y(y, height)


def vflip_then_hflip(x, y, width, height):
    """先垂直后水平的坐标组合。"""
    return hflip_x(x, width), vflip_y(y, height)


def crop_output_size(size, crop):
    """CenterCrop 的输出边长：min(size, crop)。"""
    return If(size <= crop, size, crop)


def valid_image_coord(value, extent):
    return And(extent >= 1, value >= 0, value <= extent - 1)


def valid_bbox(xmin, xmax, width):
    # TorchVision 检测框坐标采用连续 [0, width] 约定，翻转公式为
    # `[x_min, x_max] -> [width-x_max, width-x_min]`。
    return And(width >= 1, xmin >= 0, xmax >= xmin, xmax <= width)


# --------------------------------------------------------------------------- #
# 待验证性质：每条含变量表、全称公式和期望结论
# --------------------------------------------------------------------------- #
def build_properties():
    """返回待验证性质列表。

    每个元素为 (编号, 中文说明, 变量表, 公式, 期望成立)。公式对变量表做全称量化，
    输入域的合法性约束已编码在公式的 Implies 前件中。
    """
    W, H, x, y = Ints("W H x y")
    xmin, xmax = Ints("xmin xmax")

    properties = [
        (
            "hflip_image_involution",
            "水平翻转两次恢复原列坐标（图像对合）",
            [W, x],
            Implies(
                valid_image_coord(x, W),
                hflip_x(hflip_x(x, W), W) == x,
            ),
            True,
        ),
        (
            "vflip_image_involution",
            "垂直翻转两次恢复原行坐标（图像对合）",
            [H, y],
            Implies(
                valid_image_coord(y, H),
                vflip_y(vflip_y(y, H), H) == y,
            ),
            True,
        ),
        (
            "hflip_vflip_commute",
            "水平翻转与垂直翻转组合可交换（两种顺序得到相同坐标）",
            [W, H, x, y],
            Implies(
                And(valid_image_coord(x, W), valid_image_coord(y, H)),
                And(
                    hflip_then_vflip(x, y, W, H)[0] == vflip_then_hflip(x, y, W, H)[0],
                    hflip_then_vflip(x, y, W, H)[1] == vflip_then_hflip(x, y, W, H)[1],
                ),
            ),
            True,
        ),
        (
            "hflip_bbox_involution",
            "检测框水平翻转两次恢复原框（框对合）",
            [W, xmin, xmax],
            Implies(
                valid_bbox(xmin, xmax, W),
                And(
                    hflip_bbox(*hflip_bbox(xmin, xmax, W), W)[0] == xmin,
                    hflip_bbox(*hflip_bbox(xmin, xmax, W), W)[1] == xmax,
                ),
            ),
            True,
        ),
        (
            "hflip_bbox_width_preserved",
            "检测框水平翻转保持框宽不变",
            [W, xmin, xmax],
            Implies(
                valid_bbox(xmin, xmax, W),
                bbox_width(*hflip_bbox(xmin, xmax, W)) == bbox_width(xmin, xmax),
            ),
            True,
        ),
        (
            "hflip_bbox_validity",
            "合法检测框翻转后仍是合法检测框",
            [W, xmin, xmax],
            Implies(
                valid_bbox(xmin, xmax, W),
                valid_bbox(*hflip_bbox(xmin, xmax, W), W),
            ),
            True,
        ),
        (
            "centercrop_idempotent_size",
            "CenterCrop 输出边长幂等（再裁一次结果不变）",
            [Int("size"), Int("crop")],
            crop_output_size(crop_output_size(Int("size"), Int("crop")), Int("crop"))
            == crop_output_size(Int("size"), Int("crop")),
            True,
        ),
        (
            "hflip_image_identity_negative",
            "反例演示：假设“水平翻转等于恒等”（有意写错，应被反例推翻）",
            [W, x],
            Implies(
                valid_image_coord(x, W),
                hflip_x(x, W) == x,
            ),
            False,
        ),
    ]
    return properties


# --------------------------------------------------------------------------- #
# 证明与反例
# --------------------------------------------------------------------------- #
def run_property(property_id, description, variables, formula, expect_valid, timeout_ms=10000):
    """对性质做全称量化验证，返回结果字典。

    公式中的符号本就是自由常量，检查 `Not(formula)` 的可满足性即等价于检验
    `ForAll(vars, formula)`：不可满足表示对所有取值成立（已证明），可满足时模型
    直接给出自由变量的具体反例取值。
    """
    solver = Solver()
    solver.set("timeout", timeout_ms)
    solver.add(Not(formula))
    result = solver.check()

    if result == unsat:
        return {
            "id": property_id,
            "description": description,
            "expect_valid": expect_valid,
            "proved": True,
            "counterexample": None,
        }
    if result == sat:
        model = solver.model()
        counterexample = {
            str(var): str(model.eval(var, model_completion=True)) for var in variables
        }
        return {
            "id": property_id,
            "description": description,
            "expect_valid": expect_valid,
            "proved": False,
            "counterexample": counterexample,
        }
    return {
        "id": property_id,
        "description": description,
        "expect_valid": expect_valid,
        "proved": False,
        "counterexample": None,
        "note": f"solver result: {result}",
    }


def run_all(properties=None):
    """运行全部性质，返回结果列表。"""
    return [run_property(*prop) for prop in (properties or build_properties())]


def build_report(results):
    """汇总结果，返回机器可读的 JSON 报告字典。"""
    proved = sum(1 for r in results if r["proved"])
    counterexamples = sum(1 for r in results if not r["proved"])
    expected = all(
        (r["proved"] if r["expect_valid"] else not r["proved"]) for r in results
    )
    return {
        "tool": "z3-solver symbolic equivalence verification",
        "scope": "torchvision.transforms.v2 几何变换坐标语义（水平/垂直翻转、中心裁剪）",
        "method": "整数算术全称量化证明，反例来自 Not(formula) 的可满足模型",
        "z3_version": z3.get_version_string(),
        "python_version": platform.python_version(),
        "summary": {
            "total": len(results),
            "proved": proved,
            "counterexamples": counterexamples,
            "all_expected_outcomes": expected,
        },
        "properties": results,
    }


def format_markdown(report):
    """把报告渲染为 Markdown 表格。"""
    lines = [
        "# z3 符号等价性验证报告",
        "",
        f"工具：z3-solver {report['z3_version']}，Python {report['python_version']}",
        "",
        "| 编号 | 性质 | 期望 | 结果 | 反例 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in report["properties"]:
        expectation = "成立" if r["expect_valid"] else "不成立"
        if r["proved"]:
            outcome = "已证明"
        elif r["counterexample"]:
            ce = ", ".join(f"{k}={v}" for k, v in r["counterexample"].items())
            outcome = f"反例：{ce}"
        else:
            outcome = r.get("note", "未知")
        lines.append(
            f"| {r['id']} | {r['description']} | {expectation} | {outcome} | "
            f"{'—' if r['counterexample'] is None else '有'} |"
        )
    s = report["summary"]
    lines += [
        "",
        f"合计 {s['total']} 条：已证明 {s['proved']} 条，反例 {s['counterexamples']} 条，"
        f"期望结论全部命中：{'是' if s['all_expected_outcomes'] else '否'}。",
    ]
    return "\n".join(lines) + "\n"


def write_report(report, out_dir):
    """把报告写到 out_dir 下的 JSON 与 Markdown 文件，返回路径列表。"""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    json_path = out / "verification-report.json"
    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    md_path = out / "verification-report.md"
    md_path.write_text(format_markdown(report), encoding="utf-8")
    return [json_path, md_path]


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    out_dir = HERE / "evidence"
    if "--out-dir" in argv:
        out_dir = Path(argv[argv.index("--out-dir") + 1])
    results = run_all()
    report = build_report(results)
    paths = write_report(report, out_dir)
    print(format_markdown(report).rstrip())
    print(f"\n报告已写入：{paths[0]}\n          {paths[1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
