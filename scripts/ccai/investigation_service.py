"""Cross-company investigation assembly over the frozen CCAI research outputs.

The CCAI pipeline (Phases 13-19) is a frozen research corpus: its detectors are not re-run
at request time. An "investigation" here selects, joins and labels what that pipeline
already produced for one primary company, a set of comparison companies and a period:

* peer-relative anomalies: Phase 14 ``peer_anomaly_results.csv`` (canonical, the same
  corpus the dossier adapter uses), corroborated by Phase 13 peer findings for the same
  company / year / metric / basis when they exist (counted once, never summed);
* cross-statement inconsistencies: Phase 13 ``cross_statement_results.csv``;
* historical year-on-year anomalies: Phase 13 ``historical_anomaly_results.csv``;
* explanations, investigation areas and finding relationships: Phase 13 ``explanations.csv``
  and ``finding_relationships.csv``;
* statement evidence (PDF path, page, label, value): the CCAI evidence service.

Nothing here computes a statistic, score or median. Peer medians, quartiles, z-scores and
flags are copied from the frozen rows. Comparison companies chosen by the user add context
(their own frozen values for the same metric and year); they do not change what the
pipeline detected, which always used its own leave-one-out industry peer group.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

from .paths import PHASE13_EXPLANATIONS, PHASE14_PEER_RESULTS, REPO_ROOT
from .source_loader import cached_csv

PHASE13_DIR = REPO_ROOT / "data" / "processed" / "phase13"
PHASE13_PEER_RESULTS = PHASE13_DIR / "peer_anomaly_results.csv"
PHASE13_CROSS_RESULTS = PHASE13_DIR / "cross_statement_results.csv"
PHASE13_HISTORICAL_RESULTS = PHASE13_DIR / "historical_anomaly_results.csv"
PHASE13_RELATIONSHIPS = PHASE13_DIR / "finding_relationships.csv"
PHASE13_ATTRIBUTION = PHASE13_DIR / "indicator_attribution.csv"
PHASE13_FINDING_EVIDENCE = PHASE13_DIR / "finding_evidence.csv"

CANONICAL_PEER_TRACK = "primary_n4"
FLAGGED_CROSS_STATUSES = ("detected_inconsistency", "potential_inconsistency")
MAX_PEERS = 12
YEAR_RANGE = (2000, 2100)

# Labels only (no formulas are evaluated here). Definitions mirror the CCAI peer panel.
METRIC_LABELS = {
    "gross_profit_margin": ("Gross profit margin", "gross_profit / revenue"),
    "operating_profit_margin": ("Operating profit margin", "operating_profit / revenue"),
    "net_profit_margin": ("Net profit margin", "profit_after_tax / revenue"),
    "current_ratio": ("Current ratio", "current_assets / current_liabilities"),
    "quick_ratio": ("Quick ratio", "(current_assets - inventory) / current_liabilities"),
    "debt_to_equity": (
        "Debt to equity (CCAI peer definition)",
        "(long_term_borrowings + short_term_borrowings) / equity; total_liabilities / equity "
        "when borrowings are absent. Not the Mid-2 Trust TotalLiabilities/Equity metric.",
    ),
    "asset_turnover": ("Asset turnover", "revenue / total_assets"),
    "operating_cash_flow_to_net_profit": (
        "Operating cash flow to net profit",
        "operating_cash_flow / profit_after_tax",
    ),
}

# Statement items each ratio needs, used only to say whether a finding's evidence covers all
# of its inputs. Alternatives: any one complete set counts (debt to equity falls back to
# total liabilities when borrowings are absent).
METRIC_INPUTS = {
    "gross_profit_margin": [{"gross_profit", "revenue"}],
    "operating_profit_margin": [{"operating_profit", "revenue"}],
    "net_profit_margin": [{"profit_after_tax", "revenue"}],
    "current_ratio": [{"current_assets", "current_liabilities"}],
    "quick_ratio": [{"current_assets", "inventory", "current_liabilities"}],
    "debt_to_equity": [{"long_term_borrowings", "equity"}, {"short_term_borrowings", "equity"},
                       {"total_liabilities", "equity"}],
    "asset_turnover": [{"revenue", "total_assets"}],
    "operating_cash_flow_to_net_profit": [{"operating_cash_flow", "profit_after_tax"}],
}

EVIDENCE_STATUS_LABELS = {
    "available": "Evidence available",
    "partial": "Partial evidence",
    "unavailable": "Evidence unavailable",
    "inconclusive": "Verification inconclusive",
}

VALIDATION_LABELS = {
    "passed_crosscheck": "Passed cross-check",
    "unvalidated": "Not cross-checked",
    "failed_crosscheck": "Failed cross-check",
}

EXECUTION = {
    "mode": "precomputed",
    "label": "Precomputed investigation (frozen CCAI pipeline outputs)",
    "live_execution_available": False,
    "note": "The CCAI detectors ran once as a research batch (Phases 13-19). Opening an "
            "investigation loads those frozen results; nothing is recomputed, and the comparison "
            "companies you choose do not change what was detected. The batch scripts that "
            "produced the outputs are not exposed as an on-demand service.",
}

CROSS_RULE_LABELS = {
    "net_profit_vs_operating_cash_flow": "Net profit vs operating cash flow",
    "revenue_vs_trade_receivables": "Revenue growth vs trade receivables growth",
    "inventory_vs_cost_of_sales": "Inventory vs cost of sales",
    "borrowings_vs_finance_costs": "Borrowings vs finance costs",
    "capital_expenditure_vs_asset_base_movements": "Capital expenditure vs asset base movements",
}

STATEMENT_LABELS = {
    "PL": "Statement of profit or loss",
    "FP": "Statement of financial position",
    "CF": "Statement of cash flows",
    "profit_or_loss": "Statement of profit or loss",
    "financial_position": "Statement of financial position",
    "cash_flows": "Statement of cash flows",
}

LIMITATIONS = [
    "Results come from the frozen CCAI research pipeline (Phases 13-19); detectors are not "
    "re-run at request time.",
    "Peer-relative anomalies were detected against the pipeline's own leave-one-out industry "
    "peer group. Comparison companies you choose add context but do not change detection.",
    "An anomaly or inconsistency is an investigative signal, not proof of misstatement, fraud "
    "or a regulatory breach.",
    "Investigation areas are suggestions recorded by the pipeline; they are not established "
    "causes.",
    "Small peer groups (fewer than 3 peers) raise the risk of false positives.",
    "Some Phase 14 standalone peer anomalies carry no source observation IDs; their statement "
    "evidence is shown only when a Phase 13 finding for the same company-year-metric has it.",
    "Missing anomalies are not evidence of normal performance: a rule that could not be "
    "evaluated for lack of data is reported as not evaluable.",
    "No labelled fraud ground truth exists for PSX filings, so precision and recall are not "
    "reported.",
]

METHODOLOGY = [
    {
        "title": "Peer-relative anomalies (Phase 14, canonical)",
        "text": "Each company-year ratio is compared with the leave-one-out median of its "
                "industry peer group on the same reporting basis. Z-score, modified z-score and "
                "IQR fences flag unusual values; agreement between methods is recorded.",
    },
    {
        "title": "Corroborating peer findings (Phase 13)",
        "text": "Phase 13 ran the same peer comparison on the unified corpus with statement "
                "evidence. A Phase 13 flag for the same company, year, metric and basis is shown "
                "as corroboration of the Phase 14 anomaly and is not counted separately.",
    },
    {
        "title": "Cross-statement inconsistencies (Phase 13 rules R1-R5)",
        "text": "Deterministic rules compare movements across the profit or loss statement, "
                "statement of financial position and cash flow statement (for example net profit "
                "against operating cash flow). Results are detected or potential inconsistencies, "
                "not accounting errors.",
    },
    {
        "title": "Historical year-on-year anomalies (Phase 13)",
        "text": "A company's year-on-year change in a statement item is compared with a pool of "
                "changes; large deviations above a minimum percentage floor are flagged.",
    },
    {
        "title": "Evidence",
        "text": "Statement values link to the annual report, page and extracted label recorded "
                "by the CCAI evidence lineage. Page numbers are never inferred.",
    },
]


# --------------------------------------------------------------------------- helpers
class InvestigationError(ValueError):
    def __init__(self, code: str, message: str, *, status: int = 400,
                 details: dict[str, Any] | None = None):
        super().__init__(message)
        self.code, self.message, self.status, self.details = code, message, status, details


def _rows(path: Path) -> tuple[dict[str, str], ...]:
    return cached_csv(str(Path(path).resolve()))


def _num(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _int(value: Any) -> int | None:
    number = _num(value)
    return int(number) if number is not None else None


def _split(raw: Any) -> list[str]:
    if raw is None:
        return []
    return [p.strip() for p in str(raw).replace("|", ";").split(";") if p.strip()]


def _pairs(raw: Any) -> dict[str, str]:
    """``a=1;b=2`` or ``a:1;b:2`` -> dict (values kept as text)."""
    out: dict[str, str] = {}
    for part in _split(raw):
        for sep in ("=", ":"):
            if sep in part:
                key, value = part.split(sep, 1)
                out[key.strip()] = value.strip()
                break
    return out


def _yes(value: Any) -> bool:
    return str(value or "").strip().lower() in {"yes", "true", "1"}


def _basis_key(basis: str | None) -> str:
    b = (basis or "").strip().lower()
    return "consolidated" if b == "consolidated" else "standalone"


def _period(year: int | None) -> str | None:
    return f"FY{year}" if year is not None else None


def _statement_of_oid(oid: str) -> str | None:
    parts = oid.split("_")
    for code in ("PL", "FP", "CF"):
        if code in parts:
            return STATEMENT_LABELS[code]
    return None


def metric_label(metric: str | None) -> str:
    if not metric:
        return "—"
    if metric in METRIC_LABELS:
        return METRIC_LABELS[metric][0]
    return metric.replace("_", " ").capitalize()


# --------------------------------------------------------------------------- service
class InvestigationService:
    def __init__(self, access) -> None:
        self.access = access

    # ---- companies and peers
    def _companies(self) -> dict[str, dict[str, Any]]:
        return {
            (c.get("canonical_ticker") or c["company_id"]).upper(): c
            for c in self.access.ccai_selectable_companies()
        }

    @staticmethod
    def _company_card(row: dict[str, Any]) -> dict[str, Any]:
        return {
            "ticker": (row.get("canonical_ticker") or row.get("company_id") or "").upper(),
            "name": row.get("display_name"),
            "industry": row.get("industry"),
            "peer_sector": row.get("peer_sector"),
            "available_years": sorted(int(y) for y in (row.get("reporting_periods_available") or [])),
            "reporting_bases": row.get("reporting_bases_available") or [],
        }

    def _panel_rows(self, ticker: str) -> list[dict[str, str]]:
        return [r for r in _rows(PHASE14_PEER_RESULTS) if (r.get("company_id") or "").upper() == ticker]

    @staticmethod
    def _frozen_coverage() -> dict[str, dict[str, Any]]:
        """Per company: which years each frozen corpus actually holds. Eligibility for an
        investigation is having canonical Phase 14 peer-relative rows; nothing is inferred."""
        cov: dict[str, dict[str, Any]] = {}

        def entry(t: str) -> dict[str, Any]:
            return cov.setdefault(t, {"peer_relative_years": set(), "extended_track_years": set(),
                                      "cross_statement_years": set()})
        for r in _rows(PHASE14_PEER_RESULTS):
            t, y = (r.get("company_id") or "").upper(), _int(r.get("financial_year"))
            if not t or y is None:
                continue
            key = ("peer_relative_years" if r.get("peer_track") == CANONICAL_PEER_TRACK
                   else "extended_track_years")
            entry(t)[key].add(y)
        for r in _rows(PHASE13_CROSS_RESULTS):
            t, y = (r.get("company_id") or "").upper(), _int(r.get("financial_year"))
            if t and y is not None:
                entry(t)["cross_statement_years"].add(y)
        return cov

    def _quarantines(self) -> dict[tuple[str, int], list[str]]:
        out: dict[tuple[str, int], list[str]] = {}
        try:
            rows = self.access.coverage.quarantines()
        except Exception:  # coverage metadata is optional context
            return out
        for q in rows:
            t, y = (q.get("company_id") or "").upper(), _int(q.get("financial_year"))
            if t and y is not None:
                out.setdefault((t, y), []).append(
                    f"{q.get('metric')} ({q.get('reporting_basis')}) value quarantined: "
                    f"{str(q.get('quarantine_reason') or '').replace('_', ' ')}")
        return out

    @staticmethod
    def _eligibility(card: dict[str, Any], cov: dict[str, Any] | None, panel_sectors: set):
        years = sorted((cov or {}).get("peer_relative_years") or [])
        if years:
            return True, None, years
        if card.get("peer_sector") in panel_sectors:
            return False, (f"Not in the frozen Phase 14 peer panel for the {card['peer_sector'].replace('_', ' ')} "
                           "sector: the pipeline did not compare this company with its peers, so "
                           "there are no peer-relative results to open."), years
        if cov and cov.get("extended_track_years"):
            return False, ("Only in the experimental extended peer track (peer groups of 3); "
                           "there are no canonical frozen peer-relative results to open."), years
        if cov and cov.get("cross_statement_years"):
            cs = ", ".join(_period(y) for y in sorted(cov["cross_statement_years"]))
            return False, (f"No frozen peer group for the {(card.get('peer_sector') or 'company').replace('_', ' ')}"
                           f" sector, so there are no peer-relative results to open. The frozen "
                           f"corpus holds only cross-statement rule checks for it ({cs})."), years
        return False, "No frozen CCAI investigation outputs for this company.", years

    def catalog(self) -> dict[str, Any]:
        """Every CCAI company with what the frozen corpus holds for it and whether an
        investigation can be opened for it. Read-only."""
        coverage = self._frozen_coverage()
        cards = {t: self._company_card(row) for t, row in self._companies().items()}
        panel_sectors = {c["peer_sector"] for t, c in cards.items()
                         if (coverage.get(t) or {}).get("peer_relative_years")}
        out = []
        for t, card in sorted(cards.items()):
            cov = coverage.get(t)
            eligible, reason, years = self._eligibility(card, cov, panel_sectors)
            out.append({
                **card,
                "dataset_years": card["available_years"],
                "available_years": years,
                "cross_statement_years": sorted((cov or {}).get("cross_statement_years") or []),
                "eligible": eligible,
                "ineligible_reason": reason,
            })
        return {
            "companies": out,
            "eligible_count": sum(1 for c in out if c["eligible"]),
            "execution": EXECUTION,
            "eligibility_rule": "A company can be investigated when the frozen Phase 14 canonical "
                                "peer-relative results include it. Being in the FinSight company "
                                "list, or covered by another module, does not make it eligible.",
        }

    def _cards(self) -> dict[str, dict[str, Any]]:
        return {c["ticker"]: c for c in self.catalog()["companies"]}

    @staticmethod
    def _not_eligible(ticker: str, card: dict[str, Any]) -> InvestigationError:
        return InvestigationError("NOT_ELIGIBLE", f"{ticker}: {card['ineligible_reason']}",
                                  status=422, details={"reason": card["ineligible_reason"]})

    def suggest_peers(self, primary: str) -> dict[str, Any]:
        """Industry peers for ``primary``: same CCAI peer sector, CCAI-selectable, with
        reporting years in common. Ranked by how often the frozen pipeline actually used
        each company in the primary's leave-one-out peer groups."""
        cards = self._cards()
        ticker = (primary or "").strip().upper()
        if ticker not in cards:
            raise InvestigationError("UNKNOWN_PRIMARY", f"{ticker or 'The primary company'} is "
                                     "not a CCAI-selectable company.", status=404)
        prim = cards[ticker]
        if not prim["eligible"]:
            raise self._not_eligible(ticker, prim)
        used: dict[str, int] = {}
        for row in self._panel_rows(ticker):
            for peer in _split(row.get("peer_company_ids")):
                used[peer.upper()] = used.get(peer.upper(), 0) + 1
        suggested, excluded = [], []
        for t, base in sorted(cards.items()):
            if t == ticker or not base["eligible"]:
                continue
            card = dict(base)
            if card["peer_sector"] != prim["peer_sector"]:
                continue
            overlap = sorted(set(card["available_years"]) & set(prim["available_years"]))
            card["overlap_years"] = overlap
            card["pipeline_peer_group_appearances"] = used.get(t, 0)
            if not overlap:
                card["reason"] = ("No frozen peer-relative year in common with "
                                  f"{ticker} ({', '.join(map(str, prim['available_years'])) or 'none'}).")
                excluded.append(card)
                continue
            card["in_pipeline_peer_group"] = bool(used.get(t))
            card["reason"] = (
                (f"Pipeline peer of {ticker} ({used[t]} metric-year comparisons)"
                 if used.get(t) else
                 f"Same industry, not in {ticker}'s pipeline peer group")
                + f" · {len(overlap)} common year{'s' if len(overlap) != 1 else ''}"
            )
            suggested.append(card)
        suggested.sort(key=lambda c: (-c["pipeline_peer_group_appearances"],
                                      -len(c["overlap_years"]), c["ticker"]))
        return {
            "primary": prim,
            "suggested_peers": suggested[:MAX_PEERS],
            "excluded_peers": excluded,
            "method": "Same CCAI peer sector, with frozen peer-relative results and at least one "
                      "common year; ranked by how often the pipeline used the company in its "
                      "leave-one-out peer groups for the primary company. Automatic selection "
                      "takes the companies the pipeline actually used.",
        }

    # ---- request validation
    def _resolve(self, primary: str | None, peers: Iterable[str], years: Iterable[int] | None):
        cards = self._cards()
        ticker = (primary or "").strip().upper()
        if not ticker:
            raise InvestigationError("PRIMARY_REQUIRED", "Select a primary company.")
        if ticker not in cards:
            raise InvestigationError("UNKNOWN_PRIMARY", f"{ticker} is not a CCAI-selectable "
                                     "company.", status=404)
        prim = cards[ticker]
        if not prim["eligible"]:
            raise self._not_eligible(ticker, prim)
        peer_list: list[str] = []
        unknown: list[str] = []
        ineligible: list[str] = []
        for p in peers:
            t = (p or "").strip().upper()
            if not t or t in peer_list:
                continue
            if t == ticker:
                raise InvestigationError("PRIMARY_AS_PEER", f"{ticker} is the primary company "
                                         "and cannot also be a comparison company.")
            if t not in cards:
                unknown.append(t)
                continue
            if not cards[t]["eligible"]:
                ineligible.append(t)
                continue
            peer_list.append(t)
        if unknown:
            raise InvestigationError("UNKNOWN_PEER", "Not CCAI-selectable: " + ", ".join(unknown),
                                     details={"unknown": unknown})
        if ineligible:
            raise InvestigationError(
                "PEER_NOT_ELIGIBLE", "No frozen peer-relative results for: " + ", ".join(ineligible),
                status=422, details={"ineligible": ineligible})
        if not peer_list:
            raise InvestigationError("PEERS_REQUIRED", "Select at least one comparison company.")
        if len(peer_list) > MAX_PEERS:
            raise InvestigationError("TOO_MANY_PEERS", f"Select at most {MAX_PEERS} comparison "
                                     "companies.")
        year_list = sorted({int(y) for y in (years or [])})
        if any(not (YEAR_RANGE[0] <= y <= YEAR_RANGE[1]) for y in year_list):
            raise InvestigationError("INVALID_YEAR", "Reporting years must be four-digit years.")
        if not year_list:
            year_list = list(prim["available_years"])
        in_scope = sorted(set(year_list) & set(prim["available_years"]))
        if not in_scope:
            raise InvestigationError(
                "NO_DATA_IN_PERIOD",
                f"{ticker} has no frozen peer-relative results for "
                f"{', '.join(_period(y) for y in year_list)}. "
                f"Available: {', '.join(_period(y) for y in prim['available_years']) or 'none'}.",
                status=422, details={"available_years": prim["available_years"]})
        return cards, prim, peer_list, year_list, in_scope

    # ---- assembly
    def investigate(self, primary: str | None, peers: Iterable[str],
                    years: Iterable[int] | None = None, peer_mode: str = "manual") -> dict[str, Any]:
        cards, prim, peer_list, requested_years, years = self._resolve(primary, peers, years)
        companies = self._companies()
        ticker = prim["ticker"]
        year_set = set(years)

        coverage = self._coverage(cards, prim, peer_list, requested_years)
        included_peers = [c["ticker"] for c in coverage["companies"]
                          if c["role"] == "comparison" and c["included"]]

        unified = {f["finding_id"]: f for f in self.access.list_findings(corpus="phase13_unified",
                                                                          company_id=ticker)}
        explanations = {r["explanation_id"]: r for r in _rows(PHASE13_EXPLANATIONS)
                        if (r.get("company_id") or "").upper() == ticker}
        attribution = {r["finding_id"]: r for r in _rows(PHASE13_ATTRIBUTION)
                       if (r.get("company_id") or "").upper() == ticker}
        relationships = [r for r in _rows(PHASE13_RELATIONSHIPS)
                         if (r.get("company_id") or "").upper() == ticker]

        ctx = {
            "ticker": ticker, "years": year_set, "peers": included_peers, "unified": unified,
            "explanations": explanations, "attribution": attribution,
            "relationships": relationships, "companies": companies,
        }
        peer_relative = self._peer_relative(ctx)
        cross = self._cross_statement(ctx)
        historical = self._historical(ctx)

        anomalies = peer_relative["anomalies"] + cross["findings"] + historical["anomalies"]
        evidence = self._evidence(anomalies)
        by_finding: dict[str, list[str]] = {}
        ev_by_id = {ev["evidence_id"]: ev for ev in evidence}
        for ev in evidence:
            for fid in ev["finding_keys"]:
                by_finding.setdefault(fid, []).append(ev["evidence_id"])
        for a in anomalies:
            a["evidence_ids"] = by_finding.get(a["key"], [])
            a["evidence_available"] = bool(a["evidence_ids"])
            status, reason = _evidence_status(a, [ev_by_id[i] for i in a["evidence_ids"]])
            a["evidence_status"] = status
            a["evidence_status_label"] = EVIDENCE_STATUS_LABELS[status]
            a["evidence_status_reason"] = reason
        self._link_related(anomalies, relationships)

        counts = {
            "companies_analyzed": 1 + len(included_peers),
            "peer_relative_anomalies": len(peer_relative["anomalies"]),
            "cross_statement_inconsistencies": len(cross["findings"]),
            "cross_statement_detected": sum(1 for f in cross["findings"]
                                            if f["status"] == "detected_inconsistency"),
            "cross_statement_potential": sum(1 for f in cross["findings"]
                                             if f["status"] == "potential_inconsistency"),
            "historical_anomalies": len(historical["anomalies"]),
            "evidence_backed_findings": sum(1 for a in anomalies if a["evidence_available"]),
            "total_findings": len(anomalies),
            "evidence_items": len(evidence),
            "evidence_status": {k: sum(1 for a in anomalies if a["evidence_status"] == k)
                                for k in EVIDENCE_STATUS_LABELS},
            **_cross_check_counts(cross["rules"]),
        }
        config = {
            "primary": prim,
            "peers": [cards[p] for p in peer_list],
            "peer_mode": peer_mode if peer_mode in {"automatic", "manual"} else "manual",
            "requested_years": requested_years,
            "years": years,
            "period_label": (_period(years[0]) if len(years) == 1
                             else f"{_period(years[0])}–{_period(years[-1])}"),
            "industry": prim["industry"],
        }
        return {
            "config": config,
            "execution": EXECUTION,
            "modules": _module_status(counts),
            "coverage": coverage,
            "counts": counts,
            "executive_summary": self._summary(config, counts, included_peers, peer_relative,
                                               cross, historical),
            "peer_relative": peer_relative,
            "cross_statement": cross,
            "historical": historical,
            "evidence": evidence,
            "methodology": METHODOLOGY,
            "limitations": LIMITATIONS,
            "source": {
                "pipeline": "CCAI frozen research corpus (Phases 13-19)",
                "live_recomputation": False,
                "files": [
                    "data/processed/phase14/peer_anomaly_results.csv",
                    "data/processed/phase13/peer_anomaly_results.csv",
                    "data/processed/phase13/cross_statement_results.csv",
                    "data/processed/phase13/historical_anomaly_results.csv",
                    "data/processed/phase13/explanations.csv",
                    "data/processed/phase13/finding_relationships.csv",
                    "data/processed/phase13/finding_evidence.csv",
                ],
            },
            "dossier": {
                "href": f"/dossier?company={ticker}&report=cross_company",
                "consolidated_href": f"/dossier?company={ticker}",
            },
        }

    def _coverage(self, cards, prim, peer_list, requested_years) -> dict[str, Any]:
        req = set(requested_years)
        quarantines = self._quarantines()
        rows = []
        exclusions = []
        for role, ticker in [("primary", prim["ticker"])] + [("comparison", p) for p in peer_list]:
            card = dict(cards[ticker])
            available = set(card["available_years"])
            for y in sorted(req - available):
                in_dataset = y in set(card.get("dataset_years") or [])
                exclusions.append({
                    "ticker": ticker, "role": role, "year": y, "period": _period(y),
                    "reason": ("The CCAI dataset has this year, but it is outside the frozen "
                               "Phase 14 peer panel, so there is no peer-relative result."
                               if in_dataset else "No CCAI data for this year."),
                })
            quarantined = []
            for y in sorted(available & req):
                quarantined += [f"{_period(y)}: {q}" for q in quarantines.get((ticker, y), [])]
            in_scope = sorted(available & req)
            missing = sorted(req - available)
            panel_years = sorted({_int(r.get("financial_year")) for r in self._panel_rows(ticker)
                                  if _int(r.get("financial_year")) in req})
            included = bool(in_scope)
            note = None
            if not in_scope:
                note = ("No frozen peer-relative results in the selected period; excluded "
                        "from comparisons. "
                        f"Available: {', '.join(_period(y) for y in sorted(available)) or 'none'}.")
            elif missing:
                note = ("No frozen peer-relative results for "
                        + ", ".join(_period(y) for y in missing) + ".")
            rows.append({
                **card, "role": role, "years_in_scope": in_scope, "missing_years": missing,
                "peer_panel_years": panel_years, "included": included, "note": note,
                "quarantined_values": quarantined,
            })
        return {
            "companies": rows,
            "excluded": [r["ticker"] for r in rows if not r["included"]],
            "exclusions": exclusions,
            "note": "A company-year without data is excluded, never treated as zero or normal.",
        }

    # ---- peer-relative
    def _p13_peer_index(self, ticker: str) -> dict[tuple, dict[str, str]]:
        out = {}
        for r in _rows(PHASE13_PEER_RESULTS):
            if (r.get("company_id") or "").upper() != ticker or not _yes(r.get("is_anomaly")):
                continue
            out[(_int(r.get("financial_year")), r.get("financial_metric"),
                 _basis_key(r.get("reporting_basis")))] = r
        return out

    def _peer_relative(self, ctx) -> dict[str, Any]:
        ticker, years, peers = ctx["ticker"], ctx["years"], ctx["peers"]
        panel = _rows(PHASE14_PEER_RESULTS)
        # (year, metric, basis_key, track) -> {company: row}
        index: dict[tuple, dict[str, dict[str, str]]] = {}
        for r in panel:
            key = (_int(r.get("financial_year")), r.get("financial_metric"),
                   r.get("peer_basis_key") or _basis_key(r.get("reporting_basis")),
                   r.get("peer_track"))
            index.setdefault(key, {})[(r.get("company_id") or "").upper()] = r

        own = [r for r in panel if (r.get("company_id") or "").upper() == ticker]
        p13 = self._p13_peer_index(ticker)
        metrics: dict[tuple, dict[str, Any]] = {}
        anomalies: list[dict[str, Any]] = []
        seen_keys: set[tuple] = set()
        for r in sorted(own, key=lambda x: (x.get("peer_track") != CANONICAL_PEER_TRACK,
                                            x.get("financial_metric") or "",
                                            x.get("peer_basis_key") or "",
                                            _int(x.get("financial_year")) or 0)):
            year = _int(r.get("financial_year"))
            metric = r.get("financial_metric")
            basis = r.get("peer_basis_key") or _basis_key(r.get("reporting_basis"))
            track = r.get("peer_track")
            group = index.get((year, metric, basis, track), {})
            pipeline_peers = [p.upper() for p in _split(r.get("peer_company_ids"))]
            point = {
                "year": year, "period": _period(year), "in_scope": year in years,
                "peer_track": track,
                "company_value": _num(r.get("observed_value")),
                "peer_median": _num(r.get("peer_group_median")),
                "peer_mean": _num(r.get("peer_group_mean")),
                "peer_q1": _num(r.get("peer_group_q1")),
                "peer_q3": _num(r.get("peer_group_q3")),
                "iqr_lower_fence": _num(r.get("iqr_lower_fence")),
                "iqr_upper_fence": _num(r.get("iqr_upper_fence")),
                "peer_group_size": _int(r.get("peer_group_size")),
                "pipeline_peers": pipeline_peers,
                "is_anomaly": _yes(r.get("is_anomaly")),
                "selected_peer_values": [
                    {"ticker": p,
                     "value": _num(group[p].get("observed_value")) if p in group else None,
                     "in_pipeline_peer_group": p in pipeline_peers,
                     "note": None if p in group else "No comparable frozen value for this "
                                                      "metric, year and basis."}
                    for p in peers
                ],
            }
            if track == CANONICAL_PEER_TRACK:
                mkey = (metric, basis)
                block = metrics.setdefault(mkey, {
                    "metric": metric, "label": metric_label(metric),
                    "definition": METRIC_LABELS.get(metric, (None, None))[1],
                    "basis": basis, "series": [], "anomaly_years": [],
                })
                block["series"].append(point)
            if not point["is_anomaly"] or year not in years:
                continue
            dedupe = (year, metric, basis)
            corroboration = p13.get(dedupe)
            if dedupe in seen_keys:
                # Same anomaly on the sensitivity track: recorded on the canonical entry.
                for a in anomalies:
                    if a["dedupe_key"] == list(dedupe):
                        a["also_flagged_on_tracks"].append(track)
                continue
            seen_keys.add(dedupe)
            if track == CANONICAL_PEER_TRACK:
                metrics[(metric, basis)]["anomaly_years"].append(year)
            anomalies.append(self._peer_anomaly(ctx, r, point, corroboration, basis))

        # Phase 13 peer anomalies with no Phase 14 counterpart (e.g. a year outside Phase 14).
        for dedupe, row in p13.items():
            if dedupe in seen_keys or dedupe[0] not in years:
                continue
            seen_keys.add(dedupe)
            anomalies.append(self._p13_only_anomaly(ctx, row, dedupe))

        metric_list = sorted(metrics.values(), key=lambda m: (-len(m["anomaly_years"]), m["label"]))
        for m in metric_list:
            m["series"].sort(key=lambda p: p["year"] or 0)
        anomalies.sort(key=lambda a: (-(a["method_agreement_count"] or 0), a["period"] or "",
                                      a["metric"] or ""))
        return {
            "metrics": metric_list,
            "anomalies": anomalies,
            "canonical_track": CANONICAL_PEER_TRACK,
            "note": "Peer statistics are copied from the frozen Phase 14 rows (leave-one-out "
                    "peer group). Comparison-company values are their own frozen values for "
                    "the same metric, year and basis.",
        }

    def _explanation_for(self, ctx, finding_id: str | None) -> dict[str, Any] | None:
        if not finding_id:
            return None
        finding = ctx["unified"].get(finding_id)
        exp = ctx["explanations"].get((finding or {}).get("explanation_id") or "")
        if exp is None:
            return None
        return {
            "explanation_id": exp.get("explanation_id"),
            "text": exp.get("explanation_text"),
            "investigation_recommendation": exp.get("investigation_recommendation"),
            "limitations": exp.get("limitations"),
            "evidence_verification_status": exp.get("evidence_verification_status"),
            "combined_with_note": exp.get("combined_with_note"),
        }

    def _peer_anomaly(self, ctx, r, point, corroboration, basis) -> dict[str, Any]:
        metric = r.get("financial_metric")
        year = point["year"]
        p13_id = (corroboration or {}).get("anomaly_id")
        attribution = ctx["attribution"].get(p13_id or "") or {}
        methods = _split(r.get("methods_flagged"))
        small = (point["peer_group_size"] or 0) < 3
        severity = ("high" if len(methods) >= 3 else "medium" if len(methods) == 2 else "low")
        return {
            "key": f"peer::{r.get('anomaly_id')}",
            "dedupe_key": [year, metric, basis],
            "kind": "peer_relative",
            "anomaly_id": r.get("anomaly_id"),
            "finding_ids": [i for i in (r.get("anomaly_id"), p13_id) if i],
            "dossier_finding_id": f"ccai::{r.get('anomaly_id')}::peer_anomaly",
            "corpus": "phase14_peer",
            "metric": metric,
            "metric_label": metric_label(metric),
            "metric_definition": METRIC_LABELS.get(metric, (None, None))[1],
            "period": _period(year),
            "year": year,
            "basis": basis,
            "reporting_basis": r.get("reporting_basis"),
            "title": f"{metric_label(metric)} {r.get('anomaly_direction') or 'unusual'} than peers "
                     f"({_period(year)})",
            "company_value": point["company_value"],
            "peer_benchmark": point["peer_median"],
            "peer_mean": point["peer_mean"],
            "peer_q1": point["peer_q1"],
            "peer_q3": point["peer_q3"],
            "peer_group_size": point["peer_group_size"],
            "pipeline_peers": point["pipeline_peers"],
            "selected_peer_values": point["selected_peer_values"],
            "direction": r.get("anomaly_direction"),
            "deviation_signed": _num(r.get("deviation_signed")),
            "z_score": _num(r.get("z_score")),
            "modified_z_score": _num(r.get("modified_z_score")),
            "iqr_flag": r.get("iqr_flag"),
            "methods_flagged": methods,
            "method_agreement_count": _int(r.get("method_agreement_count")),
            "severity": severity,
            "severity_basis": "Number of statistical methods that flagged the value "
                              "(3 = high, 2 = medium, 1 = low); not a risk score.",
            "small_peer_group": small,
            "peer_track": r.get("peer_track"),
            "also_flagged_on_tracks": [],
            "historical_context": r.get("temporal_context_note") or None,
            "historical_yoy": _num(r.get("temporal_context_metric_yoy")),
            "detection_explanation": r.get("explanation"),
            "corroborated_by_phase13": p13_id,
            "explanation": self._explanation_for(ctx, p13_id),
            "contributing_items": _split(attribution.get("supporting_statement_items")) or None,
            "statements": [],
            "source_pdf_paths": _split(r.get("source_pdf_relative_paths")),
            "related": [],
        }

    def _p13_only_anomaly(self, ctx, row, dedupe) -> dict[str, Any]:
        year, metric, basis = dedupe
        methods = _split(row.get("methods_flagged"))
        aid = row.get("anomaly_id")
        attribution = ctx["attribution"].get(aid or "") or {}
        return {
            "key": f"peer13::{aid}",
            "dedupe_key": [year, metric, basis],
            "kind": "peer_relative",
            "anomaly_id": aid,
            "finding_ids": [aid],
            "dossier_finding_id": None,
            "corpus": "phase13_unified",
            "metric": metric,
            "metric_label": metric_label(metric),
            "metric_definition": METRIC_LABELS.get(metric, (None, None))[1],
            "period": _period(year),
            "year": year,
            "basis": basis,
            "reporting_basis": row.get("reporting_basis"),
            "title": f"{metric_label(metric)} {row.get('anomaly_direction') or 'unusual'} than "
                     f"peers ({_period(year)})",
            "company_value": _num(row.get("observed_value")),
            "peer_benchmark": _num(row.get("peer_group_median")),
            "peer_mean": _num(row.get("peer_group_mean")),
            "peer_q1": _num(row.get("peer_group_q1")),
            "peer_q3": _num(row.get("peer_group_q3")),
            "peer_group_size": _int(row.get("peer_group_size")),
            "pipeline_peers": [p.upper() for p in _split(row.get("peer_company_ids"))],
            "selected_peer_values": [],
            "direction": row.get("anomaly_direction"),
            "deviation_signed": _num(row.get("deviation_signed")),
            "z_score": _num(row.get("z_score")),
            "modified_z_score": _num(row.get("modified_z_score")),
            "iqr_flag": row.get("iqr_flag"),
            "methods_flagged": methods,
            "method_agreement_count": _int(row.get("method_agreement_count")),
            "severity": "high" if len(methods) >= 3 else "medium" if len(methods) == 2 else "low",
            "severity_basis": "Number of statistical methods that flagged the value "
                              "(3 = high, 2 = medium, 1 = low); not a risk score.",
            "small_peer_group": (_int(row.get("peer_group_size")) or 0) < 3,
            "peer_track": "phase13",
            "also_flagged_on_tracks": [],
            "historical_context": row.get("temporal_context_note") or None,
            "historical_yoy": _num(row.get("temporal_context_metric_yoy")),
            "detection_explanation": row.get("explanation"),
            "corroborated_by_phase13": None,
            "explanation": self._explanation_for(ctx, aid),
            "contributing_items": _split(attribution.get("supporting_statement_items")) or None,
            "statements": [],
            "source_pdf_paths": _split(row.get("source_pdf_relative_paths")),
            "related": [],
            "note": "Flagged in Phase 13 only (no Phase 14 row for this company-year-metric).",
        }

    # ---- cross-statement
    def _cross_statement(self, ctx) -> dict[str, Any]:
        ticker, years, peers = ctx["ticker"], ctx["years"], ctx["peers"]
        rows = [r for r in _rows(PHASE13_CROSS_RESULTS) if _int(r.get("financial_year")) in years]
        own = [r for r in rows if (r.get("company_id") or "").upper() == ticker]
        peer_status: dict[tuple, dict[str, str]] = {}
        for r in rows:
            t = (r.get("company_id") or "").upper()
            if t in peers:
                peer_status.setdefault((_int(r.get("financial_year")), r.get("rule_id")), {})[t] = \
                    r.get("detection_status") or "unknown"

        findings, rule_coverage = [], {}
        for r in sorted(own, key=lambda x: (_int(x.get("financial_year")) or 0, x.get("rule_id") or "")):
            year, rule = _int(r.get("financial_year")), r.get("rule_id")
            rule_name = r.get("rule_name")
            status = r.get("detection_status") or "unknown"
            cov = rule_coverage.setdefault(rule_name, {
                "rule_id": rule, "rule_name": rule_name,
                "label": CROSS_RULE_LABELS.get(rule_name, rule_name),
                "statements": r.get("statement_relationships"), "by_year": [],
            })
            cov["by_year"].append({"year": year, "period": _period(year),
                                   "basis": r.get("reporting_basis"), "status": status})
            if status not in FLAGGED_CROSS_STATUSES:
                continue
            aid = r.get("anomaly_id")
            observed = _pairs(r.get("observed_financial_values"))
            prior = _pairs(r.get("historical_comparison_values"))
            calculated = _pairs(r.get("calculated_growth_rates_and_ratios"))
            pages = _pairs(r.get("source_pdf_page_references"))
            indicators = []
            for name in _split(r.get("relevant_metric_names")):
                indicators.append({
                    "metric": name, "label": metric_label(name),
                    "current_value": _num(observed.get(name)),
                    "prior_value": _num(prior.get(name)),
                    "current_period": _period(year),
                    "prior_period": _period(year - 1) if year else None,
                    "pdf_page": _int(pages.get(name)),
                })
            ratios = [{"name": k, "value": _num(v)} for k, v in calculated.items()
                      if k not in observed]
            pstat = peer_status.get((year, rule), {})
            findings.append({
                "key": f"cross::{aid}",
                "kind": "cross_statement",
                "anomaly_id": aid,
                "finding_ids": [aid],
                "dossier_finding_id": None,
                "corpus": "phase13_unified",
                "rule_id": rule,
                "rule_name": rule_name,
                "title": f"{CROSS_RULE_LABELS.get(rule_name, rule_name)} ({_period(year)})",
                "metric": rule_name,
                "metric_label": CROSS_RULE_LABELS.get(rule_name, rule_name),
                "period": _period(year),
                "year": year,
                "basis": _basis_key(r.get("reporting_basis")),
                "reporting_basis": r.get("reporting_basis"),
                "statements": [STATEMENT_LABELS.get(s.strip(), s.strip())
                               for s in str(r.get("statement_relationships") or "").split("+")
                               if s.strip()],
                "indicators": indicators,
                "calculated": ratios,
                "detection_condition": r.get("detection_condition"),
                "direction": r.get("direction_of_deviation"),
                "status": status,
                "status_label": ("Detected inconsistency" if status == "detected_inconsistency"
                                 else "Potential inconsistency"),
                "severity": r.get("severity") or None,
                "historical_coverage": r.get("historical_coverage"),
                "evidence_completeness": r.get("evidence_completeness") or None,
                "detection_explanation": r.get("explanation"),
                "investigation_recommendation": r.get("investigation_recommendation"),
                "explanation": self._explanation_for(ctx, aid),
                "peer_context": [{"ticker": p, "status": pstat.get(p, "not_evaluated")}
                                 for p in peers],
                "source_pdf_paths": _split(r.get("source_pdf_relative_paths")),
                "related": [],
            })
        for cov in rule_coverage.values():
            cov["by_year"].sort(key=lambda x: x["year"] or 0)
        return {
            "findings": findings,
            "rules": sorted(rule_coverage.values(), key=lambda c: c["rule_id"] or ""),
            "note": "Detected and potential inconsistencies are unusual relationships between "
                    "statements. They are not proven accounting problems. 'Insufficient evidence' "
                    "means the rule could not be evaluated, not that the relationship is normal.",
        }

    # ---- historical
    def _historical(self, ctx) -> dict[str, Any]:
        ticker, years = ctx["ticker"], ctx["years"]
        rows = [r for r in _rows(PHASE13_HISTORICAL_RESULTS)
                if (r.get("company_id") or "").upper() == ticker]
        anomalies = []
        for r in rows:
            year = _int(r.get("financial_year"))
            if year not in years or not _yes(r.get("is_anomaly")):
                continue
            metric = r.get("financial_metric")
            methods = _split(r.get("methods_flagged"))
            aid = r.get("anomaly_id")
            anomalies.append({
                "key": f"hist::{aid}",
                "kind": "historical",
                "anomaly_id": aid,
                "finding_ids": [aid],
                "dossier_finding_id": None,
                "corpus": "phase13_unified",
                "metric": metric,
                "metric_label": metric_label(metric),
                "title": f"{metric_label(metric)} year-on-year change ({_period(year)})",
                "period": _period(year),
                "year": year,
                "prior_period": _period(_int(r.get("prior_financial_year"))),
                "basis": _basis_key(r.get("reporting_basis")),
                "reporting_basis": r.get("reporting_basis"),
                "current_value": _num(r.get("current_value_pkr")),
                "prior_value": _num(r.get("prior_value_pkr")),
                "absolute_change": _num(r.get("absolute_change_pkr")),
                "percent_change": _num(r.get("percent_change")),
                "change_pool_median": _num(r.get("change_pool_median")),
                "change_pool_size": _int(r.get("change_pool_size")),
                "z_score": _num(r.get("z_score")),
                "modified_z_score": _num(r.get("modified_z_score")),
                "methods_flagged": methods,
                "method_agreement_count": _int(r.get("method_agreement_count")),
                "severity": "high" if len(methods) >= 3 else "medium" if len(methods) == 2 else "low",
                "direction": r.get("anomaly_direction"),
                "statements": [s for s in {_statement_of_oid(o)
                                           for o in _split(r.get("source_observation_ids"))} if s],
                "detection_explanation": r.get("explanation"),
                "explanation": self._explanation_for(ctx, aid),
                "source_pdf_paths": _split(r.get("source_pdf_relative_paths")),
                "related": [],
            })
        anomalies.sort(key=lambda a: (a["period"] or "", a["metric"] or ""))
        return {"anomalies": anomalies,
                "note": "Year-on-year changes compared with a pool of changes (frozen Phase 13)."}

    # ---- evidence
    def _evidence(self, anomalies: list[dict[str, Any]]) -> list[dict[str, Any]]:
        from .pdf_source import pdf_available, pdf_url

        validation = {r.get("source_observation_id"): r.get("validation_status")
                      for r in _rows(PHASE13_FINDING_EVIDENCE) if r.get("source_observation_id")}
        out: dict[str, dict[str, Any]] = {}
        for a in anomalies:
            for fid in a["finding_ids"]:
                for corpus in ("phase13_unified", "phase14_peer"):
                    detail = self.access.finding_detail(fid, corpus=corpus)
                    if detail.get("status") != "ok":
                        continue
                    for ev in detail["data"].get("evidence") or []:
                        eid = ev.get("evidence_id")
                        if not eid:
                            continue
                        if eid in out:
                            if a["key"] not in out[eid]["finding_keys"]:
                                out[eid]["finding_keys"].append(a["key"])
                            continue
                        path = ev.get("pdf_relative_path")
                        page = ev.get("pdf_page")
                        description = ev.get("description") or ""
                        label = description.split(": ", 1)[1] if ": " in description else None
                        oid = ev.get("observation_id") or ""
                        allowlisted = bool(ev.get("allowlisted"))
                        available = allowlisted and pdf_available(path)
                        out[eid] = {
                            "evidence_id": eid,
                            "finding_keys": [a["key"]],
                            "company": (oid.split("_")[0] if oid else None) or a.get("ticker"),
                            "metric": ev.get("metric_name"),
                            "metric_label": metric_label(ev.get("metric_name")),
                            "statement_label": label,
                            "statement": _statement_of_oid(oid) if oid else None,
                            "financial_value": _num(ev.get("financial_value")),
                            "currency": ev.get("currency"),
                            "unit": ev.get("unit"),
                            "period": _period(_int(ev.get("financial_year"))),
                            "reporting_basis": ev.get("reporting_basis"),
                            "report_name": ev.get("report_filename"),
                            "pdf_path": path,
                            "pdf_page": _int(page),
                            "pdf_allowlisted": allowlisted,
                            "pdf_available": available,
                            "pdf_url": pdf_url(path, page) if available else None,
                            "observation_id": oid or None,
                            "extraction_status": (ev.get("provenance") or {}).get("extraction_status"),
                            "missing_fields": ev.get("missing_fields") or [],
                            "validation_status": validation.get(oid) or None,
                            "validation_label": VALIDATION_LABELS.get(validation.get(oid) or "",
                                                                      "Validation not recorded"),
                        }
                    break
        return sorted(out.values(), key=lambda e: (e["period"] or "", e["metric"] or "",
                                                   e["evidence_id"]))

    def _link_related(self, anomalies, relationships) -> None:
        by_id: dict[str, dict[str, Any]] = {}
        for a in anomalies:
            for fid in a["finding_ids"]:
                by_id[fid] = a
        for rel in relationships:
            if (rel.get("relationship_type") or "") in ("", "not_related"):
                continue
            a = by_id.get(rel.get("source_finding_id_1") or "")
            b = by_id.get(rel.get("source_finding_id_2") or "")
            if not a or not b or a is b:
                continue
            for x, y in ((a, b), (b, a)):
                x["related"].append({
                    "key": y["key"], "title": y["title"],
                    "relationship_type": rel.get("relationship_type"),
                    "shared_concept": rel.get("shared_financial_concept") or None,
                    "reason": rel.get("relationship_reason"),
                    "independent_confirmation": _yes(rel.get("independent_confirmation")),
                })

    # ---- summary
    @staticmethod
    def _summary(config, counts, peers, peer_relative, cross, historical) -> list[str]:
        prim = config["primary"]
        lines = [
            f"{prim['name']} ({prim['ticker']}, {prim['industry']}) was examined for "
            f"{config['period_label']} against {len(peers)} comparison "
            f"compan{'y' if len(peers) == 1 else 'ies'}"
            + (f" ({', '.join(peers)})." if peers else "."),
        ]
        parts = []
        n = counts["peer_relative_anomalies"]
        if n:
            multi = sum(1 for a in peer_relative["anomalies"] if (a["method_agreement_count"] or 0) >= 2)
            metrics = sorted({a["metric_label"] for a in peer_relative["anomalies"]})
            parts.append(f"{n} peer-relative anomal{'y' if n == 1 else 'ies'} "
                         f"({multi} flagged by two or more methods; metrics: {', '.join(metrics)})")
        else:
            parts.append("no peer-relative anomalies")
        c = counts["cross_statement_inconsistencies"]
        if c:
            rules = sorted({f["metric_label"] for f in cross["findings"]})
            parts.append(f"{c} cross-statement inconsistenc{'y' if c == 1 else 'ies'} "
                         f"({counts['cross_statement_detected']} detected, "
                         f"{counts['cross_statement_potential']} potential; {', '.join(rules)})")
        else:
            parts.append("no cross-statement inconsistencies")
        h = counts["historical_anomalies"]
        parts.append(f"{h} historical year-on-year anomal{'y' if h == 1 else 'ies'}" if h
                     else "no historical year-on-year anomalies")
        lines.append("The frozen CCAI pipeline recorded " + "; ".join(parts) + ".")
        lines.append(f"{counts['evidence_backed_findings']} of {counts['total_findings']} findings "
                     "link to statement values in the original annual reports.")
        not_evaluable = sum(1 for rule in cross["rules"] for y in rule["by_year"]
                            if y["status"] == "insufficient_evidence")
        if not_evaluable:
            lines.append(f"{not_evaluable} cross-statement rule check(s) could not be evaluated "
                         "for lack of data; that is not evidence of normal results.")
        lines.append("These are investigative signals for review, not findings of misstatement "
                     "or fraud.")
        return lines


