"""Peer-relative statistical detectors (Z-score, modified Z-score, IQR)."""
from __future__ import annotations

import math
from dataclasses import dataclass

# Classic thresholds (documented in methodology).
Z_SCORE_THRESHOLD = 2.0
MODIFIED_Z_THRESHOLD = 3.5  # Iglewicz & Hoaglin (1993)
IQR_MULTIPLIER = 1.5
MAD_SCALE = 0.6745  # consistency constant for normal distribution


@dataclass(frozen=True)
class PeerStats:
    n: int
    mean: float
    median: float
    stdev: float | None
    mad: float
    q1: float
    q3: float
    iqr: float
    mad_zero: bool


@dataclass(frozen=True)
class ScoreResult:
    z_score: float | None
    modified_z_score: float | None
    iqr_flag: bool
    iqr_lower: float
    iqr_upper: float
    z_flag: bool
    modified_z_flag: bool
    any_flag: bool
    methods_flagged: tuple[str, ...]
    direction: str  # higher / lower / none
    deviation_from_median: float
    detection_status: str
    status_detail: str


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def _median(values: list[float]) -> float:
    s = sorted(values)
    n = len(s)
    mid = n // 2
    if n % 2:
        return s[mid]
    return 0.5 * (s[mid - 1] + s[mid])


def _stdev_sample(values: list[float], mean: float) -> float | None:
    n = len(values)
    if n < 2:
        return None
    var = sum((x - mean) ** 2 for x in values) / (n - 1)
    return math.sqrt(var)


def _percentile_linear(sorted_vals: list[float], p: float) -> float:
    """Linear interpolation percentile, p in [0, 100]."""
    if not sorted_vals:
        raise ValueError("empty")
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    rank = (p / 100.0) * (len(sorted_vals) - 1)
    lo = int(math.floor(rank))
    hi = int(math.ceil(rank))
    if lo == hi:
        return sorted_vals[lo]
    w = rank - lo
    return sorted_vals[lo] * (1 - w) + sorted_vals[hi] * w


def compute_peer_stats(values: list[float]) -> PeerStats:
    n = len(values)
    mean = _mean(values)
    med = _median(values)
    stdev = _stdev_sample(values, mean)
    abs_dev = [abs(x - med) for x in values]
    mad = _median(abs_dev)
    ordered = sorted(values)
    q1 = _percentile_linear(ordered, 25)
    q3 = _percentile_linear(ordered, 75)
    return PeerStats(
        n=n,
        mean=mean,
        median=med,
        stdev=stdev,
        mad=mad,
        q1=q1,
        q3=q3,
        iqr=q3 - q1,
        mad_zero=mad == 0.0,
    )


def score_observation(
    value: float,
    stats: PeerStats,
    *,
    z_threshold: float = Z_SCORE_THRESHOLD,
    modified_z_threshold: float = MODIFIED_Z_THRESHOLD,
    iqr_multiplier: float = IQR_MULTIPLIER,
) -> ScoreResult:
    """
    Score one observation against peer stats.

    When MAD is zero, modified Z-score is not computed (unreliable).
    When sample stdev is zero/None, classic Z-score is not computed.
    """
    deviation = value - stats.median
    if deviation > 0:
        direction = "higher"
    elif deviation < 0:
        direction = "lower"
    else:
        direction = "none"

    z_score: float | None = None
    z_flag = False
    if stats.stdev is not None and stats.stdev > 0:
        z_score = (value - stats.mean) / stats.stdev
        z_flag = abs(z_score) >= z_threshold
    elif stats.stdev == 0:
        # All peers identical on mean scale — no classic z discrimination.
        z_score = None

    modified_z: float | None = None
    mz_flag = False
    status = "scored"
    detail = ""
    if stats.mad_zero:
        detail = "mad_zero_modified_z_unavailable"
        if stats.stdev is None or stats.stdev == 0:
            status = "unreliable_dispersion"
            detail = "zero_dispersion_peer_group"
    else:
        modified_z = MAD_SCALE * (value - stats.median) / stats.mad
        mz_flag = abs(modified_z) >= modified_z_threshold

    lower = stats.q1 - iqr_multiplier * stats.iqr
    upper = stats.q3 + iqr_multiplier * stats.iqr
    # If IQR is zero, fences collapse to Q1/Q3; only values strictly outside count.
    iqr_flag = value < lower or value > upper

    methods: list[str] = []
    if z_flag:
        methods.append("z_score")
    if mz_flag:
        methods.append("modified_z_score")
    if iqr_flag:
        methods.append("iqr")

    any_flag = bool(methods)
    if status == "unreliable_dispersion":
        # Still allow IQR flag if fences are informative; otherwise no anomaly claim.
        if stats.iqr == 0 and not iqr_flag:
            any_flag = False
            methods = []
        detection_status = "unreliable_peer_dispersion"
    else:
        detection_status = "anomaly" if any_flag else "typical"

    return ScoreResult(
        z_score=z_score,
        modified_z_score=modified_z,
        iqr_flag=iqr_flag,
        iqr_lower=lower,
        iqr_upper=upper,
        z_flag=z_flag,
        modified_z_flag=mz_flag,
        any_flag=any_flag,
        methods_flagged=tuple(methods),
        direction=direction if any_flag else "none",
        deviation_from_median=deviation,
        detection_status=detection_status,
        status_detail=detail,
    )


def leave_one_out_peer_values(
    members: list[dict],
    company_id: str,
    value_key: str = "ratio_value_float",
) -> tuple[float, list[float], list[str]]:
    """Return (company_value, peer_values_excluding_self, peer_ids)."""
    company_value = None
    peers: list[float] = []
    peer_ids: list[str] = []
    for m in members:
        v = m[value_key]
        if m["company_id"] == company_id:
            company_value = v
        else:
            peers.append(v)
            peer_ids.append(m["company_id"])
    if company_value is None:
        raise KeyError(f"company {company_id} not in peer group")
    return company_value, peers, peer_ids
