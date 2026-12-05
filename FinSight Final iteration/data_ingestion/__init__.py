"""Multi-source financial data ingestion for FinSight Mid-2.

Produces draft evidence JSON that feeds the existing data_processing pipeline.
Uncertain extractions are flagged for review — never silently treated as verified.
"""

from .pdf_statements import extract_statements_from_pdf, draft_raw_from_extractions
from .multi_source import load_all_sources, SourceBundle
from .reference_store import build_independent_reference

__all__ = [
    "extract_statements_from_pdf",
    "draft_raw_from_extractions",
    "load_all_sources",
    "SourceBundle",
    "build_independent_reference",
]
