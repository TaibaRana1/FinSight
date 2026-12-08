"""Independent PDF claim verification (initial_verification/pdf_verify.py).

Synthetic annual-report PDFs are generated in memory (no fixture files, no new dependency),
so every expected value is known exactly. The real-data test at the end mutates a Stage B
value in memory and runs against the real NML FY2025 annual report when data.zip is present.

    python tests/run_pytest_style.py tests/test_pdf_verification.py
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

FFI = Path(__file__).resolve().parents[1]
for _p in (FFI, FFI / "initial_verification"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import pytest  # noqa: E402 - stand-in provided by tests/run_pytest_style.py

import pdf_verify as pv  # noqa: E402
from run_context import company_context, using_context  # noqa: E402
from verify import verify_claims_document  # noqa: E402

NML25 = "data/raw/psx/textile/NML/annual/FY2025.pdf"
NML24 = "data/raw/psx/textile/NML/annual/FY2024.pdf"
SYS25 = "data/raw/psx/technology/SYS/annual/FY2025.pdf"


# --------------------------------------------------------------------------- PDF builder
def _esc(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def make_pdf(pages: list[list[tuple[float, float, str]]]) -> bytes:
    """Minimal valid PDF: one Helvetica text object per (x, y, text) cell."""
    objects: list[bytes] = []
    kids = []
    font_id = 3
    page_ids = []
    next_id = 4
    content_objs = []
    for cells in pages:
        stream = "".join(f"BT /F1 9 Tf {x} {y} Td ({_esc(t)}) Tj ET\n" for x, y, t in cells).encode("latin-1")
        page_id, content_id = next_id, next_id + 1
        next_id += 2
        page_ids.append(page_id)
        content_objs.append((page_id, content_id, stream))
        kids.append(f"{page_id} 0 R")
    objects_by_id: dict[int, bytes] = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        2: f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>".encode(),
        font_id: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    }
    for page_id, content_id, stream in content_objs:
        objects_by_id[page_id] = (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] "
                                  f"/Resources << /Font << /F1 {font_id} 0 R >> >> "
                                  f"/Contents {content_id} 0 R >>").encode()
        objects_by_id[content_id] = (f"<< /Length {len(stream)} >>\nstream\n".encode() + stream
                                     + b"endstream")
    out = bytearray(b"%PDF-1.4\n")
    offsets = {}
    for oid in sorted(objects_by_id):
        offsets[oid] = len(out)
        out += f"{oid} 0 obj\n".encode() + objects_by_id[oid] + b"\nendobj\n"
    xref = len(out)
    total = max(objects_by_id) + 1
    out += f"xref\n0 {total}\n0000000000 65535 f \n".encode()
    for oid in range(1, total):
        out += f"{offsets[oid]:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {total} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    del objects, page_ids
    return bytes(out)


def _row(y, label, note, cur, prev):
    cells = [(50, y, label)]
    if note:
        cells.append((300, y, note))
    cells += [(380, y, cur), (470, y, prev)]
    return cells


def pl_page(*, year=2025, revenue="217,175,255", prev_revenue="212,511,599", cogs="(184,013,926)",
            prev_cogs="(178,820,156)", gp="33,161,329", prev_gp="33,691,443", pat="4,738,442",
            prev_pat="10,508,575", unit="(Rupees in thousand)", title="CONSOLIDATED STATEMENT OF PROFIT OR LOSS"):
    cells = [(50, 800, title), (50, 785, f"For the year ended June 30, {year}"),
             (300, 760, "Note"), (380, 760, str(year)), (470, 760, str(year - 1)),
             (380, 748, unit)]
    y = 720
    for label, note, cur, prev in (("REVENUE", "31", revenue, prev_revenue),
                                   ("COST OF SALES", "32", cogs, prev_cogs),
                                   ("GROSS PROFIT", "", gp, prev_gp),
                                   ("PROFIT AFTER TAXATION", "", pat, prev_pat)):
        cells += _row(y, label, note, cur, prev)
        y -= 16
    return cells


def fp_page(*, year=2025, title="CONSOLIDATED STATEMENT OF FINANCIAL POSITION", unit="(Rupees in thousand)"):
    cells = [(50, 800, title), (50, 785, f"As at June 30, {year}"),
             (300, 760, "Note"), (380, 760, str(year)), (470, 760, str(year - 1)),
             (380, 748, unit), (50, 720, "CURRENT ASSETS")]
    cells += _row(704, "Stock-in-trade", "23", "65,630,926", "51,724,654")
    cells += _row(688, "Trade debts", "24", "68,713,023", "75,581,570")
    cells += [(380, 672, "134,343,949"), (470, 672, "127,306,224")]
    cells += _row(640, "Total equity", "", "170,238,313", "157,847,811")
    cells += [(50, 624, "CURRENT LIABILITIES")]
    cells += _row(608, "Trade and other payables", "10", "20,439,377", "19,827,841")
    cells += _row(592, "Short term borrowings", "12", "71,234,652", "63,513,817")
    cells += [(380, 576, "91,674,029"), (470, 576, "83,341,658")]
    cells += _row(560, "TOTAL LIABILITIES", "", "130,030,564", "115,858,545")
    return cells


# --------------------------------------------------------------------------- evidence store
def _field(metric, value, page, label, *, pdf=NML25, source="AR2025", period="FY2025"):
    return {"metric": metric, "value": value, "unit": "PKR", "evidence_id": f"NML-{period}-{metric}",
            "source": source, "pdf_page": page, "label_in_source": label, "pdf_path": pdf,
            "provenance": "reported"}


def cleaned_store(*, revenue_stage_b=217_175_255_000.0, basis="consolidated"):
    cur = {
        "Revenue": _field("Revenue", revenue_stage_b, 1, "REVENUE"),
        "CostOfRevenue": _field("CostOfRevenue", 184_013_926_000.0, 1, "COST OF SALES"),
        "GrossProfit": _field("GrossProfit", 33_161_329_000.0, 1, "GROSS PROFIT"),
        "NetIncome": _field("NetIncome", 4_738_442_000.0, 1, "PROFIT AFTER TAXATION"),
        "CurrentAssets": _field("CurrentAssets", 134_343_949_000.0, 2, "Total current assets"),
        "CurrentLiabilities": _field("CurrentLiabilities", 91_674_029_000.0, 2, "Total current liabilities"),
        "TotalLiabilities": _field("TotalLiabilities", 130_030_564_000.0, 2, "TOTAL LIABILITIES"),
        "TotalEquity": _field("TotalEquity", 170_238_313_000.0, 2, "Total equity"),
    }
    prev = {k: {**copy.deepcopy(v), "evidence_id": f"NML-FY2024-{k}", "role": "restated_comparative"}
            for k, v in cur.items()}
    prev["Revenue"]["value"] = 212_511_599_000.0
    # Flat fact records, as clean.py writes them (read by the old reference-store verifier).
    records = [{"entity": "NML", "period": p, **f} for p, fields in (("FY2025", cur), ("FY2024", prev))
               for f in fields.values()]
    return {
        "entity": "NML", "name": "Nishat Mills Limited", "basis": basis, "currency": "PKR",
        "records": records,
        "sources": {"AR2025": {"file": NML25}, "AR2024": {"file": NML24}},
        "periods": {
            "FY2025": {"period": "FY2025", "fields": cur},
            "FY2024": {"period": "FY2024", "fields": prev,
                       "cross_check_vs_AR2024_original": {
                           "source": "AR2024", "pl_pdf_page": 1, "sofp_pdf_page": 2,
                           "matches": {}, "differences": {"Revenue": {
                               "ar2024_original": 210_000_000_000.0, "ar2025_restated": 212_511_599_000.0,
                               "original_pdf_path": NML24, "original_pdf_page": 1}}}},
        },
    }


def claim(cid, metric, value, unit, period="FY2025", *, eid=None, basis=None, comparison=None, text=None):
    return {"claim_id": cid, "metric": metric, "metric_key": metric, "claimed_value": value,
            "unit": unit, "period": period, "comparison_period": comparison,
            "evidence_id": eid or f"NML-{period}-{metric}", "value_basis": basis,
            "span_in_sentence": {"text": text or str(value)}}


def standard_pdfs(**pl_kwargs):
    return {NML25: make_pdf([pl_page(**pl_kwargs), fp_page()]),
            NML24: make_pdf([pl_page(year=2024, revenue="210,000,000", prev_revenue="190,000,000"),
                             fp_page(year=2024)])}


def run(claims, *, pdfs=None, cleaned=None, basis="consolidated"):
    pdfs = standard_pdfs() if pdfs is None else pdfs
    source = pv.PdfPageSource(resolver=lambda rel: pdfs.get(rel))
    ctx = company_context("NML", "FY2025", name="Nishat Mills Limited", prior_period="FY2024",
                          basis=basis)
    with using_context(ctx):
        return pv.verify_claims_against_pdf({"entity": "NML", "claims": claims},
                                            cleaned or cleaned_store(basis=basis), source=source)


def one(doc):
    assert len(doc["results"]) == 1, doc["results"]
    return doc["results"][0]


# --------------------------------------------------------------------------- tests
def test_1_correct_extraction_supported_independent_pdf():
    r = one(run([claim("C1", "Revenue", 217.2, "PKR_billion")]))
    assert r["outcome"] == "Supported", r["explanation"]
    assert r["independence"] == "independent_pdf"
    assert r["pdf_filename"] == "FY2025.pdf" and r["pdf_page"] == 1
    assert abs(r["pdf_value"] - 217.175255) < 1e-9
    assert r["page_unit"] == "thousand"
    assert not r["extraction_error_detected"]


def test_2_extraction_error_contradicted_where_old_verifier_agreed():
    """Stage B says 207 bn, the PDF says 217 bn, the report says 207 bn."""
    cleaned = cleaned_store(revenue_stage_b=207_175_255_000.0)
    claims = [claim("C1", "Revenue", 207.2, "PKR_billion"),
              claim("C2", "NetProfitMargin", round(4_738_442 / 207_175_255 * 100, 2), "%")]
    # The old (reference-store) check agrees with the wrong extracted value.
    ctx = company_context("NML", "FY2025", name="Nishat Mills Limited", prior_period="FY2024",
                          basis="consolidated")
    with using_context(ctx):
        old = verify_claims_document({"entity": "NML", "claims": claims[:1]}, cleaned,
                                     {"entity": "NML", "metrics_by_period": {}})
    assert old["results"][0]["status"] == "Supported"

    doc = run(claims, cleaned=cleaned)
    rev, npm = doc["results"]
    assert rev["outcome"] == "Contradicted", rev["explanation"]
    assert rev["extraction_error_detected"] is True
    assert abs(rev["pdf_value"] - 217.175255) < 1e-9
    assert npm["outcome"] == "Contradicted", npm["explanation"]  # ratio from the wrong revenue
    assert doc["summary"]["extraction_errors_detected"] == 2

    merged = pv.apply_pdf_verification(copy.deepcopy(old), {"results": [rev], "summary": doc["summary"]})
    row = merged["results"][0]
    assert row["status"] == "Contradicted" and row["independence"] == "independent_pdf"
    assert row["reference_store_status"] == "Supported"
    assert merged["summary"]["contradicted"] == 1 and merged["summary"]["supported"] == 0


def test_3_rounding_million_page_to_billion_claim():
    pdfs = {NML25: make_pdf([pl_page(revenue="217,175", prev_revenue="212,512", cogs="(184,014)",
                                     prev_cogs="(178,820)", gp="33,161", prev_gp="33,691",
                                     pat="4,738", prev_pat="10,509", unit="(Rupees in million)"),
                             fp_page(unit="(Rupees in million)")])}
    r = one(run([claim("C1", "Revenue", 217.2, "PKR_billion")], pdfs=pdfs))
    assert r["outcome"] == "Supported", r["explanation"]
    assert r["page_unit"] == "million"
    r = one(run([claim("C1", "Revenue", 217.3, "PKR_billion")], pdfs=pdfs))
    assert r["outcome"] == "Contradicted"  # outside half a displayed unit (+-0.05)


def test_4_missing_pdf_unverifiable_no_stage_b_fallback():
    r = one(run([claim("C1", "Revenue", 217.2, "PKR_billion")], pdfs={}))
    assert r["outcome"] == "Unverifiable"
    assert r["independence"] == "unverifiable"
    assert r["pdf_value"] is None
    assert "not available" in r["explanation"]
    merged = pv.apply_pdf_verification(
        {"results": [{"claim_id": "C1", "status": "Supported", "verification_mode": "limited_independence"}],
         "summary": {}}, {"results": [r], "summary": {}})
    row = merged["results"][0]
    assert row["independence"] == "limited_independence"  # never independent_pdf
    assert merged["summary"]["independent_pdf_supported"] == 0


def test_5_wrong_company_evidence_rejected():
    cleaned = cleaned_store()
    cleaned["periods"]["FY2025"]["fields"]["Revenue"]["pdf_path"] = SYS25
    pdfs = {**standard_pdfs(), SYS25: make_pdf([pl_page(), fp_page()])}
    r = one(run([claim("C1", "Revenue", 217.2, "PKR_billion")], pdfs=pdfs, cleaned=cleaned))
    assert r["outcome"] == "Unverifiable" and "does not belong to NML" in r["explanation"]
    assert r["inputs"][0]["rejected_evidence"] is True
    r = one(run([claim("C1", "Revenue", 217.2, "PKR_billion", eid="SYS-FY2025-Revenue")]))
    assert r["outcome"] == "Unverifiable" and "belongs to SYS" in r["explanation"]


def test_6_wrong_financial_year_evidence_rejected():
    cleaned = cleaned_store()
    cleaned["periods"]["FY2025"]["fields"]["Revenue"]["pdf_path"] = NML24
    r = one(run([claim("C1", "Revenue", 217.2, "PKR_billion")], cleaned=cleaned))
    assert r["outcome"] == "Unverifiable" and "FY2024 filing" in r["explanation"]
    # Right file name but the cited page only has 2024/2023 columns.
    pdfs = {NML25: make_pdf([pl_page(year=2024), fp_page()])}
    r = one(run([claim("C1", "Revenue", 217.2, "PKR_billion")], pdfs=pdfs))
    assert r["outcome"] == "Unverifiable" and "not one of them" in r["explanation"]


def test_7_unit_handling():
    # Unambiguous conversion: thousand page, claim in PKR million.
    r = one(run([claim("C1", "Revenue", 217175.3, "PKR_million", text="217,175.3")]))
    assert r["outcome"] == "Supported", r["explanation"]
    # Page declares both thousand and million: ambiguous.
    pdfs = {NML25: make_pdf([pl_page(unit="(Rupees in thousand) figures in million"), fp_page()])}
    r = one(run([claim("C1", "Revenue", 217.2, "PKR_billion")], pdfs=pdfs))
    assert r["outcome"] == "Unverifiable" and "ambiguous" in r["explanation"]
    # Page declares plain Rupees but the claim only matches at a 1000x scale.
    pdfs = {NML25: make_pdf([pl_page(unit="Rupees"), fp_page()])}
    r = one(run([claim("C1", "Revenue", 217.2, "PKR_billion")], pdfs=pdfs))
    assert r["outcome"] == "Unverifiable" and "different scale" in r["explanation"]


def test_8_consolidated_vs_unconsolidated():
    pdfs = {NML25: make_pdf([pl_page(title="UNCONSOLIDATED STATEMENT OF PROFIT OR LOSS"), fp_page()])}
    r = one(run([claim("C1", "Revenue", 217.2, "PKR_billion")], pdfs=pdfs))
    assert r["outcome"] == "Unverifiable" and "basis is consolidated" in r["explanation"]
    # Unconsolidated report: a consolidated page is rejected, an unconsolidated one is used.
    r = one(run([claim("C1", "Revenue", 217.2, "PKR_billion")], basis="unconsolidated"))
    assert r["outcome"] == "Unverifiable" and "consolidated statement" in r["explanation"]
    r = one(run([claim("C1", "Revenue", 217.2, "PKR_billion")], pdfs=pdfs, basis="unconsolidated"))
    assert r["outcome"] == "Supported", r["explanation"]


def test_9_restated_and_original_kept_apart():
    claims = [claim("C1", "Revenue", 212.5, "PKR_billion", "FY2024", basis="restated"),
              claim("C2", "Revenue", 212.5, "PKR_billion", "FY2024", basis="original"),
              claim("C3", "Revenue", 210.0, "PKR_billion", "FY2024", basis="original")]
    restated, wrong_original, original = run(claims)["results"]
    assert restated["outcome"] == "Supported" and restated["pdf_filename"] == "FY2025.pdf"
    assert wrong_original["outcome"] == "Contradicted", wrong_original["explanation"]
    assert original["outcome"] == "Supported" and original["pdf_filename"] == "FY2024.pdf"
    assert original["value_basis"] == "original" and restated["value_basis"] == "restated"


def test_10_temporal_current_and_comparative_columns():
    growth = round((217_175_255 - 212_511_599) / 212_511_599 * 100, 2)
    claims = [claim("C1", "RevenueGrowth", growth, "%", comparison="FY2024"),
              claim("C2", "RevenueGrowth", 5.0, "%", comparison="FY2024"),
              claim("C3", "Revenue", 212.5, "PKR_billion", "FY2024"),
              claim("C4", "Revenue", 212.5, "PKR_billion", "FY2024", eid="NML-FY2025-Revenue"),
              claim("C5", "CurrentRatio", round(134_343_949 / 91_674_029, 2), "x"),
              claim("C6", "DebtToEquity", round(115_858_545 / 157_847_811, 2), "x", "FY2024")]
    g_ok, g_bad, prior, mismatched, cr, de = run(claims)["results"]
    assert g_ok["outcome"] == "Supported", g_ok["explanation"]
    assert g_ok["method"] == "pdf_ratio_recompute" and len(g_ok["inputs"]) == 2
    assert {i["period"] for i in g_ok["inputs"]} == {"FY2025", "FY2024"}
    assert g_bad["outcome"] == "Contradicted"
    assert prior["outcome"] == "Supported" and prior["inputs"][0]["value_text"] == "212,511,599"
    assert mismatched["outcome"] == "Unverifiable" and "does not match" in mismatched["explanation"]
    assert cr["outcome"] == "Supported", cr["explanation"]  # subtotal under CURRENT ASSETS heading
    assert de["outcome"] == "Supported", de["explanation"]


def test_ambiguous_duplicate_lines_unverifiable():
    cells = pl_page() + _row(640, "REVENUE", "31", "999,999,999", "1")
    pdfs = {NML25: make_pdf([cells, fp_page()])}
    r = one(run([claim("C1", "Revenue", 217.2, "PKR_billion")], pdfs=pdfs))
    assert r["outcome"] == "Unverifiable" and "ambiguous" in r["explanation"]


def test_subtotal_rule_never_guesses_grand_totals_or_bad_sums():
    """Regression: 'Total assets' under an 'ASSETS' heading once read the non-current subtotal."""
    assets_page = [(50, 800, "CONSOLIDATED STATEMENT OF FINANCIAL POSITION"),
                   (300, 760, "Note"), (380, 760, "2025"), (470, 760, "2024"),
                   (380, 748, "(Rupees in thousand)"), (50, 720, "ASSETS"),
                   (50, 704, "NON-CURRENT ASSETS")]
    assets_page += _row(688, "Property, plant and equipment", "16", "100,000", "90,000")
    assets_page += [(380, 672, "100,000"), (470, 672, "90,000")]
    assets_page += [(50, 656, "CURRENT ASSETS")]
    assets_page += _row(640, "Stock-in-trade", "23", "50,000", "40,000")
    assets_page += _row(624, "Cash and bank balances", "30", "9,000", "8,000")
    assets_page += [(380, 608, "60,000"), (470, 608, "48,000")]  # wrong: items sum to 59,000
    assets_page += [(380, 592, "160,000"), (470, 592, "138,000")]
    cleaned = cleaned_store()
    cleaned["periods"]["FY2025"]["fields"]["TotalAssets"] = _field("TotalAssets", 160_000_000.0, 2, "Total assets")
    cleaned["periods"]["FY2025"]["fields"]["CurrentAssets"]["value"] = 60_000_000.0
    pdfs = {NML25: make_pdf([pl_page(), assets_page])}
    total, current = run([claim("C1", "TotalAssets", 160.0, "PKR_million"),
                          claim("C2", "CurrentAssets", 60.0, "PKR_million")],
                         pdfs=pdfs, cleaned=cleaned)["results"]
    assert total["outcome"] == "Unverifiable", total["explanation"]  # no labelled grand-total line
    assert current["outcome"] == "Unverifiable" and "sum" in current["explanation"]


def _unreadable_liabilities_store(equity_stage_b):
    """Total liabilities cannot be found on the PDF page; Stage B equity is ``equity_stage_b``."""
    cleaned = cleaned_store()
    fields = cleaned["periods"]["FY2025"]["fields"]
    fields["TotalLiabilities"]["label_in_source"] = "Liabilities not printed on this page"
    fields["TotalEquity"]["value"] = equity_stage_b
    return cleaned


def _merge(r, prior_status="Supported"):
    """Merge one PDF result into a reference-store row that (wrongly) supports the claim."""
    doc = {"results": [{"claim_id": r["claim_id"], "status": prior_status,
                        "verification_mode": "limited_independence"}], "summary": {}}
    return pv.apply_pdf_verification(doc, {"results": [r], "summary": {}})


def _sources(r):
    return {(s["period"], s["metric"]): s for s in r["input_sources"]}


def test_pdf_disproved_input_blocks_stage_b_support():
    """Regression (MLCF FY2025 pattern): one ratio input unreadable, another disproved by the PDF.

    Stage B equity -496 thousand gave a debt-to-equity claim of -262,158x. The PDF prints equity
    170,238,313 thousand, so the claim is Contradicted, but only with mixed evidence (total
    liabilities could not be read), so it must never be labelled independently PDF-verified.
    """
    wrong = -496_000.0
    claimed = round(130_030_564_000.0 / wrong, 2)
    r = one(run([claim("C1", "DebtToEquity", claimed, "x")],
                cleaned=_unreadable_liabilities_store(wrong)))
    assert r["outcome"] == "Contradicted", r["explanation"]
    assert r["independence"] == "mixed_evidence" and r["evidence_basis"] == "mixed"
    assert r["method"] == "pdf_partial_recompute" and r["extraction_error_detected"]
    assert r["pdf_value"] is None  # never a PDF value when Stage B supplied an input
    assert abs(r["mixed_value"] - 130_030_564 / 170_238_313) < 1e-6
    src = _sources(r)
    assert src[("FY2025", "TotalLiabilities")]["source"] == "stage_b"
    assert src[("FY2025", "TotalLiabilities")]["status"] == "stage_b_used_not_read_from_pdf"
    assert src[("FY2025", "TotalEquity")]["source"] == "pdf"
    assert src[("FY2025", "TotalEquity")]["status"] == "pdf_contradicts_stage_b"
    row = _merge(r)["results"][0]
    assert row["status"] == "Contradicted" and row["independence"] == "mixed_evidence"
    counts = pv.independence_counts([row])
    assert counts["mixed_evidence_contradicted"] == 1 and counts["independent_pdf_contradicted"] == 0


def _derived_liabilities_store(equity_stage_b):
    """TotalLiabilities derived as TotalAssets - TotalEquity; total assets is not on the page."""
    cleaned = cleaned_store()
    fields = cleaned["periods"]["FY2025"]["fields"]
    total_assets = 300_268_877_000.0  # true TL + true TE
    fields["TotalAssets"] = _field("TotalAssets", total_assets, 2, "Total assets")
    fields["TotalEquity"]["value"] = equity_stage_b
    fields["TotalLiabilities"].update({
        "value": total_assets - equity_stage_b, "label_in_source": "Derived: Total assets - Total equity",
        "derived": True, "formula": "TotalAssets - TotalEquity",
        "components": {"TotalAssets": total_assets, "TotalEquity": equity_stage_b}})
    return cleaned


def test_derived_fallback_is_rebuilt_from_pdf_components():
    """A derived input the PDF cannot read is rebuilt with every PDF-read component, so the wrong
    Stage B equity never leaks into the fallback total liabilities (MLCF FY2025 pattern)."""
    wrong = -496_000.0
    cleaned = _derived_liabilities_store(wrong)
    tl_stage_b = cleaned["periods"]["FY2025"]["fields"]["TotalLiabilities"]["value"]
    r = one(run([claim("C1", "DebtToEquity", round(tl_stage_b / wrong, 2), "x")], cleaned=cleaned))
    assert r["outcome"] == "Contradicted" and r["independence"] == "mixed_evidence", r["explanation"]
    tl = _sources(r)[("FY2025", "TotalLiabilities")]
    assert tl["source"] == "mixed" and tl["status"] == "rebuilt_from_pdf_and_stage_b_components"
    assert tl["value_used_pkr"] == 300_268_877_000.0 - 170_238_313_000.0  # TA (Stage B) - TE (PDF)
    comps = {c["metric"]: c for c in tl["components"]}
    assert comps["TotalAssets"]["source"] == "not_read"
    assert comps["TotalEquity"]["status"] == "pdf_contradicts_stage_b"
    assert abs(r["mixed_value"] - 130_030_564 / 170_238_313) < 1e-6 and r["pdf_value"] is None


def test_input_contradicted_claim_is_never_supported():
    """Regression (INDU FY2024 C004/C010): the PDF disproves an essential input, the mixed
    recompute still matches the claim, and Stage B agrees: Unverifiable, never Supported."""
    off = 170_000_000_000.0  # Stage B equity 0.14 % below the PDF figure
    claimed = round(130_030_564_000.0 / off, 2)  # 0.76; with the PDF equity also 0.76
    r = one(run([claim("C1", "DebtToEquity", claimed, "x")], cleaned=_unreadable_liabilities_store(off)))
    assert r["outcome"] == "Unverifiable", r["explanation"]
    assert r["input_contradicted"] and r["pdf_value"] is None and r["mixed_value"] is not None
    assert "within tolerance" in r["explanation"]
    row = _merge(r)["results"][0]
    assert row["status"] == "Unverifiable" and row["independence"] == "unverifiable"
    counts = pv.independence_counts([row])
    assert counts["input_contradicted_unverifiable"] == 1 and counts["limited_independence_supported"] == 0
    # Inputs that agree with Stage B: unchanged plain "not all read" result, Stage B support kept.
    good = 170_238_313_000.0
    r = one(run([claim("C1", "DebtToEquity", round(130_030_564_000.0 / good, 2), "x")],
                cleaned=_unreadable_liabilities_store(good)))
    assert r["outcome"] == "Unverifiable" and r["method"] == "pdf_ratio_recompute"
    assert not r["input_contradicted"]
    assert _merge(r)["results"][0]["independence"] == "limited_independence"


_GRAND_PAGE = """                                   2025          2024
                         Note        (Rupees in thousand)
