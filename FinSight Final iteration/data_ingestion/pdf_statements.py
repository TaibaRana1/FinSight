"""Extract financial statement line items from annual/quarterly PDF filings.

Prioritises audited consolidated statements (SOFP / P&L) over analytical pages
such as DuPont charts. Ambiguous or curated-mismatched values are flagged
needs_review=True and are never treated as verified facts.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REQUIRED_FIELDS = (
    "Revenue",
    "CostOfRevenue",
    "GrossProfit",
    "NetIncome",
    "CurrentAssets",
    "CurrentLiabilities",
    "TotalLiabilities",
    "TotalEquity",
)

# Ordered P&L labels as they appear on Systems Limited consolidated P&L pages.
PL_LINE_LABELS: list[tuple[str, re.Pattern[str]]] = [
    ("Revenue", re.compile(r"revenue\s+from\s+contracts\s+with\s+customers", re.I)),
    ("CostOfRevenue", re.compile(r"cost\s+of\s+revenue", re.I)),
    ("GrossProfit", re.compile(r"^gross\s+profit$", re.I)),
    ("_selling", re.compile(r"selling\s+and\s+distribution|distribution\s+expenses", re.I)),
    ("_admin", re.compile(r"administrative\s+expenses", re.I)),
    ("_rnd", re.compile(r"research\s*(?:&|and)\s*development", re.I)),
    ("_impairment_fa", re.compile(r"impairment\s+losses.*financial\s+assets|"
                                   r"\(impairment\s+losses\).*financial\s+assets", re.I)),
    ("_other_opex", re.compile(r"other\s+operating\s+expenses", re.I)),
    ("_operating_profit", re.compile(r"^operating\s+profit$", re.I)),
    ("_other_income", re.compile(r"^other\s+income$", re.I)),
    ("_share_of_loss", re.compile(r"share\s+of\s+loss", re.I)),
    ("_impairment_assoc", re.compile(r"impairment\s+loss\s+on\s+investment\s+in\s+associates", re.I)),
    ("_finance_costs", re.compile(r"finance\s+costs", re.I)),
    ("_pbt_levy", re.compile(r"profit\s+before\s+taxation\s+and\s+levy", re.I)),
    ("_levy", re.compile(r"^levy$", re.I)),
    ("_pbt", re.compile(r"^profit\s+before\s+taxation$", re.I)),
    ("_taxation", re.compile(r"^taxation$", re.I)),
    ("NetIncome", re.compile(r"^profit\s+for\s+the\s+year$", re.I)),
]

AMOUNT_RE = re.compile(
    r"(?<![\d.])"
    r"(?P<neg>\()?(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d{6,}(?:\.\d+)?)"
    r"(?(neg)\))"
)

PERIOD_RE = re.compile(
    r"(?:year\s+ended|for\s+the\s+year\s+ended|as\s+at)\s+"
    r"(?:31\s+)?(?:december|dec)[,\s]+(?P<year>20\d{2})",
    re.I,
)
ANNUAL_RE = re.compile(r"annual\s+report\s*(?P<year>20\d{2})", re.I)
FY_RE = re.compile(r"\bFY\s*(?P<year>20\d{2})\b", re.I)
YEAR_HEADER_RE = re.compile(r"\b(20\d{2})\b\s*\n?\s*Rupees", re.I)

ANALYTICAL_PENALTY_TERMS = (
    "dupont",
    "roe ",
    "roe\n",
    "assets turnover",
    "profit margin",
    "equity multiplier",
)


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def default_reports_dir() -> Path:
    return project_root() / "data" / "reports"


def default_ingestion_dir() -> Path:
    return project_root() / "data" / "ingestion"


def default_curated_raw_path() -> Path:
    return project_root() / "data" / "raw" / "SYS" / "SYS_annual.json"


def _parse_number(raw: str) -> float | None:
    text = raw.strip().replace(",", "")
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1]
    if not text:
        return None
    try:
        value = float(text)
    except ValueError:
        return None
    return -value if negative else value


def _normalize_whitespace(text: str) -> str:
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _detect_period(text: str, filename: str) -> dict[str, Any]:
    for rx in (PERIOD_RE, ANNUAL_RE, FY_RE):
        match = rx.search(text[:12000]) or rx.search(filename)
        if match:
            year = match.group("year")
            return {
                "period": f"FY{year}",
                "period_end": f"{year}-12-31",
                "period_kind": "annual",
                "confidence": "high" if rx is PERIOD_RE else "medium",
                "year": int(year),
            }
    return {
        "period": None,
        "period_end": None,
        "period_kind": "unknown",
        "confidence": "low",
        "year": None,
    }


def _detect_currency(text: str) -> tuple[str, str]:
    if re.search(r"\bRupees\b|\bPKR\b|\bRs\.?\b", text[:8000], re.I):
        return "PKR", "high"
    return "PKR", "medium"


def _page_kind(text: str) -> str:
    low = text.lower()
    # DuPont / ratio dashboards often paste a mini P&L graphic — never treat as audited.
    if "dupont" in low or "equity multiplier" in low or "assets turnover" in low:
        return "analytical"
    # Require the consolidated statement title — ignore company/separate statements.
    if "consolidated statement of financial position" in low and "as at december" in low:
        return "sofp"
    if (
        "consolidated statement of profit or loss" in low
        and "for the year ended december" in low
        and "revenue from contracts with customers" in low
    ):
        return "pl"
    return "other"


def _header_year(text: str) -> int | None:
    match = re.search(
        r"(?:as\s+at|for\s+the\s+year\s+ended)\s+(?:31\s+)?december[,\s]+(20\d{2})",
        text,
        re.I,
    )
    if match:
        return int(match.group(1))
    return None


def _score_page(text: str, page_no: int, total_pages: int) -> tuple[int, str]:
    kind = _page_kind(text)
    low = text.lower()
    score = 0
    if kind == "sofp":
        score += 100
    elif kind == "pl":
        score += 100
    elif kind == "analytical":
        score -= 80
    if "revenue from contracts with customers" in low:
        score += 20
    if "as at december" in low or "for the year ended december" in low:
        score += 20
    # Strongly prefer the late audited packet (avoid mid-book condensed duplicates).
    if total_pages:
        if page_no >= int(total_pages * 0.65):
            score += 40
        elif page_no >= int(total_pages * 0.55):
            score += 15
        elif page_no < int(total_pages * 0.45) and kind in {"pl", "sofp"}:
            score -= 50
    money_count = len(list(AMOUNT_RE.finditer(text)))
    if money_count >= 8:
        score += 5
    # Later pages win ties among true consolidated statements.
    score += min(page_no // 20, 15)
    return score, kind


def extract_pdf_pages(path: Path, *, max_pages: int | None = None) -> dict[str, Any]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    total = len(reader.pages)
    limit = total if max_pages is None else min(total, max_pages)

    def _scan(start: int, end: int) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []
        for i in range(start, end):
            page_no = i + 1
            text = _normalize_whitespace(reader.pages[i].extract_text() or "")
            if not text:
                continue
            score, kind = _score_page(text, page_no, total)
            if score <= 0 and kind == "other":
                continue
            found.append(
                {
                    "page": page_no,
                    "text": text,
                    "score": score,
                    "kind": kind,
                    "char_count": len(text),
                }
            )
        return found

    # Large annual reports: prefer the late audited packet first (much faster).
    pages: list[dict[str, Any]] = []
    pages_scanned = 0
    if limit > 120:
        late_start = int(limit * 0.55)
        pages = _scan(late_start, limit)
        pages_scanned = limit - late_start
        audited_late = [p for p in pages if p["kind"] in {"pl", "sofp"}]
        has_pl = any(p["kind"] == "pl" for p in audited_late)
        has_sofp = any(p["kind"] == "sofp" for p in audited_late)
        if not (has_pl and has_sofp):
            early = _scan(0, late_start)
            pages.extend(early)
            pages_scanned = limit
    else:
        pages = _scan(0, limit)
        pages_scanned = limit

    pages.sort(key=lambda p: (-p["score"], p["page"]))
    audited = [p for p in pages if p["kind"] in {"pl", "sofp"}]
    other = [p for p in pages if p["kind"] not in {"pl", "sofp"} and p["score"] > 0]
    keep = sorted(audited + other[:5], key=lambda p: p["page"])
    seen = set()
    unique = []
    for p in keep:
        if p["page"] in seen:
            continue
        seen.add(p["page"])
        unique.append(p)
    joined = "\n\n".join(p["text"] for p in unique)
    return {
        "source_path": str(path),
        "source_name": path.name,
        "page_count": total,
        "pages_scanned": pages_scanned,
        "pages": unique,
        "text": joined,
        "audited_pages": [p["page"] for p in audited],
    }


def _extract_amounts(text: str) -> list[dict[str, Any]]:
    amounts: list[dict[str, Any]] = []
    for match in AMOUNT_RE.finditer(text):
        raw = match.group(0)
        value = _parse_number(raw)
        if value is None:
            continue
        # Skip EPS-like tiny decimals already excluded by pattern; keep large ints.
        if abs(value) < 1000:
            continue
        amounts.append(
            {
                "raw": raw,
                "value": value,
                "abs_value": abs(value),
                "start": match.start(),
                "end": match.end(),
            }
        )
    return amounts


def _split_label_lines(text: str) -> list[str]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return lines


def _match_pl_labels(lines: list[str]) -> list[tuple[str, str]]:
    """Return ordered (metric_or_placeholder, line_text) for recognised P&L lines."""
    matched: list[tuple[str, str]] = []
    used = set()
    for line in lines:
        for metric, pattern in PL_LINE_LABELS:
            if metric in used and not metric.startswith("_"):
                continue
            if pattern.search(line):
                # Stop before attributable / EPS block for NetIncome mapping integrity
                if metric.startswith("_") is False or True:
                    matched.append((metric, line))
                    used.add(metric)
                break
        if re.search(r"^attributable\s+to", line, re.I):
            break
        if re.search(r"^earnings\s+per\s+share", line, re.I):
            break
    return matched


def _pl_year_columns(amounts: list[dict[str, Any]], label_count: int) -> tuple[list[float], list[float]]:
    """Split P&L amount stream into primary/comparative year columns."""
    values = [a["abs_value"] if False else a["value"] for a in amounts]
    # Drop trailing EPS-like values (< 1000 already dropped). Keep statement body.
    # Primary column length ~= number of P&L rows before attributable block.
    if label_count <= 0:
        return [], []
    # Amounts often include duplicated profit attribution rows; take 2 * label_count window.
    body = values[: max(label_count * 2 + 6, label_count)]
    # Find split: after first NetIncome-sized sequence, comparative year restarts with Revenue-scale number.
    if len(body) >= label_count * 2:
        primary = body[:label_count]
        comparative = body[label_count : label_count * 2]
        return primary, comparative
    # Fallback: split in half
    mid = len(body) // 2
    return body[:mid], body[mid:]


def extract_pl_fields(
    text: str,
    *,
    page: int,
    source_name: str,
    primary_year: int | None,
) -> dict[str, dict[str, Any]]:
    """Extract P&L headline fields from an audited consolidated profit-or-loss page.

    Systems Limited PDFs emit the numeric columns first, then labels. The amount
    stream can include expense subtotals that are not labelled, so we do NOT map
    strictly by label index. Instead:

    - Revenue / COGS / Gross profit = first three statement amounts
    - Net income = profit-for-the-year identity (amount repeated after NCI line)
    """
    low = text.lower()
    if "revenue from contracts with customers" not in low and "profit for the year" not in low:
        return {}

    # Prefer amounts before the label block when present.
    cut = low.find("revenue from contracts with customers")
    amount_region = text[:cut] if cut > 0 else text
    amounts = _extract_amounts(amount_region)
    if len(amounts) < 4:
        amounts = _extract_amounts(text)
    if len(amounts) < 4:
        return {}

    values = [a["value"] for a in amounts]
    abs_values = [abs(v) for v in values]

    revenue = abs_values[0]
    cogs = abs_values[1]
    gross = abs_values[2]

    fields: dict[str, dict[str, Any]] = {}
    reasons_gp: list[str] = []
    conf_gp = "high"
    needs_gp = False
    if revenue and abs((revenue - cogs) - gross) / revenue > 0.01:
        needs_gp = True
        conf_gp = "medium"
        reasons_gp.append("gross_profit_identity_soft_fail")

    def _pl_field(metric: str, value: float, label: str, **extra: Any) -> None:
        payload = {
            "metric": metric,
            "value": float(value),
            "unit": "PKR",
            "label_in_source": label,
            "source_document": source_name,
            "pdf_page": page,
            "span_text": label,
            "statement": "Consolidated Statement of Profit or Loss",
            "statement_basis": "consolidated",
            "column": f"FY{primary_year}" if primary_year else "primary",
            "confidence": extra.get("confidence", "high"),
            "needs_review": extra.get("needs_review", False),
            "review_reasons": extra.get("review_reasons", []),
            "extraction_method": "audited_pl_structural",
            "candidate_rank_score": 100,
        }
        fields[metric] = payload

    _pl_field("Revenue", revenue, "Revenue from contracts with customers - net")
    _pl_field("CostOfRevenue", cogs, "Cost of revenue")
    _pl_field(
        "GrossProfit",
        gross,
        "Gross profit",
        confidence=conf_gp,
        needs_review=needs_gp,
        review_reasons=reasons_gp,
    )

    # Profit for the year pattern: P, equity_holders≈P, NCI(small), P
    # Collect all candidates in the primary half of the amount stream; take the last.
    profit_candidates: list[float] = []
    mid = max(8, len(abs_values) // 2)
    for i in range(min(len(abs_values) - 3, mid + 5)):
        p0, holders, nci, p1 = (
            abs_values[i],
            abs_values[i + 1],
            abs_values[i + 2],
            abs_values[i + 3],
        )
        if p0 < 1_000_000_000:
            continue
        if abs(p0 - p1) > 1:
            continue
        if abs(holders - p0) > max(5_000_000, 0.02 * p0):
            continue
        if nci > max(50_000_000, 0.05 * p0):
            continue
        profit_candidates.append(p0)

    net_income = profit_candidates[-1] if profit_candidates else None

    if net_income is None:
        # Fallback: taxation (negative) followed by profit, preferring later matches
        # in the primary block and requiring tax < 30% of following profit.
        fallback = None
        for i in range(2, min(len(values) - 1, mid)):
            if values[i] < 0 and abs_values[i + 1] > 1_000_000_000:
                tax = abs_values[i]
                profit = abs_values[i + 1]
                if tax < 0.30 * profit:
                    fallback = profit
        net_income = fallback

    if net_income is not None:
        _pl_field("NetIncome", net_income, "Profit for the year")

    return fields


def extract_sofp_fields(
    text: str,
    *,
    page: int,
    source_name: str,
    primary_year: int | None,
) -> dict[str, dict[str, Any]]:
    """Extract SOFP totals using structural anchors on consolidated position pages."""
    amounts = _extract_amounts(text)
    if len(amounts) < 10:
        return {}

    values = [a["abs_value"] for a in amounts]
    fields: dict[str, dict[str, Any]] = {}

    # TOTAL ASSETS appears twice (assets side + equity & liabilities side).
    from collections import Counter

    counts = Counter(values)
    double_totals = sorted(
        [v for v, c in counts.items() if c >= 2 and v > 10_000_000_000],
        reverse=True,
    )
    total_assets = double_totals[0] if double_totals else None
    current_assets = None
    if total_assets is not None:
        idx = values.index(total_assets)
        if idx > 0:
            current_assets = values[idx - 1]

    # Total equity: equity_ex_nci + NCI = total_equity
    total_equity = None
    for i in range(len(values) - 2):
        left, nci, total = values[i], values[i + 1], values[i + 2]
        if (
            nci < 50_000_000
            and left > 1_000_000_000
            and abs((left + nci) - total) <= 5
            and total > 10_000_000_000
            and (total_assets is None or total < total_assets)
        ):
            total_equity = total
            break

    noncurrent_liab = None
    current_liab = None
    if total_equity is not None and total_assets is not None:
        target_liab = total_assets - total_equity
        try:
            eq_idx = values.index(total_equity)
        except ValueError:
            eq_idx = None
        if eq_idx is not None:
            window = values[eq_idx + 1 : eq_idx + 50]
            # Find NCL + CL pair that reconstructs total liabilities.
            for i, ncl in enumerate(window):
                if not (100_000_000 < ncl < total_equity):
                    continue
                for cl in window[i + 1 :]:
                    if cl == total_assets:
                        break
                    if abs((ncl + cl) - target_liab) <= 5:
                        noncurrent_liab = ncl
                        current_liab = cl
                        break
                if current_liab is not None:
                    break

    def _field(metric: str, value: float | None, label: str, method: str) -> None:
        if value is None:
            return
        fields[metric] = {
            "metric": metric,
            "value": float(value),
            "unit": "PKR",
            "label_in_source": label,
            "source_document": source_name,
            "pdf_page": page,
            "span_text": label,
            "statement": "Consolidated Statement of Financial Position",
            "statement_basis": "consolidated",
            "column": f"FY{primary_year}" if primary_year else "primary",
            "confidence": "high",
            "needs_review": False,
            "review_reasons": [],
            "extraction_method": method,
            "candidate_rank_score": 95,
        }

    _field("CurrentAssets", current_assets, "Current assets (total)", "audited_sofp_structure")
    _field("TotalEquity", total_equity, "Total equity (including NCI)", "audited_sofp_structure")
    _field(
        "CurrentLiabilities",
        current_liab,
        "Current liabilities (total)",
        "audited_sofp_structure",
    )
    if noncurrent_liab is not None and current_liab is not None:
        _field(
            "TotalLiabilities",
            noncurrent_liab + current_liab,
            "Non-current liabilities + Current liabilities",
            "audited_sofp_derived_sum",
        )
        fields["TotalLiabilities"]["components"] = {
            "NonCurrentLiabilities": noncurrent_liab,
            "CurrentLiabilities": current_liab,
        }
    return fields


def _load_curated_values(
    path: Path | None = None,
    *,
    prefer_ar2024_originals: bool = False,
) -> dict[tuple[str, str], float]:
    """Load curated reference values for confidence checks.

    When prefer_ar2024_originals=True (AR2024 PDF), FY2024 uses AR2024 original
    figures from restatement metadata where available — not AR2025 restated working values.
    """
    curated_path = path or default_curated_raw_path()
    if not curated_path.exists():
        return {}
    raw = json.loads(curated_path.read_text(encoding="utf-8"))
    out: dict[tuple[str, str], float] = {}
    for period, block in (raw.get("periods") or {}).items():
        for metric, field in (block.get("fields") or {}).items():
            if field.get("value") is not None:
                out[(period, metric)] = float(field["value"])
        if prefer_ar2024_originals and period == "FY2024":
            restatement = block.get("cross_check_vs_AR2024_original") or {}
            for section in ("matches", "differences"):
                for metric, payload in (restatement.get(section) or {}).items():
                    if "ar2024_original" in payload:
                        out[(period, metric)] = float(payload["ar2024_original"])
            # Derive TotalLiabilities original if components available via differences/matches
            ncl = (restatement.get("matches") or {}).get("NonCurrentLiabilities", {}).get(
                "ar2024_original"
            )
            cl = out.get(("FY2024", "CurrentLiabilities"))
            if ncl is not None and cl is not None:
                out[("FY2024", "TotalLiabilities")] = float(ncl) + float(cl)
    return out


def _apply_curated_confidence(
    fields: dict[str, dict[str, Any]],
    *,
    period: str | None,
    curated: dict[tuple[str, str], float],
    relative_tol: float = 0.005,
) -> None:
    for metric, field in fields.items():
        reasons = list(field.get("review_reasons") or [])
        value = field.get("value")
        if period and (period, metric) in curated and value is not None:
            expected = curated[(period, metric)]
            field["curated_reference_value"] = expected
            if expected == 0:
                agree = value == 0
            else:
                agree = abs(value - expected) / abs(expected) <= relative_tol
            field["curated_values_agree"] = agree
            if not agree:
                field["needs_review"] = True
                field["confidence"] = "low"
                reasons.append(
                    f"mismatch_vs_curated expected={expected} got={value}"
                )
        elif period and metric in REQUIRED_FIELDS:
            # No curated row for comparison — keep structural confidence but note it.
            field.setdefault("curated_values_agree", None)
        field["review_reasons"] = reasons
        if field.get("needs_review") and field.get("confidence") == "high":
            field["confidence"] = "medium"


def _rank_and_select(
    candidates: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Select best candidate per metric without largest-absolute-value rule."""
    by_metric: dict[str, list[dict[str, Any]]] = {}
    for cand in candidates:
        by_metric.setdefault(cand["metric"], []).append(cand)

    selected: dict[str, dict[str, Any]] = {}
    alternates: list[dict[str, Any]] = []
    ambiguous: list[dict[str, Any]] = []

    for metric, items in by_metric.items():
        ranked = sorted(
            items,
            key=lambda c: (
                c.get("candidate_rank_score", 0),
                1 if c.get("statement_basis") == "consolidated" else 0,
                1 if "audited" in (c.get("extraction_method") or "") else 0,
                -(1 if c.get("needs_review") else 0),
            ),
            reverse=True,
        )
        best = dict(ranked[0])
        if len(ranked) > 1:
            second = ranked[1]
            # If top two are close in score but disagree materially, mark ambiguous.
            if (
                abs(best.get("candidate_rank_score", 0) - second.get("candidate_rank_score", 0)) <= 5
                and best.get("value") != second.get("value")
            ):
                best["needs_review"] = True
                best["confidence"] = "low"
                best["review_reasons"] = list(best.get("review_reasons") or []) + [
                    "ambiguous_competing_candidates"
                ]
                ambiguous.append(
                    {
                        "metric": metric,
                        "candidates": [
                            {"value": best.get("value"), "page": best.get("pdf_page"), "method": best.get("extraction_method")},
                            {"value": second.get("value"), "page": second.get("pdf_page"), "method": second.get("extraction_method")},
                        ],
                    }
                )
        selected[metric] = best
        alternates.extend(ranked[1:])
    return selected, alternates, ambiguous


