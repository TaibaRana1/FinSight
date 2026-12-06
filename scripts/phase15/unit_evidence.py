"""PDF page evidence helpers for Phase 15 Stage B unit remediation."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import fitz

from psx_extraction.value_parsing import detect_unit

ROOT = Path(__file__).resolve().parents[2]


def normalize_number_token(text: str) -> str:
    t = (text or "").strip()
    t = t.replace(",", "")
    if t.startswith("(") and t.endswith(")"):
        t = t[1:-1].strip()
    if t.startswith("-"):
        t = t[1:]
    return t


def value_on_page(page_text: str, original_value_text: str) -> bool:
    token = normalize_number_token(original_value_text)
    if not token:
        return False
    compact = page_text.replace(",", "")
    return token in compact


def find_unit_header(page_text: str) -> tuple[str, int | None, str, str]:
    """Scan page lines for a monetary unit header; return unit, scale, currency, quote."""
    lines = [ln.strip() for ln in page_text.splitlines() if ln.strip()]
    for ln in lines:
        unit, scale, currency = detect_unit(ln)
        if unit != "unknown" and scale:
            low = ln.lower()
            if any(k in low for k in ("000", "thousand", "million", "billion")) or unit == "absolute":
                return unit, scale, currency, ln[:200]
    # Whole-page fallback (multi-line headers)
    unit, scale, currency = detect_unit(page_text)
    if unit != "unknown" and scale:
        return unit, scale, currency, "page_level_detect_unit"
    return "unknown", None, "PKR", ""


@lru_cache(maxsize=512)
def load_page_text(pdf_relative: str, page_number: int) -> str:
    path = ROOT / pdf_relative.replace("\\", "/")
    if not path.exists():
        return ""
    doc = fitz.open(str(path))
    try:
        if page_number < 1 or page_number > doc.page_count:
            return ""
        return doc[page_number - 1].get_text("text")
    finally:
        doc.close()


def gather_page_window(pdf_relative: str, page_number: int, radius: int = 2) -> tuple[str, dict[int, str]]:
    pages: dict[int, str] = {}
    for p in range(page_number - radius, page_number + radius + 1):
        if p < 1:
            continue
        text = load_page_text(pdf_relative, p)
        if text:
            pages[p] = text
    combined = "\n".join(pages[p] for p in sorted(pages))
    return combined, pages


def verify_unit_and_value(
    pdf_relative: str, page_number: int, original_value_text: str
) -> dict[str, object]:
    """Verify printed unit + value presence near the statement page."""
    primary = load_page_text(pdf_relative, page_number)
    window, pages = gather_page_window(pdf_relative, page_number, radius=2)

    unit, scale, currency, header = find_unit_header(primary)
    evidence_page = page_number
    if unit == "unknown":
        for p, text in sorted(pages.items(), key=lambda kv: abs(kv[0] - page_number)):
            u, s, c, h = find_unit_header(text)
            if u != "unknown" and s:
                unit, scale, currency, header = u, s, c, h
                evidence_page = p
                break

    on_primary = value_on_page(primary, original_value_text)
    on_window = on_primary or value_on_page(window, original_value_text)
    return {
        "unit": unit,
        "scale": scale,
        "currency": currency,
        "header_quote": header,
        "evidence_page": evidence_page,
        "value_on_source_page": on_primary,
        "value_in_page_window": on_window,
        "pdf_exists": bool(primary) or bool(pages),
    }


_NOTE_RE = re.compile(r"^\d{1,2}\.\d$")


def is_note_reference_value(original_value_text: str, numeric: float | None) -> bool:
    """Heuristic: statement note ids like 31.1 are not monetary amounts."""
    text = (original_value_text or "").strip()
    if _NOTE_RE.match(text):
        return True
    if numeric is not None and 0 < abs(numeric) < 100 and "." in text and "," not in text:
        # small decimal without thousands separators — suspicious as statement total
        return True
    return False


def extract_luck_consol_line_pair(
    pdf_relative: str, page_number: int, label_aliases: tuple[str, ...]
) -> dict[str, str] | None:
    """
    LUCK consolidated P&L often prints: <Label> / <note> / <current> / <comparative>.
    Returns verified current and comparative raw strings when pattern matches.
    """
    text = load_page_text(pdf_relative, page_number)
    if not text:
        return None
    aliases = {a.lower() for a in label_aliases}
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for i, ln in enumerate(lines):
        if ln.lower() not in aliases:
            continue
        if i + 3 >= len(lines):
            continue
        note, cur, cmp_ = lines[i + 1], lines[i + 2], lines[i + 3]
        if not is_note_reference_value(note, None):
            continue
        # Amounts may be parenthetical negatives; require thousands separators
        if "," not in cur or "," not in cmp_:
            continue
        unit, scale, currency, header = find_unit_header(text)
        if unit != "thousand":
            window, _ = gather_page_window(pdf_relative, page_number, 1)
            unit, scale, currency, header = find_unit_header(window)
        if unit != "thousand" or not scale:
            continue
        return {
            "label": ln,
            "note_text": note,
            "current_raw": cur,
            "comparative_raw": cmp_,
            "unit": unit,
            "scale": str(scale),
            "currency": currency,
            "header_quote": header,
            "page": str(page_number),
            "pdf": pdf_relative,
        }
    return None


def extract_luck_consol_revenue_pair(pdf_relative: str, page_number: int) -> dict[str, str] | None:
    return extract_luck_consol_line_pair(pdf_relative, page_number, ("Revenue",))
