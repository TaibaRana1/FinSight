"""Centralized company data loader: Stage B corrected observations -> curated annual JSON.

One function, ``build_company_year(ticker, period)``, turns the Phase 15 Stage B
``corrected_observations.csv`` rows for a single company and reporting year into the
same curated schema that ``data/raw/SYS/SYS_annual.json`` uses, so the existing
clean -> validate -> metrics -> writer -> verify modules can run on it unchanged.

Rules (documented in the implementation report):

* Value: ``remediation_analysis_value_pkr`` when present (the Stage B unit fixes),
  otherwise ``analysis_value_pkr``. Rows with an unknown unit have neither, and are
  treated as missing. A missing value is never zero.
* Excluded rows: ``quarantine_flag == yes`` and ``validation_status == failed_crosscheck``.
* Current-period figures come from report Y (``period_designation == current``).
  Prior-period working figures come from the comparative column of the same report Y,
  only when ``comparative_period_label`` is exactly Y-1. Comparative rows labelled
  ``unknown`` / ``unavailable`` are not used.
* Prior-period *original* figures come from report Y-1's own current column. They feed the
  independent cross-check, like AR2024 originals do for SYS.
* One reporting basis per company-year. Consolidated is preferred when coverage ties.
* ``cost_of_sales`` is stored negative in Stage B. It is converted to a positive cost
  (``sign_normalized: true``), as SYS stores it.
* TotalLiabilities is derived as TotalAssets - TotalEquity only when it is not reported.
  The field is flagged ``derived: true`` with its inputs and formula.
* If Revenue - CostOfRevenue != GrossProfit (beyond one unit of the reporting scale),
  GrossProfit and CostOfRevenue for that period are withheld as ``inconsistent``.
* Conflicting duplicate observations for one metric are withheld as ``inconsistent``.
* There is no fallback to SYS or to any other company: every value carries the
  observation_id it came from.
"""
from __future__ import annotations

import csv
import hashlib
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

FFI_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = FFI_ROOT.parent
STAGE_B_CSV = (
    REPO_ROOT / "data" / "processed" / "phase15_dataset_remediation" / "stage_b"
    / "corrected_observations.csv"
)
REGISTRY_PATH = FFI_ROOT / "data" / "companies" / "eligibility_registry.json"

# Stage B standardized metric -> FinSight canonical field
METRIC_MAP = {
    "revenue": "Revenue",
    "cost_of_sales": "CostOfRevenue",
    "gross_profit": "GrossProfit",
    "profit_after_tax": "NetIncome",
    "current_assets": "CurrentAssets",
    "current_liabilities": "CurrentLiabilities",
    "total_liabilities": "TotalLiabilities",
    "equity": "TotalEquity",
    "total_assets": "TotalAssets",
    "operating_profit": "OperatingProfit",
}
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
OPTIONAL_FIELDS = ("TotalAssets", "OperatingProfit")
BASIS_PREFERENCE = ("consolidated", "separate", "unconsolidated")

STATEMENT_TITLES = {
    "profit_or_loss": "Statement of Profit or Loss",
    "financial_position": "Statement of Financial Position",
    "cash_flows": "Statement of Cash Flows",
}


class CompanyDataError(ValueError):
    """Raised when a company-year cannot be loaded (unknown ticker, no rows, ...)."""


def _fy(period: str) -> int:
    return int(str(period).upper().replace("FY", ""))


@lru_cache(maxsize=1)
def _load_rows_cached(path_text: str, mtime: float) -> tuple[dict[str, str], ...]:
    with open(path_text, encoding="utf-8", newline="") as fh:
        return tuple(csv.DictReader(fh))


def load_rows(path: Path | None = None) -> tuple[dict[str, str], ...]:
    csv_path = path or STAGE_B_CSV
    if not csv_path.exists():
        raise FileNotFoundError(f"Stage B dataset not found: {csv_path}")
    return _load_rows_cached(str(csv_path), csv_path.stat().st_mtime)


def stage_b_sha256(path: Path | None = None) -> str:
    """Content hash of the Stage B CSV, stable across Windows/Linux checkouts.

    Git may check the file out with CRLF on Windows and LF on Linux CI. Hash the
    LF-normalized bytes so ``run_manifest.stage_b_sha256`` compares equal in both.
    """
    csv_path = path or STAGE_B_CSV
    digest = hashlib.sha256()
    with csv_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk.replace(b"\r\n", b"\n").replace(b"\r", b"\n"))
    return digest.hexdigest()


