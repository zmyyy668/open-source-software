"""基于 hypothesis 的 TorchVision 几何变换类系统性模糊测试。

本模块对应“真实 Bug 发现”方向：把仓库里只用标准库 `random` 的水平翻转测试升级为
hypothesis 的系统性属性测试，覆盖 `transforms.v2` 的八个常用几何变换类
（CenterCrop、Pad、RandomAffine、RandomCrop、RandomHorizontalFlip、
RandomResizedCrop、RandomRotation、Resize）。

每个变换测试一到两条可精确判定的不变量（输出形状、恒等、对合、幂等），并附带一条
故意写错的控制项用于验证搜索器能发现反例。运行时不依赖联网，但需要本机已安装
torch 与 torchvision（本机实测 0.29.1）。使用 `hypothesis.find` 在策略空间里搜索
违反不变量的输入；找不到即认为该性质在本策略与样例数范围内成立。
"""
from __future__ import annotations

import json
import platform
import sys
from pathlib import Path

import hypothesis
import torch
import torchvision
from hypothesis import HealthCheck, find, settings
from hypothesis import strategies as st
from hypothesis.errors import NoSuchExample
from torchvision import tv_tensors
from torchvision.transforms import v2
from torchvision.transforms.v2 import InterpolationMode

HERE = Path(__file__).resolve().parent


# --------------------------------------------------------------------------- #
# 确定性输入构造
# --------------------------------------------------------------------------- #
def make_image(c, h, w):
    """确定性构造 c×h×w 的 float32 图像，值沿内存单调递增。"""
    return torch.arange(c * h * w, dtype=torch.float32).reshape(c, h, w)


def make_boxes(n, h, w):
    """确定性构造 n 个合法 XYXY 检测框，坐标在 [0, w]×[0, h] 连续区间内。"""
    boxes = []
    for i in range(n):
        x0 = float(i % max(1, w - 1))
        x1 = float(min(w, x0 + 1.0))
        y0 = float((i * 2) % max(1, h - 1))
        y1 = float(min(h, y0 + 1.0))
        boxes.append([x0, y0, x1, y1])
    return boxes


def make_masks(n, h, w, boxes):
    """为每个检测框生成覆盖其区域的 uint8 掩码。"""
    masks = torch.zeros(n, h, w, dtype=torch.uint8)
    for i in range(n):
        x0, y0, x1, y1 = (int(v) for v in boxes[i])
        masks[i, y0:y1, x0:x1] = 1
    return masks


# --------------------------------------------------------------------------- #
# 待测不变量：每条都是“违反即抛 AssertionError”的检查函数
# --------------------------------------------------------------------------- #
def check_centercrop(h, w, ch, cw):
    """CenterCrop 输出恰为 (ch, cw)（不足时补零），且幂等。"""
    img = make_image(3, h, w)
    out = v2.CenterCrop((ch, cw))(img)
    assert tuple(out.shape) == (3, ch, cw), (tuple(out.shape), (3, ch, cw))
    assert torch.equal(v2.CenterCrop((ch, cw))(out), out), "CenterCrop 不幂等"


def check_resize(h, w, oh, ow):
    """Resize 输出恰为 (oh, ow)，最近邻同尺寸缩放为恒等。"""
    img = make_image(3, h, w)
    out = v2.Resize((oh, ow), interpolation=InterpolationMode.NEAREST, antialias=None)(img)
    assert tuple(out.shape) == (3, oh, ow), (tuple(out.shape), (3, oh, ow))
    same = v2.Resize((h, w), interpolation=InterpolationMode.NEAREST, antialias=None)(img)
    assert torch.equal(same, img), "同尺寸最近邻 Resize 应为恒等"


def check_hflip_involution(h, w, n):
    """水平翻转两次恢复图像、检测框与掩码。"""
    img = make_image(3, h, w)
    raw = make_boxes(n, h, w)
    boxes = tv_tensors.BoundingBoxes(raw, format="XYXY", canvas_size=(h, w))
    masks = tv_tensors.Mask(make_masks(n, h, w, raw))
    t = v2.RandomHorizontalFlip(p=1.0)
    out = t(img, boxes, masks)
    again = t(out[0], out[1], out[2])
    assert torch.equal(again[0], img), "图像未恢复"
    assert torch.equal(again[1], boxes), "检测框未恢复"
    assert torch.equal(again[2], masks), "掩码未恢复"


