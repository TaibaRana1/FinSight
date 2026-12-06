"""Locate financial statement face pages inside annual report PDFs."""
from __future__ import annotations

import re
from dataclasses import dataclass

import pymupdf


@dataclass
class StatementPageHit:
    statement_type: str
    statement_basis: str
    pdf_page_number: int
    title_as_printed: str
    dual_column: bool = False


def _page_text(page: pymupdf.Page) -> str:
    return page.get_text("text") or ""


def _is_auditor_or_analysis(text: str) -> bool:
    low = text.lower()
    markers = [
        "we have audited the annexed",
        "in our opinion",
        "independent auditor’s report",
        "independent auditor's report",
        "horizontal analysis",
        "horizantal analysis",  # common misspelling in issuer reports
        "vertical analysis",
        "summarized statement of financial position",
        "key operating and financial data",
        "comments on statement of",
        "free cash flow",
        "direct method",
        "profitability ratio",
        "gross profit ratio",
        "net profit to sales",
        "total assets turnover",
        "cash operating cycle",
        "financial analysis",
        "six years at a glance",
        "key financial indicators",
        "duPont analysis",
        "dupont analysis",
        "statement of value addition",
        "million as compared to",
        "corresponding year",
    ]
    return any(m in low for m in markers)


def _has_face_footer(text: str) -> bool:
    low = text.lower()
    return "annexed notes" in low or "form an integral part of these" in low


def _has_numeric_face(text: str) -> bool:
    return len(re.findall(r"\d{1,3}(?:,\d{3})+", text)) >= 6


def _is_notes_page(text: str) -> bool:
    low = text.lower()
    markers = [
        "notes to and forming part",
        "notes to the unconsolidated financial statements",
        "notes to the consolidated financial statements",
        "material accounting policy",
        "significant accounting policies",
        "ias 12",
        "release 27",
        "accounting for minimum taxes",
        "standards, amendments and interpretations",
    ]
    return any(m in low for m in markers)


def _infer_basis(text: str) -> str:
    low = text.lower()
    if "unconsolidated" in low:
        return "unconsolidated"
    if re.search(r"(?<!un)consolidated", low):
        return "consolidated"
    return "separate"


def _score_face(text: str, statement_type: str) -> int:
    low = text.lower()
    score = 0
    if _has_numeric_face(text):
        score += 4
    if (
        "(rupees" in low
        or "rupees in" in low
        or "'000" in low
        or "’000" in low
        or re.search(r"(?m)^\s*rupees\s*$", text, re.I)
    ):
        score += 2
    if statement_type == "profit_or_loss":
        if "gross profit" in low:
            score += 4
        if "cost of sales" in low:
            score += 3
        if "revenue" in low or "net sales" in low or "net turnover" in low or "turnover" in low:
            score += 2
        if "finance cost" in low:
            score += 1
    if statement_type == "financial_position":
        if "total equity" in low:
            score += 3
        if "equity and liabilities" in low or "non-current assets" in low:
            score += 3
        if "total assets" in low:
            score += 3
    if statement_type == "cash_flows":
        if "operating activities" in low:
            score += 3
        if "investing activities" in low:
            score += 2
        if "financing activities" in low:
            score += 2
        if "net cash" in low:
            score += 2
    # Penalize notes/gratuity pages that merely mention statement titles
    if "the amounts recognised in the" in low and "present value of defined benefit" in low:
        score -= 6
    if "interests in other entities" in low:
        score -= 6
    if _is_auditor_or_analysis(text):
        score -= 14
    if _is_notes_page(text):
        score -= 12
    if _has_face_footer(text):
        score += 8
    # TOC / chapter list pages
    if "independent auditor" in low and "statement of financial position" in low and "statement of cash flows" in low:
        if not _has_numeric_face(text):
            score -= 10
    return score


def _content_face_type(text: str) -> str | None:
    """Detect statement face pages whose printed title is an image / missing from text."""
    low = text.lower()
    if _is_auditor_or_analysis(text) or _is_notes_page(text):
        return None
    if not _has_numeric_face(text):
        return None
    # Prefer true face pages that carry the standard annexed-notes footer.
    # Analysis pages often mention the same keywords without that footer.
    strong = _has_face_footer(text)
    if "gross profit" in low and "cost of sales" in low and (
        "revenue" in low
        or "net sales" in low
        or "net turnover" in low
        or "turnover" in low
        or re.search(r"(?m)^\s*sales\b", text, re.I)
    ):
        if strong or ("finance cost" in low and "note" in low):
            return "profit_or_loss"
    if ("equity and liabilities" in low or "total equity" in low) and (
        "non-current liabilities" in low or "current liabilities" in low
    ):
        if strong or ("contingencies and commitments" in low):
            return "financial_position"
    if "cash flows from operating" in low and (
        "investing activities" in low or "financing activities" in low or "net cash" in low
    ):
        if strong or ("cash and cash equivalents at" in low):
            return "cash_flows"
    return None