def _expected_inputs(a: dict[str, Any]) -> list[set[str]]:
    if a["kind"] == "peer_relative":
        return METRIC_INPUTS.get(a.get("metric") or "", [])
    if a["kind"] == "cross_statement":
        names = {i["metric"] for i in a.get("indicators") or [] if i.get("metric")}
        return [names] if names else []
    return [{a["metric"]}] if a.get("metric") else []


def _evidence_status(a: dict[str, Any], items: list[dict[str, Any]]) -> tuple[str, str]:
    """Classify a finding's statement evidence from what the lineage recorded. Never guesses:
    'partial' means some of the inputs the metric needs have no linked statement value."""
    if not items:
        return "unavailable", ("No statement value is linked to this finding in the CCAI "
                               "evidence lineage.")
    failed = [e for e in items if e.get("validation_status") == "failed_crosscheck"]
    if failed:
        return "inconclusive", (f"{len(failed)} linked value(s) failed the pipeline's "
                                "cross-check; read the source page before relying on them.")
    have = {e.get("metric") for e in items if e.get("metric")}
    sets = _expected_inputs(a)
    if sets and not any(s <= have for s in sets):
        need = min(sets, key=lambda s: len(s - have))
        missing = sorted(need - have)
        return "partial", ("No linked statement value for "
                           + ", ".join(metric_label(m) for m in missing) + ".")
    if a["kind"] == "cross_statement" and (a.get("evidence_completeness") or "") not in ("", "complete"):
        return "partial", ("The pipeline recorded the evidence for this rule as "
                           f"'{str(a['evidence_completeness']).replace('_', ' ')}'.")
    return "available", (f"{len(items)} statement value(s) with report, page and label from the "
                         "CCAI evidence lineage.")


