"""Shared record shapes. Every stage reads/writes these (the 'contracts')."""
from __future__ import annotations
from datetime import date, datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field


class Fact(BaseModel):
    id: str                      # "AAPL-FY2024-Revenue"
    entity: str                  # "AAPL"
    metric: str                  # "Revenue"
    value: float
    unit: str                    # USD_millions | USD | percent | ratio
    period: str                  # "FY2024" or "Q3-2024"
    period_end: date
    source: str                  # where it came from (or "computed")
    retrieved_at: datetime
    inputs: list[str] = Field(default_factory=list)   # evidence IDs a computed metric used


class Claim(BaseModel):
    text: str                    # the number exactly as written, e.g. "$391.0 billion"
    sentence: str
    entity: Optional[str] = None  # e.g. "AAPL" — filled by extractor or the selected company
    metric: Optional[str] = None
    period: Optional[str] = None
    value: float                 # canonical units (USD_millions / percent / ratio / USD)
    unit: str
    tol_abs: float = 0.0         # rounding tolerance implied by the digits shown
    start: int = 0               # character span of `text` inside the report
    end: int = 0
    cited_ids: list[str] = Field(default_factory=list)


Verdict = Literal["Supported", "Contradicted", "Unverifiable"]


class Result(BaseModel):
    claim: Claim
    verdict: Verdict
    expected: Optional[float] = None
    evidence_id: Optional[str] = None
    temporal_flag: bool = False
    issues: list[str] = Field(default_factory=list)


class Verification(BaseModel):
    results: list[Result]
    trust_score: Optional[float]     # 0-100, None if nothing verifiable
    coverage: float                  # verifiable claims / all claims
    counts: dict[str, int]


def period_kind(period: str) -> str:
    return "quarter" if period.startswith("Q") else "annual"


def prior_period(period: str) -> str:
    """Year-over-year comparison period: FY2024 -> FY2023, Q3-2024 -> Q3-2023."""
    if period.startswith("FY"):
        return f"FY{int(period[2:]) - 1}"
    q, y = period.split("-")
    return f"{q}-{int(y) - 1}"
