"""Iteration 3: audit external financial reports against official filing evidence."""

try:
    from .pipeline import audit_report_bytes, audit_report_file
except ImportError:  # pragma: no cover
    from pipeline import audit_report_bytes, audit_report_file

__all__ = ["audit_report_file", "audit_report_bytes"]
