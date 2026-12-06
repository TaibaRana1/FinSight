"""Stable deterministic identifiers for Phase 5 explanations and evidence."""

from __future__ import annotations


def anomaly_id(*, ticker: str, reporting_basis: str, financial_year: int, metric: str) -> str:
    return f"AID::{ticker}::{reporting_basis}::FY{financial_year}::{metric}"


def change_id(*, ticker: str, reporting_basis: str, financial_year: int, metric: str) -> str:
    return f"CHG::{ticker}::{reporting_basis}::FY{financial_year}::{metric}"


def explanation_id(*, ticker: str, reporting_basis: str, financial_year: int, metric: str) -> str:
    return f"EXP::{ticker}::{reporting_basis}::FY{financial_year}::{metric}"


def phase3_analysis_id(
    *, ticker: str, reporting_basis: str, financial_year: int, metric: str
) -> str:
    return f"P3::{ticker}::{reporting_basis}::FY{financial_year}::{metric}"


def phase3_component_id(
    *,
    ticker: str,
    reporting_basis: str,
    financial_year: int,
    target_metric: str,
    component_metric: str,
) -> str:
    return (
        f"P3C::{ticker}::{reporting_basis}::FY{financial_year}::"
        f"{target_metric}::{component_metric}"
    )


def phase4_result_id(
    *,
    relationship_id: str,
    ticker: str,
    reporting_basis: str,
    financial_year: int,
) -> str:
    return f"P4::{relationship_id}::{ticker}::{reporting_basis}::FY{financial_year}"


def record_key(
    company_id: str, reporting_basis: str, financial_year: int, metric: str
) -> tuple[str, str, int, str]:
    return (company_id, reporting_basis, int(financial_year), metric)
