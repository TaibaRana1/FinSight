"""Evaluation metric helpers.

Precision/recall/F1 are implemented for completeness but MUST only be called when
expert-reviewed labels exist. Milestone 5 does not invent fraud labels.
"""

from __future__ import annotations

from typing import Any, Iterable


def nearly_equal(
    a: float | None,
    b: float | None,
    *,
    rel_tol: float,
    abs_tol: float,
) -> bool:
    if a is None or b is None:
        return False
    diff = abs(float(a) - float(b))
    scale = max(abs(float(a)), abs(float(b)), 1.0)
    return diff <= max(abs_tol, rel_tol * scale)


def relative_error(observed: float | None, reference: float | None) -> float | None:
    if observed is None or reference is None:
        return None
    denom = abs(float(reference))
    if denom == 0:
        return None if float(observed) == 0 else float("inf")
    return abs(float(observed) - float(reference)) / denom


def mean(values: Iterable[float]) -> float | None:
    xs = [float(v) for v in values]
    if not xs:
        return None
    return sum(xs) / len(xs)


def classification_counts(labels: Iterable[str]) -> dict[str, int]:
    out: dict[str, int] = {}
    for lab in labels:
        key = str(lab or "").strip() or "UNKNOWN"
        out[key] = out.get(key, 0) + 1
    return out


def confusion_counts(
    y_true: list[bool],
    y_pred: list[bool],
) -> dict[str, int]:
    """Binary confusion — only for labelled evaluation sets."""
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred length mismatch")
    tp = fp = tn = fn = 0
    for t, p in zip(y_true, y_pred):
        if t and p:
            tp += 1
        elif not t and p:
            fp += 1
        elif not t and not p:
            tn += 1
        else:
            fn += 1
    return {"tp": tp, "fp": fp, "tn": tn, "fn": fn}


def precision_recall_f1(counts: dict[str, int]) -> dict[str, float | None]:
    tp = counts.get("tp", 0)
    fp = counts.get("fp", 0)
    fn = counts.get("fn", 0)
    precision = tp / (tp + fp) if (tp + fp) else None
    recall = tp / (tp + fn) if (tp + fn) else None
    if precision is None or recall is None or (precision + recall) == 0:
        f1 = None
    else:
        f1 = 2 * precision * recall / (precision + recall)
    return {"precision": precision, "recall": recall, "f1": f1}


def checklist_score(items: list[dict[str, Any]]) -> dict[str, Any]:
    """Rubric: each item has pass: bool and weight (default 1)."""
    total_w = 0.0
    earned = 0.0
    for item in items:
        w = float(item.get("weight", 1))
        total_w += w
        if item.get("pass"):
            earned += w
    return {
        "items": len(items),
        "passed": sum(1 for i in items if i.get("pass")),
        "failed": sum(1 for i in items if not i.get("pass")),
        "weighted_score": (earned / total_w) if total_w else None,
        "max_weight": total_w,
        "earned_weight": earned,
    }
