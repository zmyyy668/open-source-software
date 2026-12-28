"""Known counterexamples kept outside the 62-transform defect statistics."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import time
from typing import Any

from hypothesis import HealthCheck, find, settings
from hypothesis.errors import NoSuchExample
from hypothesis import strategies as st
import torch

from .campaign import DEFAULT_EVIDENCE, environment, jsonable


def _shrink(strategy: Any, bad: Any, maximum: int = 100) -> tuple[Any, int]:
    calls = 0

    def predicate(example: Any) -> bool:
        nonlocal calls
        calls += 1
        return bool(bad(example))

    search_settings = settings(
        max_examples=maximum, derandomize=True, database=None, deadline=None,
        suppress_health_check=list(HealthCheck),
    )
    try:
        return find(strategy, predicate, settings=search_settings), calls
    except NoSuchExample:
        return None, calls


def run_controls(evidence_dir: Path = DEFAULT_EVIDENCE) -> dict[str, Any]:
    started = time.monotonic()
    controls = []

    # 1. Generation and shrinking alone: the smallest integer satisfying n >= 7 is 7.
    value, calls = _shrink(st.integers(1, 100), lambda n: n >= 7)
    controls.append({
        "id": "integer_lower_bound",
        "expected_minimum": 7,
        "observed_minimum": jsonable(value),
        "detected": value is not None,
        "shrunk_as_expected": value == 7,
        "calls": calls,
    })

    # 2. A fake flip that never changes the image. Width 1 is legitimately a no-op,
    # so the smallest violating width is 2.
    def wrong_flip(width: int) -> bool:
        image = torch.arange(width).reshape(1, width)
        fake_output = image
        expected = torch.flip(image, dims=(-1,))
        return not torch.equal(fake_output, expected)

    value, calls = _shrink(st.integers(1, 30), wrong_flip)
    controls.append({
        "id": "unchanged_image_flip",
        "expected_minimum": 2,
        "observed_minimum": jsonable(value),
        "detected": value is not None,
        "shrunk_as_expected": value == 2,
        "calls": calls,
    })

    # 3. A fake horizontal box mapping uses x0+1 instead of W-x1. Width 2 happens
    # to agree; width 3 is the smallest counterexample.
    def wrong_box(width: int) -> bool:
        actual_x0 = 1
        expected_x0 = width - 1
        return actual_x0 != expected_x0

    value, calls = _shrink(st.integers(2, 30), wrong_box)
    controls.append({
        "id": "off_by_one_xyxy_flip",
        "expected_minimum": 3,
        "observed_minimum": jsonable(value),
        "detected": value is not None,
        "shrunk_as_expected": value == 3,
        "calls": calls,
    })

    payload = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "environment": environment(),
        "included_in_defect_statistics": False,
        "all_controls_detected_and_shrunk": all(
            item["detected"] and item["shrunk_as_expected"] for item in controls
        ),
        "elapsed_seconds": round(time.monotonic() - started, 4),
        "controls": controls,
    }
    evidence_dir.mkdir(parents=True, exist_ok=True)
    (evidence_dir / "controls.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


if __name__ == "__main__":
    result = run_controls()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["all_controls_detected_and_shrunk"] else 1)