SPECS = [
    (
        "profit_or_loss",
        "unconsolidated",
        re.compile(r"unconsolidated\s+statement\s+of\s+profit\s+or\s+loss", re.I),
    ),
    (
        "financial_position",
        "unconsolidated",
        re.compile(r"unconsolidated\s+statement\s+of\s+financial\s+position", re.I),
    ),
    (
        "cash_flows",
        "unconsolidated",
        re.compile(r"unconsolidated\s+statement\s+of\s+cash\s+flows?", re.I),
    ),
    (
        "profit_or_loss",
        "consolidated",
        re.compile(r"(?<!un)consolidated\s+statement\s+of\s+profit\s+or\s+loss", re.I),
    ),
    (
        "financial_position",
        "consolidated",
        re.compile(r"(?<!un)consolidated\s+statement\s+of\s+financial\s+position", re.I),
    ),
    (
        "cash_flows",
        "consolidated",
        re.compile(r"(?<!un)consolidated\s+statement\s+of\s+cash\s+flows?", re.I),
    ),
    (
        "profit_or_loss",
        "separate",
        re.compile(r"statement\s+of\s+profit\s+or\s+loss", re.I),
    ),
    (
        "financial_position",
        "separate",
        re.compile(r"statement\s+of\s+financial\s+position", re.I),
    ),
    (
        "cash_flows",
        "separate",
        re.compile(r"statement\s+of\s+cash\s+flows?", re.I),
    ),
]


def find_statement_pages(pdf_path: str) -> list[StatementPageHit]:
    doc = pymupdf.open(pdf_path)
    candidates: dict[tuple[str, str], list[tuple[int, int, str, bool]]] = {}

    for i in range(doc.page_count):
        if i < 15:
            continue
        text = _page_text(doc[i])
        if not text.strip():
            continue
        low = text.lower()
        dual = (
            "statement of financial position" in low
            and "statement of profit or loss" in low
            and _has_numeric_face(text)
            and "gross profit" in low
            and ("total assets" in low or "non-current assets" in low or "stock-in-trade" in low)
            and _has_face_footer(text)
            and not _is_auditor_or_analysis(text)
            and not _is_notes_page(text)
        )

        for statement_type, basis, pat in SPECS:
            matches = list(pat.finditer(text))
            if not matches:
                continue
            # For separate basis, ignore matches that are part of unconsolidated/consolidated titles
            valid_title = None
            for m in matches:
                window = text[max(0, m.start() - 40) : m.end() + 5].lower()
                if basis == "separate":
                    if "unconsolidated" in window or re.search(r"(?<!un)consolidated", window):
                        continue
                valid_title = m.group(0).strip()
                break
            if not valid_title:
                continue

            score = _score_face(text, statement_type)
            if dual and basis == "separate" and statement_type in {"profit_or_loss", "financial_position"}:
                score += 3
            # Prefer earlier true face pages slightly
            score += max(0, 3 - (i // 120))
            if score < 6:
                continue
            key = (statement_type, basis)
            candidates.setdefault(key, []).append(
                (score, i + 1, re.sub(r"\s+", " ", valid_title), dual)
            )

        # Title-less face pages (common when statement title is rendered as artwork)
        inferred = _content_face_type(text)
        if inferred:
            basis = _infer_basis(text)
            # Prefer nearby page context: look one page back for basis words
            if basis == "separate" and i > 0:
                prev = _page_text(doc[i - 1]).lower()
                if "unconsolidated" in prev:
                    basis = "unconsolidated"
                elif re.search(r"(?<!un)consolidated", prev):
                    basis = "consolidated"
            score = _score_face(text, inferred) + 2  # content face bonus
            score += max(0, 3 - (i // 120))
            if dual and inferred in {"profit_or_loss", "financial_position"}:
                score += 3
                basis = "separate"
            if score >= 8:
                key = (inferred, basis)
                candidates.setdefault(key, []).append(
                    (score, i + 1, f"[content-detected] {inferred}", dual)
                )

    doc.close()

    hits: list[StatementPageHit] = []
    for (statement_type, basis), opts in candidates.items():
        opts.sort(key=lambda x: (-x[0], x[1]))
        score, page, title, dual = opts[0]
        hits.append(
            StatementPageHit(
                statement_type=statement_type,
                statement_basis=basis,
                pdf_page_number=page,
                title_as_printed=title,
                dual_column=bool(dual and statement_type in {"profit_or_loss", "financial_position"}),
            )
        )

    # Drop separate if unconsolidated exists for same statement type
    bases_by_stmt: dict[str, set[str]] = {}
    for h in hits:
        bases_by_stmt.setdefault(h.statement_type, set()).add(h.statement_basis)
    final = []
    for h in hits:
        if h.statement_basis == "separate" and "unconsolidated" in bases_by_stmt.get(h.statement_type, set()):
            continue
        final.append(h)
    return sorted(final, key=lambda x: (x.statement_basis, x.statement_type, x.pdf_page_number))
