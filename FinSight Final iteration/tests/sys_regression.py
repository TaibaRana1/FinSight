"""SYS reference-run regression check: compare two pipeline output trees.

    python tests/sys_regression.py <baseline_FFI_dir> <current_FFI_dir>

Both directories must contain the outputs of ``pipeline_mid2.py --skip-pdf-ingest``.
The baseline should be a run of the code *before* the multi-company change.

Normalisation, applied to both trees before comparing:
* ISO timestamps (``generated_at`` and similar) -> "<ts>";
* absolute paths -> path relative to the FFI directory;
* refined attempt file names (``..._attempt0_20261208T101010Z.txt``) -> "<attempt>".

Exit code 0 when every baseline key/value is unchanged. Keys that exist only in the
current tree are listed as *additive*, which is allowed; changed or removed values fail.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

SYS_FILES = (
    "data/clean/SYS_cleaned.json",
    "data/clean/SYS_validation.json",
    "data/metrics/SYS_metrics.json",
    "data/reference/SYS_independent_reference.json",
    "data/reports/generated/SYS_FY2025_report.txt",
    "data/reports/generated/SYS_FY2025_report.json",
    "data/claims/SYS_FY2025_claims.json",
    "data/verification/SYS_FY2025_verification.json",
    "data/verification/SYS_FY2025_independent_verification.json",
    "data/verification/SYS_FY2025_refinement.json",
    "data/metrics/SYS_mid2_pipeline_summary.json",
)

TS_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:\+00:00|Z)?")
STAMP_RE = re.compile(r"_attempt(\d+)_\d{8}T\d{6}Z")


def _normalise_text(text: str, root: Path) -> str:
    """Normalise one string: a whole text file, or one decoded JSON string value."""
    variants: set[str] = set()
    # Absolute forms only (a relative root such as "." would match every dot); both the
    # 8.3 short-name and long-name spellings of the same directory.
    for base in {str(root.absolute()), str(root.resolve())}:
        variants |= {base, base.replace("\\", "/")}
    for variant in sorted(variants, key=len, reverse=True):
        text = text.replace(variant, "<FFI>")
    text = TS_RE.sub("<ts>", text)
    text = STAMP_RE.sub(r"_attempt\1_<stamp>", text)
    return text.replace("\\", "/")


def _normalise_json(value: Any, root: Path) -> Any:
    """Normalise every string inside parsed JSON (keys and values). Working on parsed
    values, not raw text, keeps JSON escapes such as \\" and \\n intact."""
    if isinstance(value, dict):
        return {_normalise_text(k, root): _normalise_json(v, root) for k, v in value.items()}
    if isinstance(value, list):
        return [_normalise_json(v, root) for v in value]
    if isinstance(value, str):
        return _normalise_text(value, root)
    return value


def _diff(a: Any, b: Any, path: str, changed: list[str], additive: list[str]) -> None:
    if isinstance(a, dict) and isinstance(b, dict):
        for key in a:
            if key not in b:
                changed.append(f"{path}.{key}: removed")
            else:
                _diff(a[key], b[key], f"{path}.{key}", changed, additive)
        for key in b:
            if key not in a:
                additive.append(f"{path}.{key}")
        return
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            changed.append(f"{path}: list length {len(a)} -> {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            _diff(x, y, f"{path}[{i}]", changed, additive)
        return
    if a != b:
        changed.append(f"{path}: {str(a)[:120]!r} -> {str(b)[:120]!r}")


def compare_trees(baseline: Path, current: Path) -> dict[str, Any]:
    report: dict[str, Any] = {"files": {}, "ok": True}
    for rel in SYS_FILES:
        base_file, cur_file = baseline / rel, current / rel
        entry: dict[str, Any] = {"changed": [], "additive": []}
        if not base_file.exists() or not cur_file.exists():
            entry["changed"].append(
                f"missing file (baseline={base_file.exists()}, current={cur_file.exists()})")
        else:
            a_text = base_file.read_text(encoding="utf-8")
            b_text = cur_file.read_text(encoding="utf-8")
            if rel.endswith(".json"):
                a = _normalise_json(json.loads(a_text), baseline)
                b = _normalise_json(json.loads(b_text), current)
                _diff(a, b, "$", entry["changed"], entry["additive"])
            elif _normalise_text(a_text, baseline) != _normalise_text(b_text, current):
                entry["changed"].append("text differs")
        report["files"][rel] = entry
        report["ok"] = report["ok"] and not entry["changed"]
    return report


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    report = compare_trees(Path(argv[0]), Path(argv[1]))
    for rel, entry in report["files"].items():
        status = "OK" if not entry["changed"] else "CHANGED"
        print(f"[{status}] {rel}  (additive keys: {len(entry['additive'])})")
        for line in entry["changed"][:15]:
            print(f"    - {line}")
        for line in entry["additive"][:8]:
            print(f"    + {line}")
    print("SYS REGRESSION:", "PASS" if report["ok"] else "FAIL")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