ASSETS
NON - CURRENT ASSETS
Property, plant and equipment   19   72,403,474    72,786,438
Long term deposits              23    9,673,143       182,673
                                     82,076,617    72,969,111
CURRENT ASSETS
Stock-in-trade                  25   30,000,000    20,000,000
Cash and bank balances          32    6,654,982     7,374,875
                                     36,654,982    27,374,875
{extra}                                     {grand}    100,343,986
"""


def test_grand_total_assets_read_only_through_balance_sheet_identity():
    """MLCF-style unlabelled total assets: read only if it equals the NCA + CA subtotals."""
    page = _GRAND_PAGE.format(extra="", grand="118,731,599")
    ok = pv.read_line_item(page, "Total assets", "2025")
    assert ok.ok and ok.value == 118_731_599 and "unlabelled grand total" in ok.reason, ok
    prior = pv.read_line_item(page, "Total assets", "2024")
    assert prior.ok and prior.value == 100_343_986
    bad_sum = pv.read_line_item(_GRAND_PAGE.format(extra="", grand="118,731,700"), "Total assets", "2025")
    assert not bad_sum.ok
    held = _GRAND_PAGE.format(extra="Non-current assets held for sale   1,000   1,000\n",
                              grand="118,732,599")
    assert not pv.read_line_item(held, "Total assets", "2025").ok  # identity not checkable: no guess


_MLCF_DIR = FFI / "data" / "companies" / "MLCF" / "FY2025"


@pytest.mark.skipif(not (FFI.parent / "data.zip").exists()
                    or not (_MLCF_DIR / "MLCF_FY2025_cleaned.json").exists(),
                    reason="needs data.zip and the generated MLCF FY2025 bundle")
def test_real_mlcf_fy2025_debt_to_equity_from_pdf():
    """Real MLCF FY2025: Stage B equity is the non-controlling-interest line (-496 / 28,713
    thousand). From the PDF alone: TA 118,731,599 / 100,343,986 (grand total = NCA + CA) and
    equity 70,959,286 / 57,643,643 -> D/E 0.67x (FY2025) and 0.74x (FY2024)."""
    cleaned = json.loads((_MLCF_DIR / "MLCF_FY2025_cleaned.json").read_text(encoding="utf-8"))
    claims = [claim("C010", "DebtToEquity", -239379.22, "x", eid="MLCF-FY2025-DebtToEquity"),
              claim("C011", "DebtToEquity", 3493.72, "x", "FY2024", eid="MLCF-FY2024-DebtToEquity")]
    ctx = company_context("MLCF", "FY2025", name="Maple Leaf Cement Factory Limited",
                          prior_period="FY2024", basis=cleaned.get("basis") or "consolidated")
    with using_context(ctx):
        doc = pv.verify_claims_against_pdf({"entity": "MLCF", "claims": claims}, cleaned)
    fy25, fy24 = doc["results"]
    for r, expect in ((fy25, 0.67), (fy24, 0.74)):
        assert r["outcome"] == "Contradicted" and r["independence"] == "independent_pdf", r["explanation"]
        assert round(r["pdf_value"], 2) == expect and r["mixed_value"] is None
        assert all(s["source"] == "pdf" for s in r["input_sources"])
        assert r["extraction_error_detected"]
    tl = _sources(fy25)[("FY2025", "TotalLiabilities")]
    assert tl["value_used_pkr"] == 118_731_599_000.0 - 70_959_286_000.0


def test_ui_labels_separate_mixed_from_pdf_contradictions():
    sys.path.insert(0, str(FFI.parent))
    import mid2_web  # noqa: WPS433

    mixed = {"status": "Contradicted", "independence": "mixed_evidence", "unit": "x",
             "pdf_verification": {"outcome": "Contradicted", "independence": "mixed_evidence",
                                  "mixed_value": 0.7638, "pdf_value": None, "evidence_basis": "mixed",
                                  "input_sources": [{"metric": "TotalEquity", "period": "FY2025",
                                                     "source": "pdf"}]}}
    pdf = {"status": "Contradicted", "independence": "independent_pdf", "unit": "x",
           "pdf_verification": {"outcome": "Contradicted", "pdf_value": 1.49}}
    blocked = {"status": "Unverifiable", "independence": "unverifiable", "unit": "x",
               "pdf_verification": {"outcome": "Unverifiable", "input_contradicted": True}}
    fm, fp, fb = (mid2_web._pdf_fields(x) for x in (mixed, pdf, blocked))
    assert fm["independence_label"] == "Contradicted using mixed evidence"
    assert "Independently" not in fm["independence_label"] and fm["pdf_value_display"] == "—"
    assert fm["mixed_value_display"] and fm["input_sources"][0]["source_label"] == "PDF"
    assert fp["independence_label"] == "Contradicted (by PDF)"
    assert fb["independence_label"] == "Unverifiable (PDF disproves an input)"
    cov = {"coverage_pct": 100.0, "missing": 0, "inconsistent": 0, "derived": 0}
    supported = {"status": "Supported", "independence": "independent_pdf",
                 "pdf_verification": {"outcome": "Supported"}}
    t = mid2_web._trust({}, cov, prior="FY2024", independent_prior=True, legacy=False,
                        results=[mixed, pdf, blocked, supported])
    assert t["pdf_contradicted_claims"] == 1 and t["mixed_contradicted_claims"] == 1
    assert t["input_contradicted_claims"] == 1 and t["independently_verified_claims"] == 1
    assert t["trust_score"] == 25.0 and t["limited_independence_claims"] == 0


def test_scale_only_input_difference_is_unit_ambiguity_not_contradiction():
    """Regression (BWCL FY2024): a PDF figure equal to Stage B / 1000 is a page-unit misread."""
    scaled = 170_238_313_000.0 * 1000
    r = one(run([claim("C1", "DebtToEquity", round(130_030_564_000.0 / scaled, 4), "x")],
                cleaned=_unreadable_liabilities_store(scaled)))
    assert r["outcome"] == "Unverifiable" and "different scale" in r["explanation"], r["explanation"]
    assert not r["extraction_error_detected"]


def test_trust_score_weights_independence():
    sys.path.insert(0, str(FFI.parent))
    import mid2_web  # noqa: WPS433

    cov = {"coverage_pct": 100.0, "missing": 0, "inconsistent": 0, "derived": 0,
           "direct_coverage_pct": 100.0, "derived_coverage_pct": 0.0}
    pdf_rows = [{"status": "Supported", "independence": "independent_pdf",
                 "pdf_verification": {"outcome": "Supported"}}] * 4
    limited_rows = [{"status": "Supported", "independence": "limited_independence",
                     "pdf_verification": {"outcome": "Unverifiable"}}] * 4
    a = mid2_web._trust({}, cov, prior="FY2024", independent_prior=True, legacy=False, results=pdf_rows)
    b = mid2_web._trust({}, cov, prior="FY2024", independent_prior=True, legacy=False, results=limited_rows)
    assert a["trust_score"] == 100.0 and a["independent_pdf_pct"] == 100.0
    assert b["trust_score"] == 50.0 and b["independent_pdf_pct"] == 0.0
    assert a["claim_support_pct"] == b["claim_support_pct"] == 100.0


# --------------------------------------------------------------------------- real data
_REAL = FFI / "data" / "companies" / "NML" / "FY2025" / "NML_FY2025_cleaned.json"


@pytest.mark.skipif(not (FFI.parent / "data.zip").exists() or not _REAL.exists(),
                    reason="needs data.zip and the generated NML FY2025 bundle")
def test_real_nml_pdf_catches_injected_stage_b_error():
    """Real NML FY2025 annual report: a 10 bn extraction error in Stage B revenue is caught."""
    cleaned = json.loads(_REAL.read_text(encoding="utf-8"))
    good = cleaned["periods"]["FY2025"]["fields"]["Revenue"]["value"] / 1e9
    bad = copy.deepcopy(cleaned)
    bad["periods"]["FY2025"]["fields"]["Revenue"]["value"] -= 10_000_000_000.0
    ctx = company_context("NML", "FY2025", name="Nishat Mills Limited", prior_period="FY2024",
                          basis="consolidated")
    with using_context(ctx):
        ok = pv.verify_claims_against_pdf(
            {"claims": [claim("C1", "Revenue", round(good, 1), "PKR_billion")]}, cleaned)
        wrong = pv.verify_claims_against_pdf(
            {"claims": [claim("C1", "Revenue", round(good - 10, 1), "PKR_billion")]}, bad)
    assert one(ok)["outcome"] == "Supported", one(ok)["explanation"]
    r = one(wrong)
    assert r["outcome"] == "Contradicted" and r["extraction_error_detected"], r["explanation"]