def _number(text: str | None) -> float | None:
    if text is None:
        return None
    text = str(text).strip()
    if text == "" or text.lower() in {"nan", "none", "null"}:
        return None
    return float(text)


def row_value(row: dict[str, str]) -> tuple[float | None, str]:
    """Return (value_pkr, value_source). Never substitutes zero for a blank."""
    remediated = _number(row.get("remediation_analysis_value_pkr"))
    if remediated is not None:
        return remediated, "remediation_analysis_value_pkr"
    analysed = _number(row.get("analysis_value_pkr"))
    if analysed is not None:
        return analysed, "analysis_value_pkr"
    return None, "unavailable"


def effective_unit(row: dict[str, str]) -> str:
    """The unit the chosen value is expressed in (remediated unit when the remediated value is used)."""
    _value, source = row_value(row)
    if source == "remediation_analysis_value_pkr" and (row.get("remediation_unit") or "").strip():
        return row["remediation_unit"].strip()
    return (row.get("unit") or "").strip()


# Source-quality flags: observations whose Stage B value contradicts its own cited PDF page.
# They are computed by ``build_eligibility.py`` from PDF evidence and kept in a separate file,
# so the Stage B CSV itself is never modified. A flagged row is excluded (withheld), never
# corrected: the loader does not invent a replacement value.
SOURCE_FLAGS_PATH = FFI_ROOT / "data" / "companies" / "source_quality_flags.json"
SOURCE_FLAGS_ENABLED = True  # set False to load Stage B exactly as published


