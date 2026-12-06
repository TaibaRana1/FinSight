"""Extract priority line items from statement face pages."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

import pdfplumber
import pymupdf

from .item_mapping import (
    GARBLED_PL_SEQUENCE,
    _is_garbled_label,
    map_item,
    normalize_label,
)
from .page_finder import StatementPageHit, find_statement_pages
from .value_parsing import detect_unit, extract_trailing_values, parse_value_token


@dataclass
class Observation:
    extraction_id: str
    report_id: str
    company_name: str
    ticker: str
    sector: str
    reporting_year: int
    reporting_period: str
    report_frequency: str
    fiscal_year_end_date: str
    statement_basis: str
    statement_type: str
    original_item_label: str
    standardized_item_name: str
    original_value_text: str
    original_value_numeric: str
    normalized_value: str
    value_sign_convention: str
    currency: str
    unit: str
    unit_scale_factor: str
    comparative_period_label: str
    is_restated_comparative: str
    is_missing: str
    is_zero: str
    source_pdf_filename: str
    source_pdf_relative_path: str
    source_pdf_page_number: int
    printed_page_label: str
    extraction_method: str
    extraction_confidence: float
    validation_status: str
    notes: str = ""


SECTION_HEADERS = re.compile(
    r"^(equity and liabilities|share capital and reserves|non-current liabilities|"
    r"current liabilities|assets|non-current assets|current assets|liabilities|"
    r"contingencies and commitments|cash flows from operating activities|"
    r"cash flows from investing activities|cash flows from financing activities|"
    r"adjustments for|working capital changes|operating expenses)$",
    re.I,
)

# Pure numeric row: one or two value tokens (optionally on same line)
PURE_VALUE_ROW = re.compile(
    r"^\(?-?\d{1,3}(?:,\d{3})+(?:\.\d+)?\)?(?:\s+\(?-?\d{1,3}(?:,\d{3})+(?:\.\d+)?\)?)?$"
    r"|^(?:-|\–|\—)(?:\s+(?:-|\–|\—|\(?-?\d{1,3}(?:,\d{3})+(?:\.\d+)?\)?))?$"
)


def _clean_lines(text: str) -> list[str]:
    lines = []
    for ln in text.splitlines():
        s = re.sub(r"[ \t]+", " ", ln).strip()
        if s:
            lines.append(s)
    return lines


def _is_pure_value(tok: str) -> bool:
    return bool(
        re.fullmatch(
            r"\(?-?\d{1,3}(?:,\d{3})+(?:\.\d+)?\)?|-?\d+(?:\.\d+)?|-|–|—",
            tok,
        )
    )


def _is_note_number(tok: str) -> bool:
    return bool(re.fullmatch(r"\d{1,3}", tok))


def _reconstruct_logical_rows(lines: list[str]) -> list[str]:
    """
    Join pymupdf-split table rows of the form:
      Label
      27
      71,892,837
      66,038,689
    into a single parseable line.

    Also preserves unlabeled section totals (orphan value pairs) so the
    parser can map them to current_assets / current_liabilities / total_assets.
    """
    rows: list[str] = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        if SECTION_HEADERS.match(line):
            rows.append(line)
            i += 1
            continue
        if _is_note_number(line):
            i += 1
            continue
        if _is_pure_value(line) or PURE_VALUE_ROW.match(line):
            # Keep unlabeled totals. Pair two consecutive single-value lines into one row
            # (pymupdf often emits current/comparative on separate lines).
            if PURE_VALUE_ROW.match(line) and " " in line.strip():
                rows.append(line)
                i += 1
                continue
            vals = [line]
            j = i + 1
            if j < n and _is_pure_value(lines[j]):
                vals.append(lines[j])
                j += 1
            rows.append(" ".join(vals))
            i = j
            continue

        label = line
        i += 1
        values: list[str] = []
        # Optional note number then up to two values
        while i < n and len(values) < 2:
            tok = lines[i]
            if SECTION_HEADERS.match(tok):
                break
            if _is_note_number(tok) and not values:
                i += 1
                continue
            if _is_pure_value(tok):
                values.append(tok)
                i += 1
                continue
            # Sometimes label continues onto next line before numbers
            if not _is_pure_value(tok) and not _is_note_number(tok) and not values:
                # stop; next iteration treats as new label
                break
            break
        if values:
            rows.append(f"{label} {' '.join(values)}")
        else:
            # Retain non-numeric descriptive lines only if useful later
            rows.append(label)
    return rows


def _is_restated(text: str) -> bool:
    return bool(re.search(r"\brestated\b", text, re.I))


def _year_headers(text: str) -> tuple[str, str]:
    """Best-effort current/comparative year labels from page header area."""
    head = "\n".join(_clean_lines(text)[:12])
    years = re.findall(r"\b(20\d{2})\b", head)
    # Prefer last two distinct years in header block
    uniq = []
    for y in years:
        if y not in uniq:
            uniq.append(y)
    if len(uniq) >= 2:
        # Usually presented as current then comparative: 2025 2024
        return uniq[0], uniq[1]
    if len(uniq) == 1:
        return uniq[0], "unknown"
    return "unknown", "unknown"


def _confidence(base: float, mapped_conf: float, parsed_ok: bool, method: str) -> float:
    conf = min(base, mapped_conf if mapped_conf > 0 else base * 0.5)
    if not parsed_ok:
        conf *= 0.5
    if method == "dual_column_text":
        conf *= 0.9
    return round(max(0.05, min(0.99, conf)), 3)


def _make_obs(
    *,
    meta: dict,
    hit: StatementPageHit,
    label: str,
    value_text: str,
    unit: str,
    scale: int | None,
    currency: str,
    page_no: int,
    method: str,
    period_role: str,
    current_year_label: str,
    comparative_year_label: str,
    restated: bool,
    notes: str = "",
) -> Observation | None:
    std, map_conf = map_item(label, hit.statement_type)
    if std == "unmapped":
        # Keep only priority family via broader soft matches already in map_item.
        return None
    parsed = parse_value_token(value_text)
    if period_role == "current":
        comparative_period_label = "unavailable"
        is_restated = "no"
        year_for_id = str(meta["reporting_year"])
    else:
        comparative_period_label = comparative_year_label
        is_restated = "yes" if restated else "unknown"
        year_for_id = comparative_year_label

    norm = ""
    if parsed.original_value_numeric is not None and scale is not None:
        norm = str(parsed.original_value_numeric * scale)
    elif parsed.original_value_numeric is not None and scale is None:
        norm = ""  # unknown unit — do not invent

    basis_code = {
        "unconsolidated": "UNCONSOL",
        "consolidated": "CONSOL",
        "separate": "SEPARATE",
        "unknown": "UNKNOWN",
    }.get(hit.statement_basis, "UNKNOWN")
    stmt_code = {
        "profit_or_loss": "PL",
        "financial_position": "FP",
        "cash_flows": "CF",
    }.get(hit.statement_type, "XX")
    role = "CUR" if period_role == "current" else "CMP"
    extraction_id = (
        f"{meta['ticker']}_{meta['reporting_period']}_{basis_code}_{stmt_code}_"
        f"{std}_{role}_{year_for_id}"
    )
    conf = _confidence(0.9, map_conf if map_conf else 0.4, parsed.original_value_numeric is not None or parsed.is_missing == "yes", method)

    return Observation(
        extraction_id=extraction_id,
        report_id=meta["report_id"],
        company_name=meta["company_name"],
        ticker=meta["ticker"],
        sector=meta["sector"],
        reporting_year=meta["reporting_year"],
        reporting_period=meta["reporting_period"],
        report_frequency="annual",
        fiscal_year_end_date=meta.get("fiscal_year_end_date", "unknown"),
        statement_basis=hit.statement_basis,
        statement_type=hit.statement_type,
        original_item_label=normalize_label(label),
        standardized_item_name=std,
        original_value_text=parsed.original_value_text,
        original_value_numeric=""
        if parsed.original_value_numeric is None
        else str(parsed.original_value_numeric),
        normalized_value=norm,
        value_sign_convention=parsed.value_sign_convention,
        currency=currency,
        unit=unit,
        unit_scale_factor="" if scale is None else str(scale),
        comparative_period_label=comparative_period_label,
        is_restated_comparative=is_restated,
        is_missing=parsed.is_missing,
        is_zero=parsed.is_zero,
        source_pdf_filename=meta["source_pdf_filename"],
        source_pdf_relative_path=meta["source_pdf_relative_path"],
        source_pdf_page_number=page_no,
        printed_page_label="unavailable",
        extraction_method=method,
        extraction_confidence=conf,
        validation_status="unvalidated",
        notes=notes,
    )


def _parse_statement_lines(
    lines: list[str],
    hit: StatementPageHit,
    meta: dict,
    unit: str,
    scale: int | None,
    currency: str,
    page_no: int,
    method: str,
    current_year_label: str,
    comparative_year_label: str,
    restated: bool,
) -> list[Observation]:
    out: list[Observation] = []
    # Track last section to help identify unlabeled subtotals
    last_section = ""
    pending_fake_label: str | None = None
    seen_noncurrent_assets_total = False
    last_mapped_std: str | None = None
    garb_notes = ""

    def _next_significant(idx: int) -> str:
        j = idx + 1
        while j < len(lines):
            s = lines[j].strip()
            if s:
                return s
            j += 1
        return ""

    def _looks_like_section_boundary(text: str) -> bool:
        t = text.strip()
        if SECTION_HEADERS.match(t):
            return True
        if re.match(
            r"^(total assets|total equity|total liabilities|total equity and liabilities|"
            r"contingencies and commitments|the annexed notes)",
            t,
            re.I,
        ):
            return True
        return False

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if SECTION_HEADERS.match(stripped):
            last_section = stripped.lower()
            if last_section == "current liabilities":
                pending_fake_label = "Total current liabilities"
            elif last_section == "current assets":
                pending_fake_label = "Total current assets"
            elif last_section == "non-current assets":
                pending_fake_label = "Total non-current assets"
                seen_noncurrent_assets_total = False
            elif last_section == "non-current liabilities":
                pending_fake_label = "Total non-current liabilities"
            elif last_section == "operating expenses":
                pending_fake_label = "Total operating expenses"
            elif last_section in {"share capital and reserves", "equity and liabilities"}:
                # Do not treat the first unlabeled authorised-capital subtotal as equity.
                pending_fake_label = None
            elif last_section == "liabilities":
                pending_fake_label = None
            else:
                pending_fake_label = None
            continue

        label, values = extract_trailing_values(line, max_values=2)
        unlabeled = bool(PURE_VALUE_ROW.match(stripped) or (not label and values))
        dyn_notes = ""

        if unlabeled and pending_fake_label and values:
            # Accept unlabeled section totals only when the next significant line
            # is a section/total boundary, or (for assets) another value row that
            # is the printed total-assets line (DGKC-style).
            nxt = _next_significant(idx)
            nxt_pure = bool(nxt and PURE_VALUE_ROW.match(nxt))
            boundary = _looks_like_section_boundary(nxt) if nxt else True
            # If the next line is an explicit Total assets/liabilities label, do not
            # consume this orphan as that total — let the labeled row win (BWCL).
            if nxt and re.match(r"^total assets\b", nxt, re.I):
                if pending_fake_label == "Total assets":
                    continue
            allow = False
            if pending_fake_label in {
                "Total current assets",
                "Total non-current assets",
            } and (boundary or nxt_pure):
                # Skip stray single-value orphans when another value row follows
                # (BWCL prints comparative and current totals on separate lines).
                if nxt_pure and len(values) == 1:
                    allow = False
                else:
                    allow = True
            elif pending_fake_label == "Total assets" and (
                boundary or not nxt or (not nxt_pure and not re.match(r"^total assets\b", nxt or "", re.I))
            ):
                # DGKC: unlabeled total-assets row followed by signatures / date line
                allow = True
            elif pending_fake_label in {
                "Total current liabilities",
                "Total non-current liabilities",
                "Total equity",
                "Total operating expenses",
            } and boundary:
                allow = True
            if not allow:
                continue
            if pending_fake_label == "Total non-current assets" and not seen_noncurrent_assets_total:
                label = pending_fake_label
                seen_noncurrent_assets_total = True
                pending_fake_label = "Total assets"
            elif pending_fake_label == "Total current assets":
                label = pending_fake_label
                pending_fake_label = "Total assets"
            else:
                label = pending_fake_label
                pending_fake_label = None
        elif not label or not values:
            continue
        elif unlabeled:
            continue

        # Ignore EPS and authorised capital noise unless mapped
        if re.search(r"earnings per share|authori[sz]ed share capital|ordinary shares of", label, re.I):
            continue

        # After an explicit equity/reserves total line, next unlabeled total is often equity (FML)
        if re.search(r"^reserves$|^revenue reserve|^total equity$", label, re.I):
            if last_section in {"share capital and reserves", "equity and liabilities", ""}:
                pending_fake_label = "Total equity"

        std, _ = map_item(label, hit.statement_type)
        # Broken embedded fonts (e.g. ILP): recover item from classic PL order only.
        if (
            std == "unmapped"
            and hit.statement_type == "profit_or_loss"
            and _is_garbled_label(label)
            and last_mapped_std in GARBLED_PL_SEQUENCE
        ):
            inferred = GARBLED_PL_SEQUENCE[last_mapped_std]
            canon = {
                "gross_profit": "Gross profit",
                "operating_profit": "Profit from operations",
                "profit_before_levy_and_tax": "Profit before levy and income tax",
                "profit_before_tax": "Profit before income tax",
                "profit_after_tax": "Profit for the year",
            }.get(inferred, inferred)
            dyn_notes = f"garbled_label_order_inferred;printed_label={normalize_label(label)}"
            label = canon
            std, _ = map_item(label, hit.statement_type)

        if std == "unmapped":
            continue

        # Emit current year value
        if len(values) >= 1:
            notes = ";".join(x for x in ["unlabeled_section_total" if unlabeled else "", dyn_notes] if x)
            obs = _make_obs(
                meta=meta,
                hit=hit,
                label=label,
                value_text=values[0],
                unit=unit,
                scale=scale,
                currency=currency,
                page_no=page_no,
                method=method,
                period_role="current",
                current_year_label=current_year_label,
                comparative_year_label=comparative_year_label,
                restated=False,
                notes=notes,
            )
            if obs:
                out.append(obs)
                last_mapped_std = std
        # Emit comparative as separate observation with notes
        if len(values) >= 2:
            notes = "comparative_column_from_same_statement_page"
            if unlabeled:
                notes += ";unlabeled_section_total"
            if dyn_notes:
                notes += ";" + dyn_notes
            obs = _make_obs(
                meta=meta,
                hit=hit,
                label=label,
                value_text=values[1],
                unit=unit,
                scale=scale,
                currency=currency,
                page_no=page_no,
                method=method,
                period_role="comparative",
                current_year_label=current_year_label,
                comparative_year_label=comparative_year_label,
                restated=restated,
                notes=notes,
            )
            if obs:
                out.append(obs)

    return out


def _extract_single_column_pages(
    doc: pymupdf.Document,
    hit: StatementPageHit,
    meta: dict,
) -> list[Observation]:
    # Face may span 1-2 pages (equity then assets). Scan hit page and next page.
    pages = [hit.pdf_page_number]
    if hit.statement_type == "financial_position":
        pages.append(hit.pdf_page_number + 1)
    if hit.statement_type == "cash_flows":
        pages.append(hit.pdf_page_number + 1)

    observations: list[Observation] = []
    for pno in pages:
        if pno < 1 or pno > doc.page_count:
            continue
        text = doc[pno - 1].get_text("text") or ""
        if not text.strip():
            continue
        # For follow-on pages, require continuity markers
        if pno != hit.pdf_page_number:
            low = text.lower()
            if hit.statement_type == "financial_position" and not any(
                k in low for k in ("non-current assets", "current assets", "total assets", "cash and bank")
            ):
                continue
            if hit.statement_type == "cash_flows" and "cash flows" not in low and "operating activities" not in low:
                continue
            # Avoid wandering into notes
            if re.search(r"(?m)^\s*notes to the", text, re.I) and "statement of cash flows" not in low:
                # FML dual pages include notes on right; still ok for CF left
                if not hit.dual_column:
                    continue

        unit, scale, currency = detect_unit(text)
        cur_y, cmp_y = _year_headers(text)
        restated = _is_restated(text)
        lines = _reconstruct_logical_rows(_clean_lines(text))
        observations.extend(
            _parse_statement_lines(
                lines,
                hit,
                meta,
                unit,
                scale,
                currency,
                pno,
                "text_pdf",
                cur_y,
                cmp_y,
                restated,
            )
        )
    return observations


def _has_accounting_amount(tokens: list[str]) -> bool:
    return any("," in t or (t.startswith("(") and t.endswith(")")) for t in tokens)


def _merge_split_label_value_rows(lines: list[str]) -> list[str]:
    """
    BWCL faces often put amounts on the visual row above/below the label.
    Merge only when the value row clearly supplies a two-column amount pair.
    """
    out: list[str] = []
    i = 0
    n = len(lines)
    consumed_prev = set()
    while i < n:
        if i in consumed_prev:
            i += 1
            continue
        line = lines[i]
        prev = lines[i - 1] if i > 0 else ""
        nxt = lines[i + 1] if i + 1 < n else ""
        label, vals = extract_trailing_values(line, max_values=2)
        pure = bool(PURE_VALUE_ROW.match(line.strip()))
        prev_pure = bool(PURE_VALUE_ROW.match(prev.strip())) if prev else False
        nxt_pure = bool(PURE_VALUE_ROW.match(nxt.strip())) if nxt else False
        prev_vals = extract_trailing_values(prev, 2)[1] if prev_pure else []
        nxt_vals = extract_trailing_values(nxt, 2)[1] if nxt_pure else []

        # Never attach amounts to section headers — orphans above them are subtotals.
        if SECTION_HEADERS.match(line.strip()):
            out.append(line)
            i += 1
            continue

        needs_amounts = bool(label) and not pure and not _has_accounting_amount(vals)
        if needs_amounts:
            # Prefer a two-value row immediately above the label (common on BWCL assets).
            if prev_pure and len(prev_vals) >= 2 and (i - 1) not in consumed_prev:
                # Rewrite previous output entry if we already appended the orphan values.
                if out and out[-1] == prev.strip():
                    out.pop()
                out.append(f"{label} {prev.strip()}")
                consumed_prev.add(i - 1)
                i += 1
                continue
            # Else a two-value row immediately below.
            if nxt_pure and len(nxt_vals) >= 2:
                out.append(f"{label} {nxt.strip()}")
                i += 2
                continue

        out.append(line)
        i += 1
    return out


def _word_ordered_page_text(pdf_path: str, page_no: int, y_bin: float = 3.0) -> str:
    """Rebuild page text by reading words left-to-right, top-to-bottom (pdfplumber)."""
    with pdfplumber.open(pdf_path) as pdf:
        if page_no < 1 or page_no > len(pdf.pages):
            return ""
        page = pdf.pages[page_no - 1]
        words = page.extract_words(use_text_flow=False, keep_blank_chars=False) or []
        if not words:
            return page.extract_text() or ""
        rows: dict[int, list] = {}
        for w in words:
            key = int(round(float(w["top"]) / y_bin) * y_bin)
            rows.setdefault(key, []).append(w)
        lines = []
        for key in sorted(rows):
            row = sorted(rows[key], key=lambda w: float(w["x0"]))
            lines.append(" ".join(w["text"] for w in row))
        return "\n".join(_merge_split_label_value_rows(lines))


def _extract_word_ordered_pages(
    pdf_path: str,
    hit: StatementPageHit,
    meta: dict,
) -> list[Observation]:
    """
    BWCL-style faces: pymupdf reading order dumps all labels then all values.
    Word-position reconstruction keeps label+values on the same visual row.
    """
    pages = [hit.pdf_page_number]
    if hit.statement_type in {"financial_position", "cash_flows"}:
        pages.append(hit.pdf_page_number + 1)

    observations: list[Observation] = []
    for pno in pages:
        text = _word_ordered_page_text(pdf_path, pno)
        if not text.strip():
            continue
        if pno != hit.pdf_page_number:
            low = text.lower()
            if hit.statement_type == "financial_position" and not any(
                k in low for k in ("non-current assets", "current assets", "total assets", "cash and bank")
            ):
                continue
            if hit.statement_type == "cash_flows" and "cash flows" not in low and "operating activities" not in low:
                continue
        unit, scale, currency = detect_unit(text)
        cur_y, cmp_y = _year_headers(text)
        restated = _is_restated(text)
        observations.extend(
            _parse_statement_lines(
                _clean_lines(text),
                hit,
                meta,
                unit,
                scale,
                currency,
                pno,
                "word_ordered_text",
                cur_y,
                cmp_y,
                restated,
            )
        )
    return observations


def _extract_dual_column_with_pdfplumber(
    pdf_path: str,
    hit: StatementPageHit,
    meta: dict,
) -> list[Observation]:
    """Split FML-style dual-column pages by x midpoint using word positions."""
    observations: list[Observation] = []
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[hit.pdf_page_number - 1]
        words = page.extract_words(use_text_flow=True, keep_blank_chars=False) or []
        if not words:
            return []
        width = float(page.width)
        mid = width / 2.0

        def column_text(side: str) -> str:
            selected = [w for w in words if (w["x0"] < mid if side == "left" else w["x0"] >= mid)]
            # Group by approximate top
            rows: dict[int, list] = {}
            for w in selected:
                key = int(round(float(w["top"]) / 3.0) * 3)
                rows.setdefault(key, []).append(w)
            lines = []
            for key in sorted(rows):
                row = sorted(rows[key], key=lambda w: w["x0"])
                lines.append(" ".join(w["text"] for w in row))
            return "\n".join(lines)

        left = column_text("left")
        right = column_text("right")
        # Determine which side is FP vs PL
        left_is_fp = "total assets" in left.lower() or "stock-in-trade" in left.lower() or "non-current assets" in left.lower()
        right_is_pl = "gross profit" in right.lower() or "cost of sales" in right.lower() or "sales" in right.lower()

        targets: list[tuple[str, str, StatementPageHit]] = []
        if hit.statement_type == "financial_position":
            text = left if left_is_fp else (left if "assets" in left.lower() else right)
            targets.append((text, "dual_column_text", hit))
        elif hit.statement_type == "profit_or_loss":
            text = right if right_is_pl else right
            targets.append((text, "dual_column_text", hit))
        else:
            # cash flow often left with notes right
            text = left if "cash flows from operating" in left.lower() else (left + "\n" + right)
            targets.append((text, "dual_column_text", hit))

        for text, method, h in targets:
            unit, scale, currency = detect_unit(text)
            # also check full page for unit banner
            full = page.extract_text() or ""
            if unit == "unknown":
                unit, scale, currency = detect_unit(full)
            cur_y, cmp_y = _year_headers(full or text)
            restated = _is_restated(full or text)
            observations.extend(
                _parse_statement_lines(
                    _clean_lines(text),
                    h,
                    meta,
                    unit,
                    scale,
                    currency,
                    hit.pdf_page_number,
                    method,
                    cur_y,
                    cmp_y,
                    restated,
                )
            )
    return observations


def extract_report(pdf_path: str, meta: dict) -> tuple[list[Observation], list[dict], list[dict]]:
    """
    Returns (observations, page_index_rows, log_rows).
    """
    path = Path(pdf_path)
    hits = find_statement_pages(str(path))
    page_index_rows = []
    log_rows = []
    observations: list[Observation] = []

    if not hits:
        log_rows.append(
            {
                "report_id": meta["report_id"],
                "ticker": meta["ticker"],
                "reporting_period": meta["reporting_period"],
                "event": "no_statement_pages_found",
                "detail": "page_finder returned no face pages",
                "status": "needs_manual_or_ocr",
            }
        )
        return [], page_index_rows, log_rows

    doc = pymupdf.open(str(path))
    for hit in hits:
        unit_txt = doc[hit.pdf_page_number - 1].get_text("text") or ""
        unit, scale, currency = detect_unit(unit_txt)
        page_index_rows.append(
            {
                "report_id": meta["report_id"],
                "statement_basis": hit.statement_basis,
                "statement_type": hit.statement_type,
                "pdf_page_start": hit.pdf_page_number,
                "pdf_page_end": hit.pdf_page_number
                + (1 if hit.statement_type in {"financial_position", "cash_flows"} else 0),
                "title_as_printed": hit.title_as_printed,
                "unit_as_printed": unit,
                "currency_as_printed": currency,
                "mapping_status": "candidate",
                "dual_column": str(hit.dual_column).lower(),
            }
        )
        try:
            low_page = unit_txt.lower()
            looks_dual = hit.dual_column or (
                "statement of financial position" in low_page
                and "statement of profit or loss" in low_page
            )
            # BWCL (and similar) scramble label/value order in pymupdf text extraction.
            prefer_word_order = meta["ticker"] == "BWCL" or (
                # Heuristic: many consecutive pure labels then a dense value dump
                len(re.findall(r"(?m)^\d{1,3}(?:,\d{3})+", unit_txt)) >= 12
                and "gross profit" in low_page
                and "net turnover" in low_page
            )
            if prefer_word_order:
                obs = _extract_word_ordered_pages(str(path), hit, meta)
            elif meta["ticker"] == "FML" or looks_dual:
                if hit.statement_type in {"financial_position", "profit_or_loss"} and looks_dual:
                    obs = _extract_dual_column_with_pdfplumber(str(path), hit, meta)
                elif hit.statement_type == "cash_flows":
                    dual_hit = StatementPageHit(
                        statement_type="cash_flows",
                        statement_basis=hit.statement_basis,
                        pdf_page_number=hit.pdf_page_number,
                        title_as_printed=hit.title_as_printed,
                        dual_column=True,
                    )
                    obs = _extract_dual_column_with_pdfplumber(str(path), dual_hit, meta)
                    if not obs:
                        obs = _extract_single_column_pages(doc, hit, meta)
                else:
                    obs = _extract_single_column_pages(doc, hit, meta)
            else:
                obs = _extract_single_column_pages(doc, hit, meta)

            # Fallback when primary method under-extracts a face page
            min_ok = 3 if hit.statement_type == "cash_flows" else 6
            if len(obs) < min_ok and not prefer_word_order:
                alt = _extract_word_ordered_pages(str(path), hit, meta)
                if len(alt) > len(obs):
                    obs = alt
                    log_rows.append(
                        {
                            "report_id": meta["report_id"],
                            "ticker": meta["ticker"],
                            "reporting_period": meta["reporting_period"],
                            "event": "fallback_word_ordered_text",
                            "detail": f"{hit.statement_basis}/{hit.statement_type}@p{hit.pdf_page_number} n={len(obs)}",
                            "status": "ok",
                        }
                    )

            observations.extend(obs)
            log_rows.append(
                {
                    "report_id": meta["report_id"],
                    "ticker": meta["ticker"],
                    "reporting_period": meta["reporting_period"],
                    "event": "extracted_statement",
                    "detail": f"{hit.statement_basis}/{hit.statement_type}@p{hit.pdf_page_number} n={len(obs)}",
                    "status": "ok" if obs else "empty_extraction",
                }
            )
        except Exception as exc:  # noqa: BLE001
            log_rows.append(
                {
                    "report_id": meta["report_id"],
                    "ticker": meta["ticker"],
                    "reporting_period": meta["reporting_period"],
                    "event": "extraction_error",
                    "detail": f"{hit.statement_basis}/{hit.statement_type}: {exc}",
                    "status": "failed",
                }
            )
    doc.close()

    # Deduplicate by extraction_id keeping higher confidence
    dedup: dict[str, Observation] = {}
    for obs in observations:
        prev = dedup.get(obs.extraction_id)
        if prev is None or obs.extraction_confidence > prev.extraction_confidence:
            dedup[obs.extraction_id] = obs
    return list(dedup.values()), page_index_rows, log_rows


def observations_to_dicts(rows: list[Observation]) -> list[dict]:
    return [asdict(r) for r in rows]