def check_vflip_involution(h, w, n):
    """垂直翻转两次恢复图像、检测框与掩码。"""
    img = make_image(3, h, w)
    raw = make_boxes(n, h, w)
    boxes = tv_tensors.BoundingBoxes(raw, format="XYXY", canvas_size=(h, w))
    masks = tv_tensors.Mask(make_masks(n, h, w, raw))
    t = v2.RandomVerticalFlip(p=1.0)
    out = t(img, boxes, masks)
    again = t(out[0], out[1], out[2])
    assert torch.equal(again[0], img), "图像未恢复"
    assert torch.equal(again[1], boxes), "检测框未恢复"
    assert torch.equal(again[2], masks), "掩码未恢复"


def check_randomcrop(h, w, ch, cw):
    """RandomCrop（crop≤输入）输出恰为 (ch, cw)，整图裁剪为恒等。"""
    img = make_image(3, h, w)
    out = v2.RandomCrop((ch, cw))(img)
    assert tuple(out.shape) == (3, ch, cw), (tuple(out.shape), (3, ch, cw))
    assert torch.equal(v2.RandomCrop((h, w))(img), img), "整图 RandomCrop 应为恒等"


def check_pad(h, w, pl, pt, pr, pb):
    """Pad 输出尺寸为输入加四周填充，零填充为恒等。"""
    img = make_image(3, h, w)
    out = v2.Pad((pl, pt, pr, pb), fill=0)(img)
    assert tuple(out.shape) == (3, h + pt + pb, w + pl + pr), (
        tuple(out.shape), (3, h + pt + pb, w + pl + pr))
    assert torch.equal(v2.Pad(0)(img), img), "零填充应为恒等"


def check_randomrotation(h, w):
    """RandomRotation(0) 保持输出尺寸。"""
    img = make_image(3, h, w)
    assert tuple(v2.RandomRotation(0)(img).shape) == tuple(img.shape)


def check_randomaffine(h, w):
    """RandomAffine(0) 保持输出尺寸。"""
    img = make_image(3, h, w)
    assert tuple(v2.RandomAffine(0)(img).shape) == tuple(img.shape)


def check_randomresizedcrop(h, w, oh, ow):
    """RandomResizedCrop（scale=(1,1)、ratio=(1,1)）输出恰为 (oh, ow)。"""
    img = make_image(3, h, w)
    out = v2.RandomResizedCrop((oh, ow), scale=(1.0, 1.0), ratio=(1.0, 1.0))(img)
    assert tuple(out.shape) == (3, oh, ow), (tuple(out.shape), (3, oh, ow))


def check_hflip_identity_wrong(h, w):
    """反例控制项：错误断言“水平翻转等于恒等”，应被搜索到反例。"""
    img = make_image(3, h, w)
    assert torch.equal(v2.RandomHorizontalFlip(p=1.0)(img), img), "翻转不是恒等"


# --------------------------------------------------------------------------- #
# 策略与性质清单
# --------------------------------------------------------------------------- #
_size = st.integers(min_value=1, max_value=48)
_crop = st.integers(min_value=1, max_value=48)
_pad = st.integers(min_value=0, max_value=12)
_nobj = st.integers(min_value=0, max_value=5)


@st.composite
def _crop_fit(draw):
    h = draw(_size)
    w = draw(_size)
    ch = draw(st.integers(min_value=1, max_value=h))
    cw = draw(st.integers(min_value=1, max_value=w))
    return (h, w, ch, cw)


# (编号, 说明, 策略, 检查函数, 期望成立)
PROPERTIES = [
    ("centercrop_size_idempotence", "CenterCrop 输出尺寸与幂等",
     st.tuples(_size, _size, _crop, _crop), check_centercrop, True),
    ("resize_size_samesize_identity", "Resize 输出尺寸与同尺寸最近邻恒等",
     st.tuples(_size, _size, _crop, _crop), check_resize, True),
    ("hflip_involution_image_bbox_mask", "水平翻转两次恢复图像/检测框/掩码",
     st.tuples(_size, _size, _nobj), check_hflip_involution, True),
    ("vflip_involution_image_bbox_mask", "垂直翻转两次恢复图像/检测框/掩码",
     st.tuples(_size, _size, _nobj), check_vflip_involution, True),
    ("randomcrop_size_fullcrop_identity", "RandomCrop 输出尺寸与整图恒等",
     _crop_fit(), check_randomcrop, True),
    ("pad_size_zeropad_identity", "Pad 输出尺寸与零填充恒等",
     st.tuples(_size, _size, _pad, _pad, _pad, _pad), check_pad, True),
    ("randomrotation_zero_keeps_size", "RandomRotation(0) 保持尺寸",
     st.tuples(_size, _size), check_randomrotation, True),
    ("randomaffine_identity_keeps_size", "RandomAffine(0) 保持尺寸",
     st.tuples(_size, _size), check_randomaffine, True),
    ("randomresizedcrop_size", "RandomResizedCrop 输出尺寸",
     st.tuples(_size, _size, _crop, _crop), check_randomresizedcrop, True),
    ("hflip_identity_negative_control", "反例控制：错误断言水平翻转为恒等",
     st.tuples(_size, _size), check_hflip_identity_wrong, False),
]


