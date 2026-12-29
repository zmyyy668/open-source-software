"""跨版本差分测试：同一批输入在不同语义配置下运行并 diff 实际输出。

本模块对应“跨版本差分测试”方向：固定一批与版本无关的确定性输入，用固定随机种子
跑一组变换配方，把每个输出做成可复现的“快照”（形状、统计量与原始字节 SHA-256），
再对两份快照逐项 diff。它同时是一个语义回归测试套件——把某一版本的快照固化为
基线后，任何行为变化都会在 diff 或单元测试中暴露。

本机只安装了 torchvision 0.29.1，无法执行 0.15/0.16/0.17 的二进制。因此本模块把
版本语义参数化：仓库静态分析已发现从 `v0.16.2` 到 `v0.17.2`，`Resize` 与
`RandomResizedCrop` 的 `antialias` 默认值由 `'warn'`（对 Tensor 等价于关闭，即
`None`）变为 `True`。用 `--antialias none` 与 `--antialias true` 分别生成代表新旧
语义的快照再 diff，即可在同一安装版本上复现这次真实的历史语义变更。跨版本二进制
对照只需在另一版本环境里运行同一脚本并 `--diff`。
"""
from __future__ import annotations

import hashlib
import json
import platform
import sys
from pathlib import Path

import torch
import torchvision
from torchvision.transforms import v2
from torchvision.transforms.v2 import InterpolationMode


HERE = Path(__file__).resolve().parent


# --------------------------------------------------------------------------- #
# 与版本无关的确定性输入
# --------------------------------------------------------------------------- #
def _checker(h, w):
    y = torch.arange(h, dtype=torch.float32).view(-1, 1)
    x = torch.arange(w, dtype=torch.float32).view(1, -1)
    return ((y + x) % 2).repeat(3, 1, 1)


def _gradient(h, w):
    t = torch.arange(h * w, dtype=torch.float32).reshape(h, w) / (h * w)
    return t.repeat(3, 1, 1)


def _pattern(h, w):
    t = (torch.arange(h * w, dtype=torch.float32).reshape(h, w) % 7) / 6.0
    return t.repeat(3, 1, 1)


def make_inputs():
    return {
        "checkerboard_11x13": _checker(11, 13),
        "gradient_8x8": _gradient(8, 8),
        "pattern_16x20": _pattern(16, 20),
    }


# --------------------------------------------------------------------------- #
# 变换配方：builder(antialias) -> transform；随机项在 build_snapshot 内统一设种子
# --------------------------------------------------------------------------- #
def _resize(antialias):
    return v2.Resize((4, 5), interpolation=InterpolationMode.BILINEAR, antialias=antialias)


def _randomresizedcrop(antialias):
    return v2.RandomResizedCrop(
        (8, 10), scale=(0.3, 1.0), ratio=(0.7, 1.3),
        interpolation=InterpolationMode.BILINEAR, antialias=antialias,
    )


RECIPES = {
    "resize": _resize,
    "randomresizedcrop": _randomresizedcrop,
    "centercrop": lambda antialias: v2.CenterCrop((6, 6)),
    "randomcrop": lambda antialias: v2.RandomCrop((6, 6)),
    "randomhorizontalflip": lambda antialias: v2.RandomHorizontalFlip(p=1.0),
    "randomverticalflip": lambda antialias: v2.RandomVerticalFlip(p=1.0),
    "pad": lambda antialias: v2.Pad(2),
    "randomrotation": lambda antialias: v2.RandomRotation(15, interpolation=InterpolationMode.BILINEAR),
    "randomaffine": lambda antialias: v2.RandomAffine(10, translate=(0.1, 0.1)),
    "compose_flip_resize": lambda antialias: v2.Compose(
        [v2.RandomHorizontalFlip(p=1.0), _resize(antialias)]),
}


