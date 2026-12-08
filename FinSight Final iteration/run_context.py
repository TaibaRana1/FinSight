"""Run context for the Mid-2 pipeline: which company and which period a run is for.

Every pipeline module used to hard-code Systems Limited (SYS), FY2025 / FY2024 and the
AR2025 / AR2024 filings. They now read those values from the active ``RunContext``.

* The default context is SYS FY2025, and its labels and paths match the legacy
  hard-coded values exactly, so the SYS reference outputs are unchanged.
* Other companies get a context built from the Stage B eligibility registry
  (see ``data_ingestion/stage_b_loader.py``). Their outputs go to
  ``data/companies/<TICKER>/<PERIOD>/`` so runs for different companies or years
  never share a file.

Schema keys inherited from the SYS dataset (``cross_check_vs_AR2024_original``,
``ar2024_original``, ``ar2025_restated``) are kept as *legacy key names*: for any
company they mean "prior-year original filing" and "current-filing comparative",
whatever the actual years are.
"""
from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent

# Legacy key names in the curated schema (kept for SYS backwards compatibility).
CROSS_CHECK_KEY = "cross_check_vs_AR2024_original"
ORIGINAL_KEY = "ar2024_original"
RESTATED_KEY = "ar2025_restated"


def _fy_number(period: str) -> int:
    text = str(period).upper().replace("FY", "")
    return int(text)


@dataclass(frozen=True)
class RunContext:
    ticker: str = "SYS"
    name: str = "Systems Limited"
    current_period: str = "FY2025"
    prior_period: str | None = "FY2024"
    basis: str = "consolidated"
    legacy_sys: bool = True
    tier: int | None = None
    extra: dict[str, Any] = field(default_factory=dict, compare=False, hash=False)

    # ---- labels -------------------------------------------------------
    @property
    def cur(self) -> str:
        return self.current_period

    @property
    def prev(self) -> str | None:
        return self.prior_period

    @property
    def cur_doc(self) -> str:
        """Filing that reports the current period (e.g. AR2025)."""
        return f"AR{_fy_number(self.current_period)}"

    @property
    def prev_doc(self) -> str | None:
        """Prior-year filing that holds original prior-period figures (e.g. AR2024)."""
        if not self.prior_period:
            return None
        return f"AR{_fy_number(self.prior_period)}"

    @property
    def has_prior(self) -> bool:
        return bool(self.prior_period)

    @property
    def comparison(self) -> str:
        if self.prior_period:
            return f"{self.current_period} vs {self.prior_period}"
        return f"{self.current_period} only (no comparative period available)"

    @property
    def periods(self) -> tuple[str, ...]:
        if self.prior_period:
            return (self.prior_period, self.current_period)
        return (self.current_period,)

    # ---- paths --------------------------------------------------------
    @property
    def stem(self) -> str:
        """File stem shared by report / claims / verification files."""
        return f"{self.ticker}_{self.current_period}"

    @property
    def company_dir(self) -> Path:
        return ROOT / "data" / "companies" / self.ticker / self.current_period

    def _path(self, legacy: Path, name: str) -> Path:
        return legacy if self.legacy_sys else self.company_dir / name

    @property
    def raw_path(self) -> Path:
        return self._path(ROOT / "data" / "raw" / "SYS" / "SYS_annual.json",
                          f"{self.stem}_annual.json")

    @property
    def clean_path(self) -> Path:
        return self._path(ROOT / "data" / "clean" / "SYS_cleaned.json", f"{self.stem}_cleaned.json")

    @property
    def validation_path(self) -> Path:
        return self._path(ROOT / "data" / "clean" / "SYS_validation.json",
                          f"{self.stem}_validation.json")

    @property
    def metrics_path(self) -> Path:
        return self._path(ROOT / "data" / "metrics" / "SYS_metrics.json", f"{self.stem}_metrics.json")

    @property
    def reference_path(self) -> Path:
        return self._path(ROOT / "data" / "reference" / "SYS_independent_reference.json",
                          f"{self.stem}_independent_reference.json")

    @property
    def report_txt_path(self) -> Path:
        return self._path(ROOT / "data" / "reports" / "generated" / "SYS_FY2025_report.txt",
                          f"{self.stem}_report.txt")

    @property
    def report_json_path(self) -> Path:
        return self._path(ROOT / "data" / "reports" / "generated" / "SYS_FY2025_report.json",
                          f"{self.stem}_report.json")

    @property
    def claims_path(self) -> Path:
        return self._path(ROOT / "data" / "claims" / "SYS_FY2025_claims.json",
                          f"{self.stem}_claims.json")

    @property
    def verification_path(self) -> Path:
        return self._path(ROOT / "data" / "verification" / "SYS_FY2025_verification.json",
                          f"{self.stem}_verification.json")

    @property
    def independent_verification_path(self) -> Path:
        return self._path(
            ROOT / "data" / "verification" / "SYS_FY2025_independent_verification.json",
            f"{self.stem}_independent_verification.json",
        )

    @property
    def pdf_verification_path(self) -> Path:
        """Independent PDF re-read of every claim (initial_verification/pdf_verify.py)."""
        return self._path(
            ROOT / "data" / "verification" / "SYS_FY2025_pdf_verification.json",
            f"{self.stem}_pdf_verification.json",
        )

    @property
    def refinement_path(self) -> Path:
        return self._path(ROOT / "data" / "verification" / "SYS_FY2025_refinement.json",
                          f"{self.stem}_refinement.json")

    @property
    def refined_dir(self) -> Path:
        return self._path(ROOT / "data" / "reports" / "generated" / "refined", "refined")

    @property
    def summary_path(self) -> Path:
        return self._path(ROOT / "data" / "metrics" / "SYS_mid2_pipeline_summary.json",
                          f"{self.stem}_mid2_pipeline_summary.json")

    @property
    def manifest_path(self) -> Path:
        return self.company_dir / "run_manifest.json"


SYS_CONTEXT = RunContext()

# A ContextVar, not a module global: each thread (e.g. each Flask request) sees its own
# active context, starting from the SYS default, so concurrent requests for different
# companies cannot read each other's labels or paths.
_active: ContextVar[RunContext] = ContextVar("finsight_run_context", default=SYS_CONTEXT)


def get_context() -> RunContext:
    return _active.get()


def set_context(context: RunContext) -> RunContext:
    """Activate a context; returns the previous one so callers can restore it."""
    previous = _active.get()
    _active.set(context)
    return previous


class using_context:  # noqa: N801 - used as a context manager
    """``with using_context(ctx): ...`` activates ctx and restores the previous one."""

    def __init__(self, context: RunContext) -> None:
        self.context = context
        self.previous: RunContext | None = None

    def __enter__(self) -> RunContext:
        self.previous = set_context(self.context)
        return self.context

    def __exit__(self, *exc: object) -> None:
        if self.previous is not None:
            set_context(self.previous)


def company_context(ticker: str, period: str, *, name: str, prior_period: str | None,
                    basis: str, tier: int | None = None) -> RunContext:
    ticker = ticker.strip().upper()
    if ticker == "SYS" and period == "FY2025":
        return SYS_CONTEXT
    return RunContext(
        ticker=ticker,
        name=name,
        current_period=period,
        prior_period=prior_period,
        basis=basis,
        legacy_sys=False,
        tier=tier,
    )