# --------------------------------------------------------------------------- #
# 搜索器与报告
# --------------------------------------------------------------------------- #
def run_property(property_id, description, strategy, check_fn, expect_valid, max_examples=200):
    """在策略空间内搜索违反 check_fn 的输入，返回结果字典。"""
    def violates(value):
        try:
            check_fn(*value)
            return False
        except AssertionError:
            return True

    s = settings(
        max_examples=max_examples,
        deadline=None,
        derandomize=True,
        suppress_health_check=list(HealthCheck),
    )
    try:
        counterexample = find(strategy, violates, settings=s)
        return {
            "id": property_id,
            "description": description,
            "expect_valid": expect_valid,
            "proved_valid": False,
            "outcome": "violation",
            "counterexample": _format_example(strategy, counterexample),
        }
    except NoSuchExample:
        return {
            "id": property_id,
            "description": description,
            "expect_valid": expect_valid,
            "proved_valid": True,
            "outcome": "no_violation",
            "counterexample": None,
        }


def _format_example(strategy, example):
    """把反例元组转成可读字符串。"""
    if isinstance(example, tuple):
        return "(" + ", ".join(repr(v) for v in example) + ")"
    return repr(example)


def run_all(max_examples=200):
    return [run_property(*prop, max_examples=max_examples) for prop in PROPERTIES]


def build_report(results, max_examples):
    passed = sum(1 for r in results if r["proved_valid"])
    violations = sum(1 for r in results if not r["proved_valid"])
    expected = all(
        (r["proved_valid"] if r["expect_valid"] else not r["proved_valid"])
        for r in results
    )
    return {
        "tool": "hypothesis property-based fuzzing",
        "scope": "torchvision.transforms.v2 八个几何变换类（CenterCrop/Pad/RandomAffine/"
                 "RandomCrop/RandomHorizontalFlip/RandomResizedCrop/RandomRotation/Resize）",
        "method": "hypothesis.find 在策略空间搜索违反不变量的输入，max_examples 为每性质样例上限",
        "hypothesis_version": hypothesis.__version__,
        "torch_version": torch.__version__,
        "torchvision_version": torchvision.__version__,
        "python_version": platform.python_version(),
        "max_examples_per_property": max_examples,
        "summary": {
            "total": len(results),
            "no_violation": passed,
            "violation": violations,
            "all_expected_outcomes": expected,
        },
        "properties": results,
    }


def format_markdown(report):
    lines = [
        "# hypothesis 模糊测试报告",
        "",
        f"hypothesis {report['hypothesis_version']}，torch {report['torch_version']}，"
        f"torchvision {report['torchvision_version']}，每性质最多 {report['max_examples_per_property']} 个样例",
        "",
        "| 编号 | 性质 | 期望 | 结果 | 反例 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in report["properties"]:
        expectation = "成立" if r["expect_valid"] else "不成立"
        if r["proved_valid"]:
            outcome = "未发现反例"
        else:
            outcome = "反例：" + str(r["counterexample"])
        lines.append(
            f"| {r['id']} | {r['description']} | {expectation} | {outcome} | "
            f"{'—' if r['counterexample'] is None else '有'} |"
        )
    s = report["summary"]
    lines += [
        "",
        f"合计 {s['total']} 条：未发现反例 {s['no_violation']} 条，反例 {s['violation']} 条，"
        f"期望结论全部命中：{'是' if s['all_expected_outcomes'] else '否'}。",
    ]
    return "\n".join(lines) + "\n"


def write_report(report, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    json_path = out / "fuzz-report.json"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path = out / "fuzz-report.md"
    md_path.write_text(format_markdown(report), encoding="utf-8")
    return [json_path, md_path]


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    out_dir = HERE / "evidence"
    max_examples = 200
    if "--out-dir" in argv:
        out_dir = Path(argv[argv.index("--out-dir") + 1])
    if "--max-examples" in argv:
        max_examples = int(argv[argv.index("--max-examples") + 1])

    results = run_all(max_examples=max_examples)
    report = build_report(results, max_examples)
    paths = write_report(report, out_dir)
    print(format_markdown(report).rstrip())
    print(f"\n报告已写入：{paths[0]}\n          {paths[1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
