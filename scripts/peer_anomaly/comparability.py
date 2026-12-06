"""Strict peer-comparability rules for Phase 7."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any

# Metrics evaluated in the primary peer-relative experiment.
PRIMARY_RATIOS: tuple[str, ...] = (
    "gross_profit_margin",
    "operating_profit_margin",
    "net_profit_margin",
    "current_ratio",
    "quick_ratio",
    "debt_to_equity",
    "asset_turnover",
    "operating_cash_flow_to_net_profit",
)

# Primary experiment uses current-period ratios only.
REQUIRED_PERIOD = "current"
REQUIRED_CURRENCY = "PKR"

# Configurable minimum peer-group size (leave-one-out peers must still be >= this).
# Chosen from Phase 6 group-size distribution: n>=4 yields ~104 groups; n>=5 only ~54.
DEFAULT_MIN_PEER_GROUP_SIZE = 4


@dataclass(frozen=True)
class PeerKey:
    peer_sector: str
    financial_year: int
    reporting_basis: str
    ratio_name: str
    currency: str

    def as_id(self) -> str:
        return (
            f"{self.peer_sector}|FY{self.financial_year}|"
            f"{self.reporting_basis}|{self.ratio_name}|{self.currency}"
        )


def parse_float(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if text == "":
        return None
    try:
        return float(text)
    except ValueError:
        return None


# Default Phase 7 sectors (backward compatible). Phase 13 may pass any non-empty set.
DEFAULT_ALLOWED_PEER_SECTORS: frozenset[str] | None = frozenset({"cement", "textile_composite"})


def is_ratio_eligible(
    row: dict[str, str],
    allowed_ratios: tuple[str, ...] = PRIMARY_RATIOS,
    *,
    allowed_peer_sectors: frozenset[str] | None = DEFAULT_ALLOWED_PEER_SECTORS,
) -> tuple[bool, str]:
    """Return (eligible, exclusion_reason).

    If allowed_peer_sectors is None, any non-empty peer_sector is accepted
    (industry boundaries still enforced by PeerKey grouping).
    """
    if row.get("ratio_name") not in allowed_ratios:
        return False, "ratio_not_in_primary_metric_set"
    if row.get("period_designation") != REQUIRED_PERIOD:
        return False, "non_current_period_designation"
    if row.get("currency") != REQUIRED_CURRENCY:
        return False, "currency_not_pkr"
    if row.get("calculation_status") != "available":
        return False, f"ratio_calculation_status={row.get('calculation_status') or 'blank'}"
    if parse_float(row.get("ratio_value")) is None:
        return False, "ratio_value_unparseable"
    if not row.get("reporting_basis"):
        return False, "missing_reporting_basis"
    if not row.get("peer_sector"):
        return False, "missing_peer_sector"
    if allowed_peer_sectors is not None and row.get("peer_sector") not in allowed_peer_sectors:
        return False, f"unsupported_peer_sector={row.get('peer_sector')}"
    return True, ""


def build_peer_groups(
    ratio_rows: list[dict[str, str]],
    *,
    min_group_size: int = DEFAULT_MIN_PEER_GROUP_SIZE,
    allowed_ratios: tuple[str, ...] = PRIMARY_RATIOS,
    allowed_peer_sectors: frozenset[str] | None = DEFAULT_ALLOWED_PEER_SECTORS,
) -> tuple[dict[PeerKey, list[dict[str, Any]]], list[dict[str, str]], list[dict[str, str]]]:
    """
    Partition eligible ratio rows into comparable peer groups.

    Returns:
      groups: PeerKey -> list of enriched member dicts
      comparison_rows: flat eligible rows with group metadata
      exclusions: excluded Phase 6 ratio rows with reasons
    """
    exclusions: list[dict[str, str]] = []
    buckets: dict[PeerKey, list[dict[str, Any]]] = defaultdict(list)

    for row in ratio_rows:
        ok, reason = is_ratio_eligible(
            row, allowed_ratios, allowed_peer_sectors=allowed_peer_sectors
        )
        if not ok:
            exclusions.append(
                {
                    "exclusion_id": f"EXCL_{row.get('ratio_id', 'unknown')}_{reason}",
                    "ratio_id": row.get("ratio_id", ""),
                    "company_id": row.get("company_id", ""),
                    "financial_year": row.get("financial_year", ""),
                    "reporting_basis": row.get("reporting_basis", ""),
                    "ratio_name": row.get("ratio_name", ""),
                    "exclusion_stage": "eligibility",
                    "exclusion_reason": reason,
                    "peer_group_id": "",
                    "peer_group_size": "",
                }
            )
            continue

        key = PeerKey(
            peer_sector=row["peer_sector"],
            financial_year=int(row["financial_year"]),
            reporting_basis=row["reporting_basis"],
            ratio_name=row["ratio_name"],
            currency=row["currency"],
        )
        member = {
            **row,
            "ratio_value_float": parse_float(row["ratio_value"]),
            "peer_group_id": key.as_id(),
            "peer_key": key,
        }
        buckets[key].append(member)

    groups: dict[PeerKey, list[dict[str, Any]]] = {}
    comparison_rows: list[dict[str, str]] = []

    for key, members in sorted(buckets.items(), key=lambda kv: kv[0].as_id()):
        # Deduplicate by company_id within a group (should already be unique).
        by_company: dict[str, dict[str, Any]] = {}
        for m in members:
            cid = m["company_id"]
            if cid not in by_company:
                by_company[cid] = m
            else:
                exclusions.append(
                    {
                        "exclusion_id": f"EXCL_DUP_{m.get('ratio_id')}",
                        "ratio_id": m.get("ratio_id", ""),
                        "company_id": cid,
                        "financial_year": str(key.financial_year),
                        "reporting_basis": key.reporting_basis,
                        "ratio_name": key.ratio_name,
                        "exclusion_stage": "deduplicate",
                        "exclusion_reason": "duplicate_company_in_peer_group_kept_first",
                        "peer_group_id": key.as_id(),
                        "peer_group_size": "",
                    }
                )
        unique = list(by_company.values())
        n = len(unique)
        if n < min_group_size:
            for m in unique:
                exclusions.append(
                    {
                        "exclusion_id": f"EXCL_SMALL_{m.get('ratio_id')}",
                        "ratio_id": m.get("ratio_id", ""),
                        "company_id": m.get("company_id", ""),
                        "financial_year": str(key.financial_year),
                        "reporting_basis": key.reporting_basis,
                        "ratio_name": key.ratio_name,
                        "exclusion_stage": "peer_group_size",
                        "exclusion_reason": (
                            f"peer_group_size_{n}_below_minimum_{min_group_size}"
                        ),
                        "peer_group_id": key.as_id(),
                        "peer_group_size": str(n),
                    }
                )
            continue

        groups[key] = unique
        tickers = sorted(m["company_id"] for m in unique)
        for m in unique:
            comparison_rows.append(
                {
                    "comparison_id": f"{key.as_id()}::{m['company_id']}",
                    "peer_group_id": key.as_id(),
                    "peer_sector": key.peer_sector,
                    "financial_year": str(key.financial_year),
                    "reporting_basis": key.reporting_basis,
                    "ratio_name": key.ratio_name,
                    "currency": key.currency,
                    "company_id": m["company_id"],
                    "company_name": m.get("company_name", ""),
                    "ratio_id": m.get("ratio_id", ""),
                    "ratio_value": m.get("ratio_value", ""),
                    "peer_group_size": str(n),
                    "peer_company_ids": ";".join(tickers),
                    "min_peer_group_size_rule": str(min_group_size),
                    "period_designation": REQUIRED_PERIOD,
                    "included_in_detection": "yes",
                }
            )

    return groups, comparison_rows, exclusions
