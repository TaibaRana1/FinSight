"""Run the Mid-2 pipeline for one company-year on request (used by /api/reports/generate).

Each run is a separate ``pipeline_mid2.py --company T --period P`` process. The process
boundary means a run never leaves an active RunContext, module cache or partial state in
the web server. A per-(ticker, period) lock stops two requests from generating the same
company-year at once. Different company-years can run in parallel, because their outputs
live in separate folders.

SYS FY2025 is the curated reference bundle and is never regenerated from the web UI.
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import mid2_web

PIPELINE = mid2_web.FFI / "pipeline_mid2.py"
TIMEOUT_SECONDS = 900
EXIT_INELIGIBLE = 3

_locks: dict[tuple[str, str], threading.Lock] = {}
_locks_guard = threading.Lock()


class GenerationBusy(RuntimeError):
    """A generation run for the same company-year is already in progress."""


class GenerationFailed(RuntimeError):
    def __init__(self, message: str, *, exit_code: int | None, output_tail: list[str]):
        super().__init__(message)
        self.exit_code = exit_code
        self.output_tail = output_tail


def _lock_for(key: tuple[str, str]) -> threading.Lock:
    with _locks_guard:
        return _locks.setdefault(key, threading.Lock())


def generate(company: str | None, period: str | None) -> dict[str, Any]:
    """Generate (or, for the SYS reference, retrieve) a report and return its summary.

    Raises ``mid2_web.BundleRequestError`` for an invalid or ineligible request,
    ``GenerationBusy`` if the same company-year is already running, and
    ``GenerationFailed`` if the pipeline exits non-zero.
    """
    ticker, period_u = mid2_web.normalise_request(company, period)
    if mid2_web.is_legacy(ticker, period_u):
        return {
            "company": ticker,
            "period": period_u,
            "generated": False,
            "legacy_reference": True,
            "message": "SYS FY2025 is the curated reference report, retrieved from disk "
                       "(not regenerated).",
        }
    entry = mid2_web.registry_entry(ticker, period_u)
    if entry is None:
        raise mid2_web.BundleRequestError(f"{ticker} {period_u} is not in the eligibility registry")
    if not entry.get("eligible"):
        raise mid2_web.BundleRequestError(
            f"{ticker} {period_u} is unsupported (Tier {entry.get('tier')}): "
            + "; ".join(entry.get("reasons") or [])
        )

    lock = _lock_for((ticker, period_u))
    if not lock.acquire(blocking=False):
        raise GenerationBusy(f"A report for {ticker} {period_u} is already being generated")
    try:
        started = time.monotonic()
        proc = subprocess.run(
            [sys.executable, str(PIPELINE), "--company", ticker, "--period", period_u],
            cwd=str(mid2_web.FFI),
            env=dict(os.environ, PYTHONIOENCODING="utf-8"),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TIMEOUT_SECONDS,
        )
        elapsed = round(time.monotonic() - started, 1)
    finally:
        lock.release()

    tail = (proc.stdout + "\n" + proc.stderr).strip().splitlines()[-8:]
    if proc.returncode == EXIT_INELIGIBLE:
        raise mid2_web.BundleRequestError(
            "; ".join(tail[-1:]) or f"{ticker} {period_u} was refused by the pipeline"
        )
    if proc.returncode != 0:
        raise GenerationFailed(
            f"Pipeline failed for {ticker} {period_u} (exit {proc.returncode})",
            exit_code=proc.returncode,
            output_tail=tail,
        )
    return {
        "company": ticker,
        "period": period_u,
        "generated": True,
        "legacy_reference": False,
        "tier": entry.get("tier"),
        "elapsed_seconds": elapsed,
        "files": [Path(p).name for p in mid2_web.bundle_paths(ticker, period_u).values()
                  if Path(p).exists()],
    }
