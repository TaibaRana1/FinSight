"""Shared helpers for Phase 10 evaluation."""
from __future__ import annotations

import csv
import hashlib
import platform
import sys
from pathlib import Path
from typing import Iterable


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields: list[str] = list(rows[0].keys())
    seen = set(fields)
    for row in rows[1:]:
        for k in row:
            if k not in seen:
                fields.append(k)
                seen.add(k)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for row in rows:
            w.writerow({k: row.get(k, "") for k in fields})


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def finding_key_p7(row: dict[str, str]) -> str:
    """Comparable unit: company|year|basis|metric (not anomaly_id, which embeds seq)."""
    return (
        f"{row['company_id']}|{row['financial_year']}|{row['reporting_basis']}|"
        f"{row.get('financial_metric') or row.get('rule_or_metric_id')}"
    )


def finding_key_p8(row: dict[str, str]) -> str:
    return (
        f"{row['company_id']}|{row['financial_year']}|{row['reporting_basis']}|"
        f"{row.get('rule_id')}"
    )


def anomaly_set(rows: Iterable[dict[str, str]], *, phase: str) -> set[str]:
    out: set[str] = set()
    for r in rows:
        if phase == "p7":
            if r.get("is_anomaly") == "yes":
                out.add(finding_key_p7(r))
        else:
            if r.get("detection_status") in {
                "potential_inconsistency",
                "detected_inconsistency",
            }:
                out.add(finding_key_p8(r))
    return out


def env_info() -> dict[str, str]:
    return {
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "random_seed": "n/a_deterministic_no_rng",
    }