def extract_statements_from_pdf(
    path: Path | str,
    *,
    entity: str = "SYS",
    entity_name: str = "Systems Limited",
    max_pages: int | None = None,
    curated_values: dict[tuple[str, str], float] | None = None,
) -> dict[str, Any]:
    """Extract candidate statement line items from one PDF filing."""
    pdf_path = Path(path)
    if not pdf_path.is_file():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    bundle = extract_pdf_pages(pdf_path, max_pages=max_pages)
    period_info = _detect_period(bundle["text"] + "\n" + pdf_path.name, pdf_path.name)
    currency, currency_conf = _detect_currency(bundle["text"])
    primary_year = period_info.get("year")
    prefer_originals = "2024" in pdf_path.name and "2025" not in pdf_path.name
    curated = (
        curated_values
        if curated_values is not None
        else _load_curated_values(prefer_ar2024_originals=prefer_originals)
    )

    candidates: list[dict[str, Any]] = []
    pages_used = {"pl": [], "sofp": [], "skipped_analytical": [], "skipped_year_mismatch": []}

    # Choose a single best consolidated P&L page and SOFP page (latest matching year).
    pl_pages = []
    sofp_pages = []
    for page in bundle["pages"]:
        kind = page.get("kind") or _page_kind(page["text"])
        if kind == "analytical":
            pages_used["skipped_analytical"].append(page["page"])
            continue
        header_year = _header_year(page["text"])
        if primary_year and header_year and header_year != primary_year:
            pages_used["skipped_year_mismatch"].append(
                {"page": page["page"], "kind": kind, "header_year": header_year}
            )
            continue
        if kind == "pl":
            pl_pages.append(page)
        elif kind == "sofp":
            sofp_pages.append(page)

    def _best_page(pages: list[dict[str, Any]]) -> dict[str, Any] | None:
        if not pages:
            return None
        return sorted(pages, key=lambda p: (p.get("score", 0), p["page"]), reverse=True)[0]

    best_pl = _best_page(pl_pages)
    best_sofp = _best_page(sofp_pages)

    if best_pl:
        fields = extract_pl_fields(
            best_pl["text"],
            page=best_pl["page"],
            source_name=pdf_path.name,
            primary_year=primary_year,
        )
        candidates.extend(fields.values())
        pages_used["pl"].append(best_pl["page"])
    if best_sofp:
        fields = extract_sofp_fields(
            best_sofp["text"],
            page=best_sofp["page"],
            source_name=pdf_path.name,
            primary_year=primary_year,
        )
        candidates.extend(fields.values())
        pages_used["sofp"].append(best_sofp["page"])

    selected, alternates, ambiguous = _rank_and_select(candidates)
    _apply_curated_confidence(
        selected,
        period=period_info.get("period"),
        curated=curated,
    )

    missing = [m for m in REQUIRED_FIELDS if m not in selected]
    for metric in missing:
        selected[metric] = {
            "metric": metric,
            "value": None,
            "unit": currency,
            "label_in_source": None,
            "source_document": pdf_path.name,
            "pdf_page": None,
            "span_text": None,
            "statement": None,
            "statement_basis": "consolidated",
            "confidence": "low",
            "needs_review": True,
            "review_reasons": ["missing_from_audited_statement_extraction"],
            "extraction_method": "audited_statement_parser",
            "missing": True,
        }

    # Never allow high confidence when needs_review.
    for field in selected.values():
        if field.get("needs_review") and field.get("confidence") == "high":
            field["confidence"] = "low"
        field["unit"] = currency

    present = [m for m in REQUIRED_FIELDS if selected.get(m, {}).get("value") is not None]
    coverage = round(100.0 * len(present) / len(REQUIRED_FIELDS), 1)

    return {
        "ok": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "entity": entity,
        "name": entity_name,
        "source_document": pdf_path.name,
        "source_path": str(pdf_path),
        "page_count": bundle["page_count"],
        "period": period_info,
        "currency": currency,
        "currency_confidence": currency_conf,
        "statement_basis": "consolidated",
        "pages_used": pages_used,
        "audited_pages_detected": bundle.get("audited_pages") or [],
        "fields": selected,
        "alternate_candidates": alternates[:50],
        "ambiguous_candidates": ambiguous,
        "missing_fields": missing,
        "extraction_count": len(candidates),
        "needs_review_count": sum(1 for f in selected.values() if f.get("needs_review")),
        "coverage_pct": coverage,
        "note": (
            "Draft PDF extraction from audited consolidated statements where possible. "
            "Values with needs_review=True must be manually confirmed before use as verified evidence."
        ),
    }