def _cross_check_counts(rules: list[dict[str, Any]]) -> dict[str, int]:
    checks = [y["status"] for r in rules for y in r["by_year"]]
    return {
        "cross_statement_checks": len(checks),
        "cross_statement_not_flagged": sum(1 for s in checks if s == "not_flagged"),
        "cross_statement_not_evaluable": sum(1 for s in checks if s == "insufficient_evidence"),
    }


def _module_status(counts: dict[str, Any]) -> list[dict[str, str]]:
    def state(n: int, evaluated: bool = True) -> str:
        return "findings" if n else ("no_findings" if evaluated else "not_evaluable")
    checks = counts["cross_statement_checks"]
    evaluated = checks - counts["cross_statement_not_evaluable"]
    return [
        {"module": "Peer-relative anomalies", "source": "Phase 14 canonical peer panel",
         "state": state(counts["peer_relative_anomalies"])},
        {"module": "Cross-statement rules", "source": "Phase 13 rules R1-R5",
         "state": (state(counts["cross_statement_inconsistencies"], evaluated > 0)
                   if checks else "not_evaluable")},
        {"module": "Historical year-on-year", "source": "Phase 13 historical detector",
         "state": state(counts["historical_anomalies"])},
        {"module": "Live re-computation", "source": "Not integrated: CCAI detectors are a "
         "frozen research batch", "state": "not_integrated"},
    ]


_SERVICE: InvestigationService | None = None


def get_investigation_service() -> InvestigationService:
    global _SERVICE
    from .service_boundary import get_data_access

    access = get_data_access()
    if _SERVICE is None or _SERVICE.access is not access:
        _SERVICE = InvestigationService(access)
    return _SERVICE
