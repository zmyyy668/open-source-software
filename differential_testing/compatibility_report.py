"""Combine AST signature differences and native TorchVision snapshots into Markdown."""

import argparse
import csv
import json
import os
from pathlib import Path
from urllib.parse import quote


COMPOSED_RECIPES = {"compose_flip_resize": ("RandomHorizontalFlip", "Resize")}
OUTPUT_FIELDS = {"shape": "shape", "dtype": "dtype", "sha256": "SHA-256"}
CHANGE_FIELDS = {"kind_changed": "kind", "order_changed": "position", "required_changed": "required"}


def release(version):
    return version.removeprefix("v").partition("+")[0]


def read_api_diff(path, before_version, after_version):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        required = {"from_version", "to_version", "transform", "parameter", "change",
                    "before_default", "after_default"}
        if not required.issubset(rows.fieldnames or []):
            raise ValueError(f"静态差异表缺少必要字段 ({path})")
        return [
            row for row in rows
            if (release(row["from_version"]), release(row["to_version"]))
            == (release(before_version), release(after_version))
        ]


def read_snapshot(path):
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    if snapshot["meta"]["antialias"] != "default" or not snapshot.get("inputs"):
        raise ValueError(f"需要包含输入签名的原生默认值快照 ({path})")
    return snapshot


def evidence_link(label, path, output):
    try:
        relative = os.path.relpath(path.resolve(), output.parent.resolve())
    except ValueError:  # Windows paths on different drives.
        return f"[{label}]({path.resolve().as_uri()})"
    return f"[{label}]({quote(Path(relative).as_posix())})"


def build_report(api_diff, before_path, after_path, output):
    before, after = read_snapshot(before_path), read_snapshot(after_path)
    if before["inputs"] != after["inputs"]:
        raise ValueError("两份快照的输入签名不一致")
    old_meta, new_meta = before["meta"], after["meta"]
    old_version, new_version = (meta["torchvision_version"] for meta in (old_meta, new_meta))
    api_changes = read_api_diff(api_diff, old_version, new_version)
    transforms = {row["transform"] for row in api_changes}

    lines = [f"# TorchVision 升级兼容性报告（{old_version} → {new_version}）", "",
             "## 运行环境与证据", ""]
    for label, meta in (("基线", old_meta), ("对照", new_meta)):
        lines.append(
            f"- {label}使用 TorchVision `{meta['torchvision_version']}`、"
            f"PyTorch `{meta['torch_version']}`、Python `{meta['python_version']}`，"
            f"设备为 `{meta['device']}`，配方种子为 `{meta['seed_per_recipe']}`。"
        )
    evidence = [
        evidence_link("静态 API 差异表", api_diff, output),
        evidence_link("基线快照", before_path, output),
        evidence_link("对照快照", after_path, output),
    ]
    lines.extend(("", " · ".join(evidence), "", "## 静态 API 差异", "",
                  f"静态 API 差异 **{len(api_changes)}** 项。"))
    if api_changes:
        lines.extend(("", "| 变换 | 参数 | 类型 | 旧值 | 新值 |",
                      "| --- | --- | --- | --- | --- |"))
        for row in api_changes:
            field = CHANGE_FIELDS.get(row["change"], "default")
            fields = ("transform", "parameter", "change", f"before_{field}", f"after_{field}")
            values = [f"`{value.replace('|', '&#124;')}`" if value else "—"
                      for value in (row.get(name) for name in fields)]
            lines.append("| " + " | ".join(values) + " |")
    else:
        lines.extend(("", "静态差异表没有此版本跨度的记录，覆盖情况需要结合签名清单核实。"))

    old_recipes, new_recipes = before["recipes"], after["recipes"]
    cases = old_recipes.keys() | new_recipes.keys()
    changed = missing = 0
    rows = []
    for key in sorted(cases):
        a, b = old_recipes.get(key), new_recipes.get(key)
        recipe = key.partition("|")[0]
        related = [name for name in sorted(transforms) if name.lower() == recipe]
        included = [name for name in COMPOSED_RECIPES.get(recipe, ()) if name in transforms]
        association = ", ".join(related + [f"包含 {name}" for name in included]) or "未关联"
        if a is None or b is None:
            missing += 1
            status, detail = "缺失", "基线缺失" if a is None else "对照缺失"
        else:
            fields = [label for field, label in OUTPUT_FIELDS.items() if a[field] != b[field]]
            if not fields:
                continue
            changed += 1
            status, detail = "变化", ", ".join(fields)
        escaped_key = key.replace("|", r"\|")
        rows.append(f"| `{escaped_key}` | {status} | {detail} | {association} |")

    unchanged = len(cases) - changed - missing
    lines.extend(("", "## 原生默认值运行差异", "",
                  f"输入签名一致，共 **{len(before['inputs'])}** 个输入。共 **{len(cases)}** 项运行结果，"
                  f"变化 **{changed}** 项，一致 **{unchanged}** 项，缺失 **{missing}** 项。"))
    if rows:
        lines.extend(("", "| 配方与输入 | 结果 | 变化字段或缺失位置 | 关联的静态变换 |",
                      "| --- | --- | --- | --- |", *rows))
    lines.extend(("", "## 迁移核对", "",
                  "结果适用于快照记录的输入与环境。静态关联表示配方使用了该变换，"
                  "输出差异的成因需要用显式参数对照来验证。为保留升级前的行为，"
                  "可显式固定相关参数，再用代表性输入验证结果。"))
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-diff", type=Path, required=True, metavar="CSV")
    parser.add_argument("--before", type=Path, required=True, metavar="JSON")
    parser.add_argument("--after", type=Path, required=True, metavar="JSON")
    parser.add_argument("--out", type=Path, required=True, metavar="MARKDOWN")
    args = parser.parse_args(argv)

    try:
        for source in (args.api_diff, args.before, args.after):
            if args.out.resolve() == source.resolve() or (
                args.out.exists() and source.exists() and args.out.samefile(source)
            ):
                raise ValueError("输出路径不能覆盖输入证据")
        report = build_report(args.api_diff, args.before, args.after, args.out)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report, encoding="utf-8", newline="\n")
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))

    print(f"兼容性报告已写入 {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
