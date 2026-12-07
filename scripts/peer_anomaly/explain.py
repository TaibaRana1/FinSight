"""Deterministic explainability templates for peer anomalies (no LLM)."""
from __future__ import annotations

from typing import Sequence


METRIC_LABELS = {
    "gross_profit_margin": "gross profit margin",
    "operating_profit_margin": "operating profit margin",
    "net_profit_margin": "net profit margin",
    "current_ratio": "current ratio",
    "quick_ratio": "quick ratio",
    # Peer panel value — definition comes from Phase 6 ratio panels (may differ from
    # Mid-1/Mid-2 TotalLiabilities/Equity). Do not equate panel D/E with Mid-2 D/E.
    "debt_to_equity": "debt-to-equity ratio (peer panel definition)",
    "asset_turnover": "asset turnover",
    "operating_cash_flow_to_net_profit": "operating cash flow to net profit",
}


def _fmt(value: float, digits: int = 6) -> str:
    return f"{value:.{digits}f}".rstrip("0").rstrip(".")


def build_explanation(
    *,
    company_name: str,
    company_id: str,
    ratio_name: str,
    observed_value: float,
    peer_median: float,
    peer_mean: float,
    peer_size: int,
    direction: str,
    deviation: float,
    methods_flagged: Sequence[str],
    peer_company_ids: Sequence[str],
    provenance: dict[str, str],
    detection_status: str,
) -> str:
    metric = METRIC_LABELS.get(ratio_name, ratio_name.replace("_", " "))
    peers = ", ".join(peer_company_ids) if peer_company_ids else "none"
    methods = ", ".join(methods_flagged) if methods_flagged else "none"
    paths = provenance.get("source_pdf_relative_paths") or "unavailable"
    pages = provenance.get("source_pdf_page_numbers") or "unavailable"
    files = provenance.get("source_report_filenames") or "unavailable"

    if detection_status == "anomaly":
        direction_text = (
            "unusually high relative to peers"
            if direction == "higher"
            else "unusually low relative to peers"
            if direction == "lower"
            else "flagged without a directional deviation from the median"
        )
        lead = (
            f"{company_name} ({company_id}) shows an unusual {metric} "
            f"({direction_text})."
        )
    elif detection_status == "unreliable_peer_dispersion":
        lead = (
            f"{company_name} ({company_id}) was scored on {metric}, but peer dispersion "
            f"was insufficient for reliable outlier claims."
        )
    else:
        lead = (
            f"{company_name} ({company_id}) {metric} is within peer-typical bounds "
            f"under the configured thresholds."
        )

    parts = [
        lead,
        f"Reported value: {_fmt(observed_value)}.",
        f"Peer-group median (leave-one-out, n={peer_size}): {_fmt(peer_median)}; "
        f"peer-group mean: {_fmt(peer_mean)}.",
        f"Signed deviation from peer median: {_fmt(deviation)} "
        f"(absolute magnitude {_fmt(abs(deviation))}).",
        f"Direction versus peer median: {direction}.",
        f"Statistical methods that flagged this observation: {methods}.",
        f"Comparison peer companies: {peers}.",
        f"Supporting source report file(s): {files}; "
        f"PDF path(s): {paths}; PDF page number(s): {pages}.",
        "This result identifies a peer-relative statistical unusualness only; "
        "it does not classify the company as fraudulent or financially distressed.",
    ]
    return " ".join(parts)
