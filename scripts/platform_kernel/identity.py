"""Minimal company / reporting-period identity for Milestone 1 (SYS)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = REPO_ROOT / "data" / "platform" / "company_registry.json"


@dataclass(frozen=True)
class PeriodIdentity:
    period_id: str
    label: str
    kind: str
    fiscal_year: int | None
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CompanyIdentity:
    company_id: str
    ticker: str
    display_name: str
    exchange: str | None
    default_currency: str | None
    default_basis: str | None
    periods: tuple[PeriodIdentity, ...]
    lanes: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["periods"] = [p.to_dict() for p in self.periods]
        return d

    def period(self, label_or_id: str) -> PeriodIdentity | None:
        key = label_or_id.strip()
        for p in self.periods:
            if p.period_id == key or p.label == key:
                return p
        return None


def _load_registry() -> dict[str, Any]:
    if not REGISTRY_PATH.is_file():
        raise FileNotFoundError(f"Company registry missing: {REGISTRY_PATH}")
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


def list_companies() -> list[CompanyIdentity]:
    data = _load_registry()
    out: list[CompanyIdentity] = []
    for row in data.get("companies") or []:
        periods = tuple(
            PeriodIdentity(
                period_id=p["period_id"],
                label=p["label"],
                kind=p.get("kind") or "annual",
                fiscal_year=p.get("fiscal_year"),
                notes=p.get("notes") or "",
            )
            for p in (row.get("periods") or [])
        )
        out.append(
            CompanyIdentity(
                company_id=row["company_id"],
                ticker=row.get("ticker") or row["company_id"],
                display_name=row.get("display_name") or row["company_id"],
                exchange=row.get("exchange"),
                default_currency=row.get("default_currency"),
                default_basis=row.get("default_basis"),
                periods=periods,
                lanes=dict(row.get("lanes") or {}),
            )
        )
    return out


def get_company(company_id: str) -> CompanyIdentity | None:
    want = company_id.strip().upper()
    for c in list_companies():
        if c.company_id.upper() == want or c.ticker.upper() == want:
            return c
    return None


def require_company(company_id: str) -> CompanyIdentity:
    company = get_company(company_id)
    if company is None:
        raise KeyError(f"Unknown company_id: {company_id}")
    return company