def draft_raw_from_extractions(
    extractions: list[dict[str, Any]],
    *,
    entity: str = "SYS",
    name: str = "Systems Limited",
    exchange: str = "PSX",
    accepted_only: bool = False,
) -> dict[str, Any]:
    """Merge PDF extractions into a SYS_annual-like raw draft JSON.

    Never invents values. Does not overwrite curated datasets on disk.
    """
    periods: dict[str, Any] = {}
    sources: dict[str, Any] = {}
    flags: list[str] = []

    for ext in extractions:
        period = (ext.get("period") or {}).get("period")
        if not period:
            flags.append(f"{ext.get('source_document')}: period undetected — skipped")
            continue
        block = periods.setdefault(
            period,
            {
                "period": period,
                "period_end": (ext.get("period") or {}).get("period_end"),
                "fields": {},
                "draft_from_pdf": True,
                "statement_basis": ext.get("statement_basis") or "consolidated",
                "coverage_pct": ext.get("coverage_pct"),
                "missing_fields": ext.get("missing_fields") or [],
            },
        )
        source_key = Path(str(ext.get("source_document") or "unknown")).stem[:40]
        sources[source_key] = {
            "file": ext.get("source_path"),
            "title": ext.get("source_document"),
        }
        for metric, field in (ext.get("fields") or {}).items():
            needs_review = bool(field.get("needs_review"))
            confidence = field.get("confidence") or "low"
            if field.get("value") is None:
                flags.append(f"{period}.{metric}: missing")
                continue
            if accepted_only and (needs_review or confidence != "high"):
                flags.append(f"{period}.{metric}: omitted (needs_review/confidence={confidence})")
                continue
            evidence_id = f"{entity}-{period}-{metric}"
            payload = {
                "value": field.get("value"),
                "unit": field.get("unit") or ext.get("currency") or "PKR",
                "statement": field.get("statement") or "Extracted from PDF (draft)",
                "label_in_source": field.get("label_in_source"),
                "evidence_id": evidence_id,
                "source": source_key,
                "pdf_page": field.get("pdf_page"),
                "printed_page": field.get("pdf_page"),
                "confidence": confidence,
                "needs_review": needs_review,
                "review_reasons": field.get("review_reasons") or [],
                "extraction_method": field.get("extraction_method"),
                "span_text": field.get("span_text"),
                "statement_basis": field.get("statement_basis") or "consolidated",
            }
            if "components" in field:
                payload["components"] = field["components"]
            if field.get("curated_reference_value") is not None:
                payload["curated_reference_value"] = field["curated_reference_value"]
                payload["curated_values_agree"] = field.get("curated_values_agree")
            if needs_review:
                flags.append(
                    f"{period}.{metric}: needs_review ({', '.join(payload['review_reasons']) or 'uncertain'})"
                )
            existing = block["fields"].get(metric)
            if existing:
                rank = {"high": 3, "medium": 2, "low": 1}
                if rank.get(existing.get("confidence"), 0) > rank.get(confidence, 0):
                    continue
                if (
                    rank.get(existing.get("confidence"), 0) == rank.get(confidence, 0)
                    and existing.get("needs_review") is False
                    and needs_review
                ):
                    continue
            block["fields"][metric] = payload

    return {
        "entity": entity,
        "name": name,
        "exchange": exchange,
        "currency": "PKR",
        "basis": "consolidated",
        "period_kind": "annual",
        "notes": [
            "Draft produced by automated PDF ingestion from audited consolidated statements.",
            "Fields with needs_review=True are not verified facts.",
            "This draft must not overwrite curated raw evidence.",
        ],
        "sources": sources,
        "periods": periods,
        "ingestion_flags": flags,
        "draft": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def save_json(data: dict[str, Any], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return path
