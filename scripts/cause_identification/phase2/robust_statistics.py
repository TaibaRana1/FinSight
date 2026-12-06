"""Robust statistics helpers for Phase 2 anomaly detection."""

from __future__ import annotations

import math
from typing import Sequence


def median(values: Sequence[float]) -> float:
    xs = sorted(float(v) for v in values)
    n = len(xs)
    if n == 0:
        raise ValueError("median of empty sequence")
    mid = n // 2
    if n % 2 == 1:
        return xs[mid]
    return 0.5 * (xs[mid - 1] + xs[mid])


def mad(values: Sequence[float], *, center: float | None = None) -> float:
    """Median Absolute Deviation."""
    xs = [float(v) for v in values]
    if not xs:
        raise ValueError("MAD of empty sequence")
    c = median(xs) if center is None else float(center)
    return median([abs(x - c) for x in xs])


def modified_z_scores(values: Sequence[float], *, x: float) -> tuple[float | None, float, float]:
    """Return (modified_z, median, mad) for observation x vs sample values.

    Uses Iglewicz & Hoaglin consistency constant 0.6745.
    If MAD == 0, modified_z is None (degenerate dispersion).
    """
    xs = [float(v) for v in values]
    med = median(xs)
    m = mad(xs, center=med)
    if m == 0.0:
        return None, med, m
    mz = 0.6745 * (float(x) - med) / m
    return mz, med, m


def mean(values: Sequence[float]) -> float:
    xs = [float(v) for v in values]
    if not xs:
        raise ValueError("mean of empty sequence")
    return sum(xs) / len(xs)


def sample_stdev(values: Sequence[float]) -> float:
    xs = [float(v) for v in values]
    n = len(xs)
    if n < 2:
        raise ValueError("stdev requires >= 2 values")
    mu = mean(xs)
    var = sum((x - mu) ** 2 for x in xs) / (n - 1)
    return math.sqrt(var)