@lru_cache(maxsize=2)
def _source_flags_cached(path: str, _mtime: float) -> dict[str, dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {f["observation_id"]: f for f in data.get("flags") or []}


FLAGS_OVERRIDE: dict[str, dict[str, Any]] | None = None  # set while flags are being computed


def source_flags() -> dict[str, dict[str, Any]]:
    if FLAGS_OVERRIDE is not None:
        return FLAGS_OVERRIDE
    if not SOURCE_FLAGS_ENABLED or not SOURCE_FLAGS_PATH.exists():
        return {}
    return _source_flags_cached(str(SOURCE_FLAGS_PATH), SOURCE_FLAGS_PATH.stat().st_mtime)


def row_excluded(row: dict[str, str]) -> str | None:
    if (row.get("quarantine_flag") or "").strip().lower() == "yes":
        return "quarantined"
    if (row.get("validation_status") or "").strip().lower() == "failed_crosscheck":
        return "failed_crosscheck"
    flag = source_flags().get(row.get("observation_id") or "")
    if flag:
        return flag["code"]
    return None


def _scale(row: dict[str, str]) -> float:
    for key in ("remediation_unit_scale", "unit_scale_factor"):
        value = _number(row.get(key))
        if value:
            return value
    return 1.0


def _page(row: dict[str, str]) -> int | None:
    value = _number(row.get("source_pdf_page_number"))
    return int(value) if value is not None else None


def _rows_for(ticker: str, period: str, rows: tuple[dict[str, str], ...]) -> list[dict[str, str]]:
    return [r for r in rows if r.get("ticker") == ticker and r.get("reporting_period") == period]


def _collect(
    rows: list[dict[str, str]],
    *,
    basis: str,
    designation: str,
    comparative_label: str | None = None,
) -> tuple[dict[str, list[dict[str, str]]], list[dict[str, Any]]]:
    """Usable rows per canonical metric, plus the rows that were excluded and why."""
    usable: dict[str, list[dict[str, str]]] = {}
    excluded: list[dict[str, Any]] = []
    for row in rows:
        if row.get("reporting_basis") != basis:
            continue
        if row.get("period_designation") != designation:
            continue
        canonical = METRIC_MAP.get(row.get("standardized_metric_name") or "")
        if canonical is None:
            continue
        if comparative_label is not None and row.get("comparative_period_label") != comparative_label:
            excluded.append({"observation_id": row.get("observation_id"), "metric": canonical,
                             "reason": f"comparative_period_label={row.get('comparative_period_label')}"})
            continue
        reason = row_excluded(row)
        if reason:
            excluded.append({"observation_id": row.get("observation_id"), "metric": canonical,
                             "reason": reason})
            continue
        value, _ = row_value(row)
        if value is None:
            excluded.append({"observation_id": row.get("observation_id"), "metric": canonical,
                             "reason": "no_usable_value (unit unknown or blank)"})
            continue
        usable.setdefault(canonical, []).append(row)
    return usable, excluded


def _field_from_row(row: dict[str, str], *, ticker: str, period: str, canonical: str,
                    doc: str, role: str | None) -> dict[str, Any]:
    value, value_source = row_value(row)
    sign_normalized = False
    if canonical == "CostOfRevenue" and value is not None and value < 0:
        value = abs(value)
        sign_normalized = True
    statement_key = row.get("statement_type") or ""
    basis = row.get("reporting_basis") or ""
    field: dict[str, Any] = {
        "value": value,
        "unit": "PKR",
        "statement": f"{basis.title()} {STATEMENT_TITLES.get(statement_key, statement_key)}".strip(),
        "label_in_source": row.get("original_reported_label"),
        "evidence_id": f"{ticker}-{period}-{canonical}",
        "source": doc,
        "pdf_page": _page(row),
        "printed_page": None,
        "observation_id": row.get("observation_id"),
        "report_id": row.get("report_id"),
        "pdf_path": row.get("source_pdf_relative_path"),
        "original_value_text": row.get("original_value_text"),
        "original_unit": row.get("remediation_unit") or row.get("unit"),
        "unit_scale_factor": _scale(row),
        "value_source": value_source,
        "validation_status": row.get("validation_status"),
        "provenance": "reported",
    }
    printed = (row.get("printed_page_label") or "").strip()
    if printed and printed.lower() != "unavailable":
        field["printed_page"] = printed
    if sign_normalized:
        field["sign_normalized"] = True
        field["sign_note"] = "Stage B stores cost of sales as negative; converted to a positive cost."
    if role:
        field["role"] = role
    return field


def _missing_field(ticker: str, period: str, canonical: str, reason: str,
                   provenance: str = "missing") -> dict[str, Any]:
    return {
        "value": None,
        "unit": "PKR",
        "evidence_id": f"{ticker}-{period}-{canonical}",
        "source": None,
        "pdf_page": None,
        "missing_declared": True,
        "missing_reason": reason,
        "provenance": provenance,
    }


def _pick(rows: list[dict[str, str]]) -> tuple[dict[str, str] | None, str | None]:
    """Choose one row per metric; conflicting duplicates are withheld."""
    if not rows:
        return None, "not_reported"
    values = {row_value(r)[0] for r in rows}
    if len(values) > 1:
        return None, "conflicting_duplicate_observations: " + ", ".join(
            sorted(r.get("observation_id") or "" for r in rows))
    # Prefer a cross-checked row when duplicates agree.
    rows = sorted(rows, key=lambda r: r.get("validation_status") != "passed_crosscheck")
    return rows[0], None


def _source_withheld(excluded: list[dict[str, Any]]) -> dict[str, str]:
    """Metrics whose only rows were withheld by a PDF source-quality flag -> reason."""
    flags = source_flags()
    out: dict[str, str] = {}
    for item in excluded:
        flag = flags.get(item.get("observation_id") or "")
        if flag:
            out.setdefault(item["metric"], f"withheld: {flag['reason']} ({item['observation_id']})")
    return out


def _build_period_fields(usable: dict[str, list[dict[str, str]]], *, ticker: str, period: str,
                         doc: str, role: str | None,
                         withheld: dict[str, str] | None = None) -> tuple[dict[str, Any], list[str]]:
    fields: dict[str, Any] = {}
    notes: list[str] = []
    for canonical in REQUIRED_FIELDS + OPTIONAL_FIELDS:
        row, problem = _pick(usable.get(canonical) or [])
        if row is None and problem == "not_reported" and (withheld or {}).get(canonical):
            problem = withheld[canonical]
        if row is not None:
            fields[canonical] = _field_from_row(row, ticker=ticker, period=period,
                                                canonical=canonical, doc=doc, role=role)
        elif problem and problem != "not_reported":
            fields[canonical] = _missing_field(ticker, period, canonical, problem, "inconsistent")
            notes.append(f"{period} {canonical}: {problem}")
        elif canonical in REQUIRED_FIELDS:
            fields[canonical] = _missing_field(ticker, period, canonical,
                                               "not reported in Stage B for this basis/period")

    # Derived TotalLiabilities = TotalAssets - TotalEquity (only when not reported)
    tl = fields.get("TotalLiabilities") or {}
    ta = fields.get("TotalAssets") or {}
    te = fields.get("TotalEquity") or {}
    if tl.get("value") is None and tl.get("provenance") != "inconsistent" and \
            ta.get("value") is not None and te.get("value") is not None:
        value = float(ta["value"]) - float(te["value"])
        fields["TotalLiabilities"] = {
            "value": value,
            "unit": "PKR",
            "statement": ta.get("statement"),
            "label_in_source": "Derived: Total assets - Total equity",
            "evidence_id": f"{ticker}-{period}-TotalLiabilities",
            "source": doc,
            "pdf_page": ta.get("pdf_page"),
            "printed_page": ta.get("printed_page"),
            "pdf_path": ta.get("pdf_path"),
            "derived": True,
            "provenance": "derived",
            "derivation": f"{ta['value']:.0f} - {te['value']:.0f}",
            "formula": "TotalAssets - TotalEquity",
            "components": {"TotalAssets": ta["value"], "TotalEquity": te["value"]},
            "derived_from_observations": [ta.get("observation_id"), te.get("observation_id")],
            "unit_scale_factor": max(ta.get("unit_scale_factor") or 1, te.get("unit_scale_factor") or 1),
        }
        if role:
            fields["TotalLiabilities"]["role"] = role
        notes.append(f"{period} TotalLiabilities derived as TotalAssets - TotalEquity")

    # Plausibility: a current-asset / current-liability subtotal cannot exceed its total.
    for part, whole in (("CurrentAssets", "TotalAssets"), ("CurrentLiabilities", "TotalLiabilities")):
        pf, wf = fields.get(part) or {}, fields.get(whole) or {}
        if pf.get("value") is not None and wf.get("value") is not None and                 float(pf["value"]) > float(wf["value"]) + max(1.0, float(pf.get("unit_scale_factor") or 1)):
            reason = (f"inconsistent: {part} ({pf['value']:.0f}) exceeds {whole} "
                      f"({wf['value']:.0f}); observation {pf.get('observation_id')}")
            withheld = fields[part]
            fields[part] = _missing_field(ticker, period, part, reason, "inconsistent")
            fields[part]["withheld_value"] = withheld.get("value")
            fields[part]["observation_id"] = withheld.get("observation_id")
            fields[part]["pdf_page"] = withheld.get("pdf_page")
            notes.append(f"{period} {part} withheld: exceeds {whole}")

    # Gross-profit identity: withhold GP and CostOfRevenue when the source does not add up.
    rev, cogs, gp = (fields.get(k) or {} for k in ("Revenue", "CostOfRevenue", "GrossProfit"))
    if all(f.get("value") is not None for f in (rev, cogs, gp)):
        tolerance = max(1.0, max(float(f.get("unit_scale_factor") or 1) for f in (rev, cogs, gp)))
        delta = float(rev["value"]) - float(cogs["value"]) - float(gp["value"])
        if abs(delta) > tolerance:
            reason = (f"inconsistent: Revenue - CostOfRevenue - GrossProfit = {delta:.0f} PKR "
                      f"(tolerance {tolerance:.0f}); observations "
                      f"{rev.get('observation_id')}, {cogs.get('observation_id')}, "
                      f"{gp.get('observation_id')}")
            for key in ("CostOfRevenue", "GrossProfit"):
                withheld = fields[key]
                fields[key] = _missing_field(ticker, period, key, reason, "inconsistent")
                fields[key]["withheld_value"] = withheld.get("value")
                fields[key]["observation_id"] = withheld.get("observation_id")
                fields[key]["pdf_page"] = withheld.get("pdf_page")
            notes.append(f"{period} gross-profit identity failed; CostOfRevenue/GrossProfit withheld")
    return fields, notes


def _choose_basis(report_rows: list[dict[str, str]]) -> str | None:
    best: tuple[int, int, str] | None = None
    for basis in sorted({r.get("reporting_basis") or "" for r in report_rows}):
        if not basis:
            continue
        cur, _ = _collect(report_rows, basis=basis, designation="current")
        covered = set(cur)
        if "TotalLiabilities" not in covered and {"TotalAssets", "TotalEquity"} <= covered:
            covered.add("TotalLiabilities")
        score = len(covered & set(REQUIRED_FIELDS))
        pref = BASIS_PREFERENCE.index(basis) if basis in BASIS_PREFERENCE else 99
        key = (score, -pref, basis)
        if best is None or key > best:
            best = key
    return best[2] if best else None


def _cross_check_block(prior_fields: dict[str, Any], original_fields: dict[str, Any], *,
                       cur_doc: str, prev_doc: str) -> dict[str, Any]:
    """SYS-schema restatement cross-check: report Y comparative vs report Y-1 original."""
    matches: dict[str, Any] = {}
    differences: dict[str, Any] = {}
    pl_page = sofp_page = None
    for metric in REQUIRED_FIELDS:
        orig = original_fields.get(metric) or {}
        comp = prior_fields.get(metric) or {}
        if orig.get("value") is None or comp.get("value") is None:
            continue
        if orig.get("derived"):
            continue  # a derived figure is not an independent original
        if metric in {"Revenue", "CostOfRevenue", "GrossProfit", "NetIncome"}:
            pl_page = pl_page or orig.get("pdf_page")
        else:
            sofp_page = sofp_page or orig.get("pdf_page")
        tolerance = max(1.0, float(orig.get("unit_scale_factor") or 1),
                        float(comp.get("unit_scale_factor") or 1))
        delta = float(comp["value"]) - float(orig["value"])
        entry = {
            "ar2024_original": orig["value"],
            "ar2025_restated": comp["value"],
            "original_pdf_page": orig.get("pdf_page"),
            "original_pdf_path": orig.get("pdf_path"),
            "original_observation_id": orig.get("observation_id"),
            "original_value_text": orig.get("original_value_text"),
        }
        if abs(delta) <= tolerance:
            entry["status"] = "match"
            matches[metric] = entry
        else:
            entry["delta"] = delta
            entry["status"] = f"restated_or_reclassified_in_{cur_doc}"
            differences[metric] = entry
    return {
        "source": prev_doc,
        "schema_note": (f"Legacy key names: 'ar2024_original' = {prev_doc} original filing, "
                        f"'ar2025_restated' = {cur_doc} comparative column."),
        "pl_pdf_page": pl_page,
        "sofp_pdf_page": sofp_page,
        "matches": matches,
        "differences": differences,
        "decision": f"Use {cur_doc} comparative figures as the working prior-period dataset; "
                    f"{prev_doc} originals are the independent cross-check.",
    }


def build_company_year(ticker: str, period: str, *,
                       rows: tuple[dict[str, str], ...] | None = None) -> dict[str, Any]:
    """Build the curated SYS-schema document for one company-year.

    Returns {"raw": <curated dict>, "diagnostics": {...}}. Raises CompanyDataError if the
    ticker/period has no Stage B report at all.
    """
    rows = rows if rows is not None else load_rows()
    ticker = ticker.strip().upper()
    year = _fy(period)
    period = f"FY{year}"
    prior = f"FY{year - 1}"
    cur_doc, prev_doc = f"AR{year}", f"AR{year - 1}"

    report_rows = _rows_for(ticker, period, rows)
    if not report_rows:
        raise CompanyDataError(f"No Stage B observations for {ticker} {period}")
    basis = _choose_basis(report_rows)
    if basis is None:
        raise CompanyDataError(f"No reporting basis for {ticker} {period}")

    sample = report_rows[0]
    cur_usable, cur_excluded = _collect(report_rows, basis=basis, designation="current")
    prior_usable, prior_excluded = _collect(report_rows, basis=basis, designation="comparative",
                                            comparative_label=str(year - 1))
    cur_fields, notes = _build_period_fields(cur_usable, ticker=ticker, period=period,
                                             doc=cur_doc, role=None,
                                             withheld=_source_withheld(cur_excluded))
    periods: dict[str, Any] = {
        period: {
            "period": period,
            "period_end": sample.get("fiscal_year_end_date"),
            "fields": cur_fields,
        }
    }

    prior_fields: dict[str, Any] = {}
    if prior_usable:
        prior_fields, prior_notes = _build_period_fields(prior_usable, ticker=ticker,
                                                         period=prior, doc=cur_doc,
                                                         role="restated_comparative",
                                                         withheld=_source_withheld(prior_excluded))
        notes.extend(prior_notes)
    prior_present = any(prior_fields.get(m, {}).get("value") is not None
                        for m in ("Revenue", "NetIncome"))

    original_fields: dict[str, Any] = {}
    original_rows = _rows_for(ticker, prior, rows)
    if prior_present and original_rows:
        orig_usable, _ = _collect(original_rows, basis=basis, designation="current")
        original_fields, _ = _build_period_fields(orig_usable, ticker=ticker, period=prior,
                                                  doc=prev_doc, role=None)
    if prior_present:
        prior_end = None
        if sample.get("fiscal_year_end_date"):
            end = sample["fiscal_year_end_date"]
            prior_end = f"{int(end[:4]) - 1}{end[4:]}"
        block: dict[str, Any] = {
            "period": prior,
            "period_end": prior_end,
            "preferred_basis": f"restated_comparative_in_{cur_doc}",
            "fields": prior_fields,
        }
        if original_fields:
            block["cross_check_vs_AR2024_original"] = _cross_check_block(
                prior_fields, original_fields, cur_doc=cur_doc, prev_doc=prev_doc)
        periods[prior] = block

    pdf_rel = sample.get("source_pdf_relative_path")
    prev_pdf = (original_rows[0].get("source_pdf_relative_path") if original_rows else None)
    raw = {
        "entity": ticker,
        "name": sample.get("company_name") or ticker,
        "exchange": "PSX",
        "currency": "PKR",
        "basis": basis,
        "period_kind": "annual",
        "sector": sample.get("sector"),
        "data_source": "stage_b_corrected_observations",
        "notes": [
            "Generated from Phase 15 Stage B corrected_observations.csv by stage_b_loader.py.",
            f"{period} values are taken from the {period} annual report ({cur_doc}), {basis} basis.",
            (f"{prior} working values use the comparative column of {cur_doc}; "
             f"{prev_doc} originals are kept for the cross-check.") if prior_present else
            f"No usable {prior} comparative figures: temporal checks are unavailable.",
            "Missing values are declared, never zero-filled. Derived values are flagged.",
        ] + notes,
        "sources": {
            cur_doc: {"file": pdf_rel, "title": f"{sample.get('company_name')} Annual Report {year}",
                      "year_ended": sample.get("fiscal_year_end_date")},
        },
        "periods": periods,
    }
    if prev_pdf and original_fields:
        raw["sources"][prev_doc] = {
            "file": prev_pdf,
            "title": f"{sample.get('company_name')} Annual Report {year - 1}",
            "year_ended": original_rows[0].get("fiscal_year_end_date"),
        }

    diagnostics = {
        "ticker": ticker,
        "period": period,
        "basis": basis,
        "prior_period": prior if prior_present else None,
        "has_original_prior_filing": bool(original_fields),
        "excluded_rows": cur_excluded + prior_excluded,
        "notes": notes,
    }
    return {"raw": raw, "diagnostics": diagnostics}


def field_status_counts(raw: dict[str, Any]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for period, block in (raw.get("periods") or {}).items():
        counts = {"reported": 0, "derived": 0, "missing": 0, "inconsistent": 0}
        for metric in REQUIRED_FIELDS:
            field = (block.get("fields") or {}).get(metric) or {}
            prov = field.get("provenance") or ("reported" if field.get("value") is not None else "missing")
            counts[prov] = counts.get(prov, 0) + 1
        out[period] = counts
    return out


def used_observations(raw: dict[str, Any]) -> list[dict[str, Any]]:
    """Every Stage B observation a curated document relies on (for PDF validation)."""
    out = []
    for period, block in (raw.get("periods") or {}).items():
        for metric, field in (block.get("fields") or {}).items():
            if field.get("observation_id") and field.get("value") is not None:
                out.append({"period": period, "metric": metric,
                            "observation_id": field["observation_id"],
                            "pdf_path": field.get("pdf_path"), "pdf_page": field.get("pdf_page"),
                            "original_value_text": field.get("original_value_text")})
        cross = block.get("cross_check_vs_AR2024_original") or {}
        for section in ("matches", "differences"):
            for metric, entry in (cross.get(section) or {}).items():
                if entry.get("original_observation_id"):
                    out.append({"period": period, "metric": metric, "role": "original",
                                "observation_id": entry["original_observation_id"],
                                "pdf_path": entry.get("original_pdf_path"),
                                "pdf_page": entry.get("original_pdf_page"),
                                "original_value_text": entry.get("original_value_text")})
    return out


def load_registry(path: Path | None = None) -> dict[str, Any]:
    reg_path = path or REGISTRY_PATH
    if not reg_path.exists():
        return {"companies": [], "missing": True}
    return json.loads(reg_path.read_text(encoding="utf-8"))
