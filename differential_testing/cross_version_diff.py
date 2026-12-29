"""对照 TorchVision 变换的原生版本快照或同环境 antialias 参数实验。"""
from __future__ import annotations

import argparse
import hashlib
from importlib.metadata import version
import inspect
import json
import platform
from pathlib import Path

import torch
import torchvision
from torchvision.transforms import v2
from torchvision.transforms.v2 import InterpolationMode


HERE = Path(__file__).resolve().parent
NATIVE_DEFAULT = object()
SEED = 0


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
    options = {} if antialias is NATIVE_DEFAULT else {"antialias": antialias}
    return v2.Resize((4, 5), interpolation=InterpolationMode.BILINEAR, **options)


def _randomresizedcrop(antialias):
    options = {} if antialias is NATIVE_DEFAULT else {"antialias": antialias}
    return v2.RandomResizedCrop(
        (8, 10), scale=(0.3, 1.0), ratio=(0.7, 1.3),
        interpolation=InterpolationMode.BILINEAR, **options,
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


def build_snapshot(antialias, *, inputs=None):
    """对全部输入×配方运行一次，返回 {key: signature} 的 recipes 字典。"""
    if inputs is None:
        inputs = make_inputs()
    recipes = {}
    for rname, builder in RECIPES.items():
        torch.manual_seed(SEED)
        transform = builder(antialias)
        for iname, img in inputs.items():
            recipes[f"{rname}|{iname}"] = signature(transform(img))
    return recipes


def save_snapshot(path, recipes, antialias, *, inputs=None):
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
    if antialias is NATIVE_DEFAULT:
        snapshot["meta"].update(
            antialias="default",
            antialias_defaults={
                cls.__name__: repr(inspect.signature(cls).parameters["antialias"].default)
                for cls in (v2.Resize, v2.RandomResizedCrop)
            },
            seed_per_recipe=SEED,
            device="cpu",
            platform=f"{platform.system()} {platform.machine()}",
            numpy_version=version("numpy"),
            pillow_version=version("pillow"),
        )
        snapshot["inputs"] = {name: signature(tensor) for name, tensor in inputs.items()}
    Path(path).write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8", newline="\n")
    return snapshot


def load_snapshot(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def diff_snapshots(snapshot_a, snapshot_b):
    """比较两份快照，返回逐项差异列表。"""
    if "inputs" in snapshot_a and "inputs" in snapshot_b and snapshot_a["inputs"] != snapshot_b["inputs"]:
        raise ValueError("snapshot input signatures differ")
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
        torch.manual_seed(SEED)
        ta = RECIPES[rname](antialias_a)
        outputs_a = {name: ta(img) for name, img in inputs.items()}
        # Replay the same draws in input order, as in the two snapshots.
        torch.manual_seed(SEED)
        tb = RECIPES[rname](antialias_b)
        for iname, img in inputs.items():
            maximum = (outputs_a[iname] - tb(img)).abs().max()
            result[f"{rname}|{iname}"] = round(float(maximum), 6)
    return result


# --------------------------------------------------------------------------- #
# 报告与命令行
# --------------------------------------------------------------------------- #
def format_markdown(diff, pixelwise, *, snapshots=None):
    lines = ["# TorchVision 差分测试报告", ""]
    if snapshots is None:
        lines.append("在同一环境中比较显式传入 `antialias=None` 和 `antialias=True` 的输出。")
    else:
        for label, snapshot in zip(("基线", "对照"), snapshots):
            meta = snapshot.get("meta", {})
            lines.append(
                f"- {label}为 TorchVision `{meta.get('torchvision_version', '未知')}`，"
                f"PyTorch `{meta.get('torch_version', '未知')}`，"
                f"antialias 模式为 `{meta.get('antialias', '未知')}`。"
            )
        before, after = snapshots
        total = len(before["recipes"].keys() | after["recipes"].keys())
        lines.extend(("", f"输出变化或缺失 **{len(diff)} / {total}** 项。"))
    lines += [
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
    if pixelwise:
        lines += [
            "",
            "resize 族配方逐像素最大绝对差",
            "",
            "| 项 | 最大绝对差 |",
            "| --- | ---: |",
        ]
        for key, value in pixelwise.items():
            key = key.replace("|", r"\|")
            lines.append(f"| {key} | {value} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--snapshot", type=Path, metavar="PATH", help="save one snapshot with native antialias defaults")
    mode.add_argument("--diff", type=Path, nargs=2, metavar=("BEFORE", "AFTER"), help="compare saved snapshots")
    parser.add_argument("--out-dir", type=Path, default=HERE / "evidence", help="output for the paired antialias experiment")
    args = parser.parse_args(argv)

    if args.snapshot:
        inputs = make_inputs()
        recipes = build_snapshot(NATIVE_DEFAULT, inputs=inputs)
        args.snapshot.parent.mkdir(parents=True, exist_ok=True)
        save_snapshot(args.snapshot, recipes, NATIVE_DEFAULT, inputs=inputs)
        print(f"原生默认参数快照已写入 {args.snapshot}")
        return 0

    if args.diff:
        try:
            snapshots = tuple(load_snapshot(path) for path in args.diff)
            diff = diff_snapshots(*snapshots)
        except (OSError, ValueError) as error:
            parser.error(str(error))
        print(format_markdown(diff, {}, snapshots=snapshots).rstrip())
        return 0

    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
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