# --------------------------------------------------------------------------- #
# 快照与签名
# --------------------------------------------------------------------------- #
def signature(tensor):
    t = tensor.detach().cpu()
    raw = t.contiguous().numpy().tobytes()
    tf = t.float()
    return {
        "shape": list(t.shape),
        "dtype": str(t.dtype),
        "numel": int(t.numel()),
        "mean": round(float(tf.mean()), 6),
        "std": round(float(tf.std()), 6),
        "min": round(float(tf.min()), 6),
        "max": round(float(tf.max()), 6),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def build_snapshot(antialias):
    """对全部输入×配方运行一次，返回 {key: signature} 的 recipes 字典。"""
    inputs = make_inputs()
    recipes = {}
    for rname, builder in RECIPES.items():
        torch.manual_seed(0)
        transform = builder(antialias)
        for iname, img in inputs.items():
            recipes[f"{rname}|{iname}"] = signature(transform(img))
    return recipes


def save_snapshot(path, recipes, antialias):
    snapshot = {
        "meta": {
            "tool": "cross-version differential testing",
            "antialias": "none" if antialias is None else str(antialias),
            "torch_version": torch.__version__,
            "torchvision_version": torchvision.__version__,
            "python_version": platform.python_version(),
        },
        "recipes": recipes,
    }
    Path(path).write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return snapshot


def load_snapshot(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def diff_snapshots(snapshot_a, snapshot_b):
    """比较两份快照，返回逐项差异列表。"""
    a = snapshot_a["recipes"]
    b = snapshot_b["recipes"]
    diffs = []
    for key in sorted(set(a) | set(b)):
        sa, sb = a.get(key), b.get(key)
        if sa is None or sb is None:
            diffs.append({"key": key, "changed": True, "reason": "missing in one snapshot"})
            continue
        metadata_changes = [
            f"{field} changed: {sa.get(field)} → {sb.get(field)}"
            for field in ("shape", "dtype")
            if sa.get(field) != sb.get(field)
        ]
        if metadata_changes or sa["sha256"] != sb["sha256"]:
            diffs.append({
                "key": key,
                "changed": True,
                "mean_delta": round(sb["mean"] - sa["mean"], 6),
                "min_delta": round(sb["min"] - sa["min"], 6),
                "max_delta": round(sb["max"] - sa["max"], 6),
                "before": {k: sa[k] for k in ("mean", "min", "max", "std", "sha256")},
                "after": {k: sb[k] for k in ("mean", "min", "max", "std", "sha256")},
            })
            if metadata_changes:
                diffs[-1]["reason"] = ", ".join(metadata_changes)
    return diffs


def pixelwise_max_abs_diff(antialias_a, antialias_b):
    """直接对 resize 族配方计算两种语义的逐像素最大绝对差。"""
    inputs = make_inputs()
    result = {}
    for rname in ("resize", "randomresizedcrop"):
        torch.manual_seed(0)
        ta = RECIPES[rname](antialias_a)
        outputs_a = {name: ta(img) for name, img in inputs.items()}
        # Replay the same draws in input order, as in the two snapshots.
        torch.manual_seed(0)
        tb = RECIPES[rname](antialias_b)
        for iname, img in inputs.items():
            maximum = (outputs_a[iname] - tb(img)).abs().max()
            result[f"{rname}|{iname}"] = round(float(maximum), 6)
    return result


# --------------------------------------------------------------------------- #
# 报告与命令行
# --------------------------------------------------------------------------- #
def format_markdown(diff, pixelwise):
    lines = [
        "# 跨版本差分测试报告",
        "",
        "逐项 diff（`antialias=none` 代表 v0.16.2 语义，`antialias=true` 代表 v0.17.2 语义）：",
        "",
        "| 项 | 变化 | mean 差 | min 差 | max 差 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for d in diff:
        if not d.get("changed"):
            continue
        key = d["key"].replace("|", r"\|")
        reason = f"是（{d['reason']}）" if "reason" in d else "是"
        if "mean_delta" in d:
            lines.append(
                f"| {key} | {reason} | {d['mean_delta']} | {d['min_delta']} | {d['max_delta']} |")
        else:
            lines.append(f"| {key} | {reason} | — | — | — |")
    lines += [
        "",
        "resize 族配方逐像素最大绝对差（新旧语义）：",
        "",
        "| 项 | 最大绝对差 |",
        "| --- | ---: |",
    ]
    for key, value in pixelwise.items():
        key = key.replace("|", r"\|")
        lines.append(f"| {key} | {value} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    out_dir = HERE / "evidence"
    if "--out-dir" in argv:
        out_dir = Path(argv[argv.index("--out-dir") + 1])
    out_dir.mkdir(parents=True, exist_ok=True)

    if "--diff" in argv:
        i = argv.index("--diff")
        a, b = argv[i + 1], argv[i + 2]
        diff = diff_snapshots(load_snapshot(a), load_snapshot(b))
        print(format_markdown(diff, {}).rstrip())
        return 0

    none_recipes = build_snapshot(None)
    true_recipes = build_snapshot(True)
    snap_none = save_snapshot(out_dir / "snapshot-antialias-none.json", none_recipes, None)
    snap_true = save_snapshot(out_dir / "snapshot-antialias-true.json", true_recipes, True)

    diff = diff_snapshots(snap_none, snap_true)
    pixelwise = pixelwise_max_abs_diff(None, True)
    (out_dir / "diff-antialias-none-vs-true.json").write_text(
        json.dumps({"diff": diff, "pixelwise_max_abs_diff": pixelwise},
                   ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(format_markdown(diff, pixelwise).rstrip())
    print(f"\n快照与差异已写入：{out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
