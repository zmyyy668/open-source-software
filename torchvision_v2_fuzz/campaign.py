"""Run Hypothesis searches, enforce the geometry gate, and build evidence reports."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback
from typing import Any

from hypothesis import HealthCheck, find, settings
from hypothesis.errors import NoSuchExample

from .inventory import ENTRIES, GROUPS, rows, validate_inventory, validate_runtime
from .properties import PROPERTIES


HERE = Path(__file__).resolve().parent
DEFAULT_EVIDENCE = HERE / "evidence"
SCHEMA_VERSION = 1
SMOKE_BUDGET = 25
FORMAL_BUDGET = 300
BOUNDARY_FORMAL_BUDGET = 1000
SOURCE_FILES = (
    "__init__.py", "campaign.py", "controls.py", "inventory.py", "properties.py", "test_harness.py",
)


def jsonable(value: Any) -> Any:
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, (tuple, list)):
        return [jsonable(item) for item in value]
    if isinstance(value, dict):
        return {str(key): jsonable(item) for key, item in value.items()}
    return repr(value)


def code_hash() -> str:
    digest = hashlib.sha256()
    for name in SOURCE_FILES:
        digest.update(name.encode())
        digest.update((HERE / name).read_bytes())
    return digest.hexdigest()


def environment() -> dict[str, Any]:
    import hypothesis
    import torch
    import torchvision

    return {
        "python": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "torch": torch.__version__,
        "torchvision": torchvision.__version__,
        "hypothesis": hypothesis.__version__,
        "device": "cpu",
    }


def budget_for(prop: Any, profile: str) -> int:
    if profile == "smoke":
        return SMOKE_BUDGET
    return BOUNDARY_FORMAL_BUDGET if prop.boundary else FORMAL_BUDGET


def run_property(property_id: str, profile: str) -> dict[str, Any]:
    prop = PROPERTIES[property_id]
    maximum = budget_for(prop, profile)
    generated_calls = 0
    failure_info: dict[str, Any] = {}

    def violates(example: tuple[Any, ...]) -> bool:
        nonlocal generated_calls
        generated_calls += 1
        try:
            prop.check(example)
        except Exception as error:  # a valid generated input exposed a failing property
            failure_info["case"] = jsonable(example)
            failure_info["error_type"] = type(error).__name__
            failure_info["message"] = str(error)
            failure_info["traceback"] = traceback.format_exc()
            return True
        return False

    started = time.monotonic()
    search_settings = settings(
        max_examples=maximum,
        derandomize=True,
        database=None,
        deadline=None,
        suppress_health_check=list(HealthCheck),
    )
    result: dict[str, Any] = {
        "property": property_id,
        "transform": prop.transform,
        "group": prop.group,
        "boundary": prop.boundary,
        "description": prop.description,
        "oracle": prop.oracle,
        "budget": maximum,
        "status": "pass",
        "generated_calls": 0,
        "directed_calls": 0,
        "counterexample": None,
        "origin": None,
        "error": None,
    }
    try:
        try:
            example = find(prop.strategy, violates, settings=search_settings)
        except NoSuchExample:
            example = None
        if example is not None:
            result.update(
                status="counterexample",
                origin="hypothesis",
                counterexample=jsonable(example),
                error={
                    "type": failure_info.get("error_type"),
                    "message": failure_info.get("message"),
                    "traceback": failure_info.get("traceback"),
                },
                generated_calls=generated_calls,
                directed_calls=0,
            )
        else:
            directed_calls = 0
            for case in prop.directed:
                directed_calls += 1
                try:
                    prop.check(case)
                except Exception as error:
                    result.update(
                        status="counterexample",
                        origin="directed",
                        counterexample=jsonable(case),
                        error={
                            "type": type(error).__name__,
                            "message": str(error),
                            "traceback": traceback.format_exc(),
                        },
                        generated_calls=generated_calls,
                        directed_calls=directed_calls,
                    )
                    break
            else:
                result.update(generated_calls=generated_calls, directed_calls=directed_calls)
    except Exception as error:
        result.update(
            status="harness_error",
            origin="hypothesis_harness",
            error={
                "type": type(error).__name__,
                "message": str(error),
                "traceback": traceback.format_exc(),
            },
            generated_calls=generated_calls,
        )
    result["elapsed_seconds"] = round(time.monotonic() - started, 4)
    return result


def _load_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _current_results(path: Path) -> dict[str, dict[str, Any]] | None:
    payload = _load_json(path)
    if payload is None or payload.get("code_sha256") != code_hash():
        return None
    if payload.get("environment") != environment():
        return None
    return {item["property"]: item for item in payload.get("results", [])}


def check_geometry_gate(evidence_dir: Path) -> list[str]:
    geometry = [prop for prop in PROPERTIES.values() if prop.group == "geometry"]
    results = _current_results(evidence_dir / "runs" / "geometry-formal.json")
    if results is None:
        return ["geometry formal evidence is missing, invalid, or from different code/environment"]
    problems = []
    for prop in geometry:
        item = results.get(prop.id)
        if item is None:
            problems.append(f"missing geometry property: {prop.id}")
        elif item.get("status") not in {"pass", "counterexample", "known_issue"}:
            problems.append(f"unfinished geometry property: {prop.id} ({item.get('status')})")
    return problems


def select_properties(round_name: str, only_transforms: list[str] | None, only_properties: list[str] | None) -> list[Any]:
    if round_name == "geometry":
        selected = [prop for prop in PROPERTIES.values() if prop.group == "geometry"]
    elif round_name == "full":
        selected = [prop for prop in PROPERTIES.values() if prop.group != "geometry"]
    else:
        raise ValueError(round_name)
    if only_transforms:
        selected = [prop for prop in selected if prop.transform in only_transforms]
    if only_properties:
        selected = [prop for prop in selected if prop.id in only_properties]
    return selected


def run_round(round_name: str, profile: str, evidence_dir: Path, only_transforms: list[str] | None = None,
              only_properties: list[str] | None = None) -> dict[str, Any]:
    validate_inventory()
    validate_runtime()
    if round_name == "full" and not only_transforms and not only_properties:
        problems = check_geometry_gate(evidence_dir)
        if problems:
            raise RuntimeError("geometry gate failed: " + "; ".join(problems))
    selected = select_properties(round_name, only_transforms, only_properties)
    if not selected:
        raise RuntimeError("no properties selected")
    results = []
    for index, prop in enumerate(selected, 1):
        print(f"[{index}/{len(selected)}] {prop.transform}: {prop.id}", flush=True)
        result = run_property(prop.id, profile)
        print(f"  {result['status']} (budget={result['budget']}, generated_calls={result['generated_calls']}, directed={result['directed_calls']})", flush=True)
        results.append(result)
    payload = {
        "schema_version": SCHEMA_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "round": round_name,
        "profile": profile,
        "code_sha256": code_hash(),
        "environment": environment(),
        "inventory_counts": validate_inventory(),
        "selected_properties": len(selected),
        "selected_transforms": sorted({prop.transform for prop in selected}),
        "budgets": {"smoke": SMOKE_BUDGET, "formal": FORMAL_BUDGET, "boundary_formal": BOUNDARY_FORMAL_BUDGET},
        "results": results,
        "summary": {
            "pass": sum(item["status"] == "pass" for item in results),
            "counterexample": sum(item["status"] == "counterexample" for item in results),
            "harness_error": sum(item["status"] == "harness_error" for item in results),
        },
    }
    runs_dir = evidence_dir / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    suffix = ""
    if only_transforms or only_properties:
        suffix = "-selected"
    target = runs_dir / f"{round_name}-{profile}{suffix}.json"
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def build_coverage(evidence_dir: Path) -> None:
    validate_inventory()
    formal_by_property: dict[str, dict[str, Any]] = {}
    for round_name in ("geometry", "full"):
        results = _current_results(evidence_dir / "runs" / f"{round_name}-formal.json")
        if results is None:
            raise RuntimeError(f"missing current formal evidence for {round_name}")
        overlap = set(formal_by_property) & set(results)
        if overlap:
            raise RuntimeError(f"duplicate current formal results: {sorted(overlap)}")
        formal_by_property.update(results)
    missing = sorted(set(PROPERTIES) - set(formal_by_property))
    if missing:
        raise RuntimeError(f"missing formal properties: {missing}")

    report_rows = []
    covered_names = set()
    for entry in ENTRIES:
        property_rows = []
        for property_id in entry.properties:
            result = formal_by_property[property_id]
            property_rows.append({
                "property": property_id,
                "status": result["status"],
                "budget": result["budget"],
                "generated_calls": result["generated_calls"],
                "directed_calls": result["directed_calls"],
                "counterexample": result.get("counterexample"),
            })
        if any(item["status"] in {"pass", "counterexample", "known_issue"} for item in property_rows):
            covered_names.add(entry.name)
        report_rows.append({
            "name": entry.name,
            "group": entry.group,
            "inputs": entry.inputs,
            "parameters": entry.parameters,
            "properties": property_rows,
            "note": entry.note,
        })
    assert len(covered_names) == len(ENTRIES) == 62
    summary = {
        "denominator": len(ENTRIES),
        "covered_names": len(covered_names),
        "formal_properties": len(PROPERTIES),
        "pass": sum(item["status"] == "pass" for item in formal_by_property.values()),
        "counterexample": sum(item["status"] == "counterexample" for item in formal_by_property.values()),
        "harness_error": sum(item["status"] == "harness_error" for item in formal_by_property.values()),
    }
    payload = {
        "schema_version": SCHEMA_VERSION,
        "code_sha256": code_hash(),
        "environment": environment(),
        "summary": summary,
        "rows": report_rows,
    }
    evidence_dir.mkdir(parents=True, exist_ok=True)
    (evidence_dir / "coverage.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# v0.29.1 62 类覆盖与正式运行结果",
        "",
        f"- 覆盖：{summary['covered_names']}/{summary['denominator']} 个公开可调用具体变换名称",
        f"- 正式性质：{summary['formal_properties']} 条；通过 {summary['pass']}，反例 {summary['counterexample']}，运行器错误 {summary['harness_error']}",
        "- 预算为 Hypothesis 生成样例上限；`generated_calls` 是该性质判定主体的实际调用次数（含失败后的收缩重放），定向样例另计。",
        "- 反例需要按候选处置记录解释；控制项不在本表和缺陷统计内。",
        "",
        "| 组 | 公开名称 | 性质 | 结果 | 预算 | 实际调用 | 定向 |",
        "| --- | --- | --- | --- | ---: | ---: | ---: |",
    ]
    for row in report_rows:
        for item in row["properties"]:
            lines.append(
                f"| {row['group']} | `{row['name']}` | `{item['property']}` | {item['status']} | "
                f"{item['budget']} | {item['generated_calls']} | {item['directed_calls']} |"
            )
    lines.append("")
    (evidence_dir / "COVERAGE.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


def write_manifest(evidence_dir: Path) -> None:
    evidence_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "environment": environment(),
        "code_sha256": code_hash(),
        "inventory": rows(),
        "properties": [
            {
                "id": prop.id, "transform": prop.transform, "group": prop.group, "boundary": prop.boundary,
                "description": prop.description, "oracle": prop.oracle,
                "directed": [jsonable(case) for case in prop.directed],
            }
            for prop in PROPERTIES.values()
        ],
    }
    (evidence_dir / "manifest.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("--round", choices=("geometry", "full"), required=True)
    run.add_argument("--profile", choices=("smoke", "formal"), required=True)
    run.add_argument("--only-transform", action="append")
    run.add_argument("--only-property", action="append")
    run.add_argument("--evidence-dir", type=Path, default=DEFAULT_EVIDENCE)
    coverage = sub.add_parser("coverage")
    coverage.add_argument("--evidence-dir", type=Path, default=DEFAULT_EVIDENCE)
    manifest = sub.add_parser("manifest")
    manifest.add_argument("--evidence-dir", type=Path, default=DEFAULT_EVIDENCE)
    args = parser.parse_args(argv)
    if args.command == "run":
        payload = run_round(args.round, args.profile, args.evidence_dir, args.only_transform, args.only_property)
        write_manifest(args.evidence_dir)
        print(json.dumps(payload["summary"], ensure_ascii=False))
    elif args.command == "coverage":
        build_coverage(args.evidence_dir)
    elif args.command == "manifest":
        write_manifest(args.evidence_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
