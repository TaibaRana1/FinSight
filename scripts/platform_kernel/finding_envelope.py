"""FindingEnvelope — standardised cross-module finding structure."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class EvidenceReference:
    evidence_id: str
    kind: str | None = None
    source: str | None = None
    pdf_page: int | None = None
    period: str | None = None
    value_basis: str | None = None
    note: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if v is not None}


@dataclass
class FindingEnvelope:
    finding_id: str
    finding_type: str
    source_module: str
    company_id: str
    title: str
    description: str
    status: str
    company_name: str | None = None
    reporting_period: str | None = None
    metric_id: str | None = None
    observed_value: float | None = None
    reference_value: float | None = None
    unit: str | None = None
    severity: str | None = None
    confidence: float | None = None
    evidence_references: list[EvidenceReference] = field(default_factory=list)
    methodology: str | None = None
    limitations: list[str] = field(default_factory=list)
    created_at: str | None = None
    analysis_run_id: str | None = None
    score_regime: str | None = None
    extras: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["evidence_references"] = [e.to_dict() for e in self.evidence_references]
        # Drop empty optionals for cleaner JSON (keep required always).
        for key in (
            "company_name",
            "reporting_period",
            "metric_id",
            "observed_value",
            "reference_value",
            "unit",
            "severity",
            "confidence",
            "methodology",
            "created_at",
            "analysis_run_id",
            "score_regime",
        ):
            if payload.get(key) is None:
                payload.pop(key, None)
        if not payload.get("limitations"):
            payload.pop("limitations", None)
        if not payload.get("extras"):
            payload.pop("extras", None)
        return payload
