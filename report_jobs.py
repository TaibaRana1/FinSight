"""Background Mid-2 report generation for one company-year (used by /api/reports/*).

A request creates a job and returns its id at once; a worker thread runs the unchanged
pipeline (``pipeline_mid2.py --company T --period P``) as a separate process. The process
boundary means a run never leaves an active RunContext, module cache or partial state in
the web server.

Job lifecycle: ``pending`` -> ``running`` -> ``completed`` | ``failed``.

* Progress is taken from the pipeline's own stage markers (``[1/6]``, ``[2/6]``,
  ``[3-6/6]``) as it prints them; nothing is simulated.
* A job is ``completed`` only after the pipeline exited 0, rewrote the run manifest during
  this job, every output named in the manifest exists with the recorded SHA-256, and the UI
  bundle loads.
* Before a run the company-year folder is copied to the job's backup. If the run fails (or
  the server stops mid-run) the folder is put back as it was: files the run changed are
  restored and files it created are removed. Nothing that existed before the run is lost.
* One job per (ticker, period) at a time, also across server processes: each job holds an
  operating-system file lock for its company-year, which the OS releases if the process
  dies. Different company-years run in parallel because their outputs live in separate
  folders (``data/companies/<TICKER>/<PERIOD>/``).
* Job records are JSON files written atomically under ``instance/report_jobs/`` (or
  ``$FINSIGHT_REPORT_JOBS_DIR``), so status survives a restart. On start-up, jobs left
  ``pending`` or ``running`` by a process that no longer holds their lock are marked
  ``failed`` and rolled back; jobs of a live process are left alone. Records that are not
  valid job records are skipped (listed in ``JobManager.invalid_records``), never fatal.
* A rollback blocked by the OS (e.g. a locked file) is retried with a short back-off. If it
  still fails, the job is flagged ``rollback_pending``: the rollback is retried on start-up
  and before any new job for that company-year, and new jobs are refused until it succeeds
  (a half-restored folder is never used as the next run's backup).

SYS FY2025 is the curated reference bundle and is never regenerated from the web UI.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import mid2_web

PIPELINE = mid2_web.FFI / "pipeline_mid2.py"
TIMEOUT_SECONDS = 900
EXIT_INELIGIBLE = 3
DEFAULT_JOBS_DIR = Path(__file__).resolve().parent / "instance" / "report_jobs"
MAX_WORKERS = 2

PENDING, RUNNING, COMPLETED, FAILED = "pending", "running", "completed", "failed"
ACTIVE_STATES = (PENDING, RUNNING)
TOTAL_STEPS = 6
_JOB_ID = re.compile(r"^[0-9a-f]{32}$")

# Pipeline stage markers -> (step, label). Steps 1 and 5-6 are the job's own.
_STAGE_MARKERS = (
    ("[1/6]", 2, "Stage B curated input and reference store"),
    ("[2/6]", 3, "Data processing (clean, validate, metrics)"),
    ("[3-6/6]", 4, "Report generation, claim extraction and verification"),
)


class GenerationBusy(RuntimeError):
    """A generation run for the same company-year is already in progress."""

    def __init__(self, message: str, job: dict[str, Any] | None = None):
        super().__init__(message)
        self.job = job


class RollbackPending(GenerationBusy):
    """A previous failed job's outputs could not be restored yet; no new run until they are."""


class GenerationFailed(RuntimeError):
    def __init__(self, message: str, *, exit_code: int | None, output_tail: list[str],
                 job: dict[str, Any] | None = None):
        super().__init__(message)
        self.exit_code = exit_code
        self.output_tail = output_tail
        self.job = job


class GenerationTimeout(GenerationFailed):
    """The pipeline ran longer than the timeout and was stopped."""


class OutputValidationError(RuntimeError):
    """The pipeline exited 0 but its saved outputs are missing or inconsistent."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --------------------------------------------------------------------------- defaults
def default_command(ticker: str, period: str, *, use_llm: bool = False) -> list[str]:
    cmd = [sys.executable, str(PIPELINE), "--company", ticker, "--period", period]
    if use_llm:
        cmd.append("--use-llm")
    return cmd


def default_company_dir(ticker: str, period: str) -> Path:
    return mid2_web.COMPANIES / ticker / period


def _manifest_stamp(company_dir: Path) -> str | None:
    try:
        return json.loads((company_dir / "run_manifest.json").read_text(encoding="utf-8"))["generated_at"]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def default_validator(ticker: str, period: str, company_dir: Path, stamp_before: str | None) -> list[str]:
    """Check that this run's outputs were saved. Returns the output file names."""
    manifest_path = company_dir / "run_manifest.json"
    if not manifest_path.is_file():
        raise OutputValidationError("run_manifest.json was not written")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("generated_at") in (None, stamp_before):
        raise OutputValidationError("run_manifest.json was not rewritten by this run")
    outputs = manifest.get("outputs") or {}
    if not outputs:
        raise OutputValidationError("run_manifest.json lists no outputs")
    names = []
    for key, out in outputs.items():
        path = mid2_web.FFI / out["path"]
        if not path.is_file():
            raise OutputValidationError(f"output {key} is missing: {out['path']}")
        if company_dir.resolve() not in path.resolve().parents:
            raise OutputValidationError(f"output {key} is outside {ticker} {period}: {out['path']}")
        if _sha256(path) != out.get("sha256"):
            raise OutputValidationError(f"output {key} does not match the manifest hash")
        names.append(path.name)
    mid2_web.load_bundle(ticker, period)  # entity / period / integrity checks used by the UI
    return sorted(names)


# --------------------------------------------------------------------------- job store
class JobStore:
    """One JSON file per job; writes are atomic (temp file + os.replace)."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def path(self, job_id: str) -> Path:
        return self.root / f"{job_id}.json"

    def backup_dir(self, job_id: str) -> Path:
        return self.root / "backups" / job_id

    def save(self, job: dict[str, Any]) -> None:
        target = self.path(job["job_id"])
        tmp = target.with_suffix(f".{uuid.uuid4().hex}.tmp")
        tmp.write_text(json.dumps(job, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, target)

    @staticmethod
    def _valid(job: Any, job_id: str) -> bool:
        return (isinstance(job, dict)
                and job.get("job_id") == job_id
                and all(isinstance(job.get(k), str) and job.get(k) for k in ("company", "period"))
                and job.get("state") in (PENDING, RUNNING, COMPLETED, FAILED))

    def load(self, job_id: str) -> dict[str, Any] | None:
        """The job record, or None if it is missing, unreadable or not a valid job record."""
        try:
            job = json.loads(self.path(job_id).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return job if self._valid(job, job_id) else None

    def all(self) -> tuple[list[dict[str, Any]], list[str]]:
        """(valid job records, names of files that are not valid job records)."""
        jobs, invalid = [], []
        for p in sorted(self.root.glob("*.json")):
            job = self.load(p.stem)
            if job is None:
                invalid.append(p.name)
            else:
                jobs.append(job)
        return jobs, invalid


# --------------------------------------------------------------------------- backup / rollback
_BACKUP_MARKER = "backup_complete.json"


def _snapshot(company_dir: Path, backup: Path) -> bool:
    """Copy the company-year folder. Returns whether it existed.

    The marker file is written last: a rollback is only ever attempted from a backup that
    was copied completely, so a failed or interrupted copy can never cause files to be removed.
    """
    if backup.exists():
        shutil.rmtree(backup)
    backup.mkdir(parents=True)
    existed = company_dir.exists()
    if existed:
        shutil.copytree(company_dir, backup / "files")
    (backup / _BACKUP_MARKER).write_text(json.dumps({"existed": existed}) + "\n", encoding="utf-8")
    return existed


def _backup_state(backup: Path) -> bool | None:
    """``existed`` flag of a complete backup, or None if the backup is incomplete/missing."""
    try:
        return bool(json.loads((backup / _BACKUP_MARKER).read_text(encoding="utf-8"))["existed"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _rollback(company_dir: Path, backup: Path, existed: bool) -> None:
    """Put the folder back exactly as it was before the run."""
    saved = backup / "files"
    before = {p.relative_to(saved) for p in saved.rglob("*") if p.is_file()} if existed else set()
    if company_dir.exists():
        for path in sorted(company_dir.rglob("*"), reverse=True):
            rel = path.relative_to(company_dir)
            if path.is_file() and rel not in before:
                path.unlink()  # created by the failed run
            elif path.is_dir() and not any(path.iterdir()) and not (saved / rel).is_dir():
                path.rmdir()
    for rel in before:
        src, dst = saved / rel, company_dir / rel
        if not dst.is_file() or _sha256(dst) != _sha256(src):
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    if not existed and company_dir.exists() and not any(company_dir.iterdir()):
        company_dir.rmdir()


# --------------------------------------------------------------------------- cross-process locks
if os.name == "nt":
    import msvcrt

    def _lock_fd(fd: int) -> None:
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)

    def _unlock_fd(fd: int) -> None:
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _lock_fd(fd: int) -> None:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _unlock_fd(fd: int) -> None:
        fcntl.flock(fd, fcntl.LOCK_UN)


class KeyLocks:
    """One OS file lock per company-year, held for a job's whole life.

    The OS releases the lock when the holding process exits or is killed, so a lock that
    can be taken means no live process (or other manager) owns a job for that company-year.
    Lock files are never deleted, which avoids unlink races between processes.
    """

    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def try_acquire(self, ticker: str, period: str) -> int | None:
        fd = os.open(self.root / f"{ticker}_{period}.lock", os.O_RDWR | os.O_CREAT, 0o644)
        try:
            _lock_fd(fd)
        except OSError:
            os.close(fd)
            return None
        return fd

    @staticmethod
    def release(fd: int) -> None:
        try:
            _unlock_fd(fd)
        except OSError:
            pass
        finally:
            os.close(fd)


# --------------------------------------------------------------------------- manager
class JobManager:
    def __init__(
        self,
        jobs_dir: Path | str,
        *,
        max_workers: int = MAX_WORKERS,
        command: Callable[..., list[str]] = default_command,
        company_dir: Callable[[str, str], Path] = default_company_dir,
        validator: Callable[[str, str, Path, str | None], list[str]] = default_validator,
        cwd: Path = mid2_web.FFI,
        timeout: float = TIMEOUT_SECONDS,
        rollback_retry_delays: tuple[float, ...] = (0.2, 0.5, 1.0, 2.0),
    ):
        self.store = JobStore(Path(jobs_dir))
        self.locks = KeyLocks(self.store.root / "locks")
        self._held: dict[str, int] = {}
        self._retry_delays = rollback_retry_delays
        self.invalid_records: list[str] = []
        self.recovery_errors: list[str] = []
        self._command, self._company_dir, self._validator = command, company_dir, validator
        self._cwd, self._timeout = cwd, timeout
        self._lock = threading.Lock()
        self._active: dict[tuple[str, str], str] = {}
        self._jobs: dict[str, dict[str, Any]] = {}
        self._done: dict[str, threading.Event] = {}
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="report-job")
        self.recovered = self._recover()

    # ---- public API
    def submit(
        self,
        company: str | None,
        period: str | None,
        *,
        use_llm: bool = False,
    ) -> dict[str, Any]:
        """Validate the request and queue a job. Returns the job record immediately.

        Raises ``mid2_web.BundleRequestError`` for an invalid or ineligible company-year and
        ``GenerationBusy`` if the same company-year already has a pending or running job.
        """
        ticker, period_u = mid2_web.normalise_request(company, period)
        if mid2_web.is_legacy(ticker, period_u):
            job = self._new_job(ticker, period_u, tier=None, use_llm=use_llm)
            job.update(state=COMPLETED, finished_at=_now(),
                       progress=self._progress(TOTAL_STEPS, "Reference report (not regenerated)"),
                       result={"company": ticker, "period": period_u, "generated": False,
                               "legacy_reference": True,
                               "message": "SYS FY2025 is the curated reference report, retrieved "
                                          "from disk (not regenerated)."})
            self._publish(job, done=True)
            return dict(job)
        entry = mid2_web.registry_entry(ticker, period_u)
        if entry is None:
            raise mid2_web.BundleRequestError(f"{ticker} {period_u} is not in the eligibility registry")
        if not entry.get("eligible"):
            raise mid2_web.BundleRequestError(
                f"{ticker} {period_u} is unsupported (Tier {entry.get('tier')}): "
                + "; ".join(entry.get("reasons") or [])
            )
        with self._lock:
            active_id = self._active.get((ticker, period_u))
            if active_id:
                raise GenerationBusy(f"A report for {ticker} {period_u} is already being generated",
                                     job=dict(self._jobs[active_id]))
            fd = self.locks.try_acquire(ticker, period_u)
            if fd is None:  # another process (or manager) owns a job for this company-year
                raise GenerationBusy(
                    f"A report for {ticker} {period_u} is already being generated by another "
                    "server process", job=self._latest_record(ticker, period_u, ACTIVE_STATES))
            try:
                # We hold the lock, so any active record for this key belongs to a process that
                # has gone: recover it (and retry pending rollbacks) before the new run.
                for record in self._records_for(ticker, period_u):
                    if record["state"] in ACTIVE_STATES or record.get("rollback_pending"):
                        self._recover_record(record)
                stuck = self._latest_record(ticker, period_u, None, rollback_pending=True)
                if stuck:
                    raise RollbackPending(
                        f"The outputs of an earlier failed run for {ticker} {period_u} could not "
                        "be restored yet (a file is locked). No new run until they are; "
                        "try again shortly.", job=stuck)
                job = self._new_job(ticker, period_u, tier=entry.get("tier"), use_llm=use_llm)
                self._active[(ticker, period_u)] = job["job_id"]
                self._jobs[job["job_id"]] = job
                self._done[job["job_id"]] = threading.Event()
                self._held[job["job_id"]] = fd
                self.store.save(job)
            except BaseException:
                if fd not in self._held.values():
                    KeyLocks.release(fd)
                raise
        self._executor.submit(self._run, job["job_id"])
        return dict(job)

    def get(self, job_id: str) -> dict[str, Any] | None:
        if not isinstance(job_id, str) or not _JOB_ID.match(job_id):
            return None
        with self._lock:
            job = self._jobs.get(job_id)
            if job is not None:
                return dict(job)
        return self.store.load(job_id)

    def wait(self, job_id: str, timeout: float | None = None) -> dict[str, Any] | None:
        event = self._done.get(job_id)
        if event is not None:
            event.wait(timeout)
        return self.get(job_id)

    def shutdown(self, wait: bool = True) -> None:
        self._executor.shutdown(wait=wait)

    # ---- internals
    def _new_job(self, ticker: str, period: str, *, tier, use_llm: bool = False) -> dict[str, Any]:
        return {
            "job_id": uuid.uuid4().hex,
            "company": ticker,
            "period": period,
            "tier": tier,
            "use_llm": bool(use_llm),
            "state": PENDING,
            "created_at": _now(),
            "started_at": None,
            "finished_at": None,
            "progress": self._progress(0, "Queued"),
            "result": None,
            "error": None,
            "exit_code": None,
            "output_tail": [],
            "outputs_restored": None,
            "rollback_pending": False,
        }

    @staticmethod
    def _progress(step: int, label: str) -> dict[str, Any]:
        return {"step": step, "total": TOTAL_STEPS, "label": label}

    def _publish(self, job: dict[str, Any], *, done: bool = False) -> None:
        with self._lock:
            self._jobs[job["job_id"]] = job
            self.store.save(job)
            if done:
                key = (job["company"], job["period"])
                if self._active.get(key) == job["job_id"]:
                    del self._active[key]
                fd = self._held.pop(job["job_id"], None)
                if fd is not None:
                    KeyLocks.release(fd)
                self._done.setdefault(job["job_id"], threading.Event()).set()

    def _update(self, job_id: str, **changes) -> dict[str, Any]:
        with self._lock:
            job = dict(self._jobs[job_id])
        job.update(changes)
        self._publish(job, done=job["state"] in (COMPLETED, FAILED))
        return job

    def _run(self, job_id: str) -> None:
        with self._lock:
            job = dict(self._jobs[job_id])
        ticker, period = job["company"], job["period"]
        company_dir = self._company_dir(ticker, period)
        backup = self.store.backup_dir(job_id)
        started = time.monotonic()
        lines: list[str] = []
        exit_code: int | None = None
        try:
            self._update(job_id, state=RUNNING, started_at=_now(),
                         progress=self._progress(1, "Backing up existing outputs"))
            _snapshot(company_dir, backup)
            stamp_before = _manifest_stamp(company_dir)
            exit_code, timed_out = self._run_pipeline(job_id, ticker, period, lines)
            tail = [l for l in lines if l.strip()][-8:]
            if timed_out:
                raise GenerationTimeout(f"Report generation timed out for {ticker} {period} "
                                        f"after {self._timeout:.0f}s", exit_code=exit_code, output_tail=tail)
            if exit_code == EXIT_INELIGIBLE:
                raise GenerationFailed("; ".join(tail[-1:]) or f"{ticker} {period} was refused by the pipeline",
                                       exit_code=exit_code, output_tail=tail)
            if exit_code != 0:
                raise GenerationFailed(f"Pipeline failed for {ticker} {period} (exit {exit_code})",
                                       exit_code=exit_code, output_tail=tail)
            self._update(job_id, progress=self._progress(5, "Validating saved outputs"))
            files = self._validator(ticker, period, company_dir, stamp_before)
        except Exception as error:  # noqa: BLE001 - every failure must roll back and be recorded
            restored = self._safe_rollback(company_dir, backup)
            kind = ("timeout" if isinstance(error, GenerationTimeout)
                    else "pipeline" if isinstance(error, GenerationFailed)
                    else "validation" if isinstance(error, OutputValidationError)
                    else "internal")
            message = str(error) if kind != "validation" else f"Saved outputs failed validation: {error}"
            self._update(job_id, state=FAILED, finished_at=_now(), error=message, error_kind=kind,
                         exit_code=exit_code,
                         output_tail=getattr(error, "output_tail", None) or [l for l in lines if l.strip()][-8:],
                         outputs_restored=restored, rollback_pending=restored is False,
                         progress=dict(self._jobs[job_id]["progress"], label="Failed"))
            return
        shutil.rmtree(backup, ignore_errors=True)
        self._update(job_id, state=COMPLETED, finished_at=_now(), exit_code=0,
                     progress=self._progress(TOTAL_STEPS, "Completed"),
                     result={"company": ticker, "period": period, "generated": True,
                             "legacy_reference": False, "tier": job.get("tier"),
                             "elapsed_seconds": round(time.monotonic() - started, 1),
                             "generated_at": _manifest_stamp(company_dir), "files": files})

    def _run_pipeline(self, job_id: str, ticker: str, period: str, lines: list[str]) -> tuple[int, bool]:
        use_llm = bool((self._jobs.get(job_id) or {}).get("use_llm"))
        try:
            cmd = self._command(ticker, period, use_llm=use_llm)
        except TypeError:
            # Test doubles may still use the old (ticker, period) signature.
            cmd = list(self._command(ticker, period))
            if use_llm and "--use-llm" not in cmd:
                cmd.append("--use-llm")
        proc = subprocess.Popen(
            cmd,
            cwd=str(self._cwd),
            env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1"),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        timed_out = threading.Event()

        def _kill():
            timed_out.set()
            proc.kill()

        timer = threading.Timer(self._timeout, _kill)
        timer.daemon = True
        timer.start()
        try:
            for raw in proc.stdout:
                line = raw.rstrip("\n")
                lines.append(line)
                for marker, step, label in _STAGE_MARKERS:
                    if line.lstrip().startswith(marker):
                        self._update(job_id, progress=self._progress(step, label))
            proc.wait()
        finally:
            timer.cancel()
        return proc.returncode, timed_out.is_set()

    def _safe_rollback(self, company_dir: Path, backup: Path) -> bool | None:
        """Roll back from a complete backup. None: no complete backup, so nothing was touched
        (the pipeline only starts after the backup is complete). False: rollback error; the
        backup is kept for manual recovery."""
        existed = _backup_state(backup)
        if existed is None:
            shutil.rmtree(backup, ignore_errors=True)
            return None
        for delay in (0.0, *self._retry_delays):
            time.sleep(delay)  # back-off between attempts (e.g. a file briefly locked by a reader)
            try:
                _rollback(company_dir, backup, existed)
            except OSError:
                continue
            except Exception:  # noqa: BLE001 - not transient: keep the backup, report failure
                return False
            shutil.rmtree(backup, ignore_errors=True)
            return True
        return False  # the backup is kept; the rollback is retried later

    def _records_for(self, ticker: str, period: str) -> list[dict[str, Any]]:
        jobs, _ = self.store.all()
        return [j for j in jobs if (j["company"], j["period"]) == (ticker, period)]

    def _latest_record(self, ticker: str, period: str, states, *, rollback_pending: bool = False):
        matches = [j for j in self._records_for(ticker, period)
                   if (states is None or j["state"] in states)
                   and (not rollback_pending or j.get("rollback_pending"))]
        return max(matches, key=lambda j: j.get("created_at") or "", default=None)

    def _recover_record(self, job: dict[str, Any]) -> None:
        """Fail an orphaned job and/or retry its rollback. The caller holds the key's lock."""
        backup = self.store.backup_dir(job["job_id"])
        restored = self._safe_rollback(self._company_dir(job["company"], job["period"]), backup)
        if job["state"] in ACTIVE_STATES:
            if restored:
                error = ("Interrupted: the server stopped before this job finished. "
                         "Outputs were restored to their state before the job.")
            elif restored is False:
                error = ("Interrupted: the server stopped before this job finished, and its outputs "
                         "could not be restored yet; the backup was kept and the restore will be "
                         "retried.")
            else:
                error = ("Interrupted: the server stopped before the pipeline started; outputs "
                         "were not changed.")
            job.update(state=FAILED, finished_at=_now(), error_kind="interrupted", error=error,
                       outputs_restored=restored,
                       progress=dict(job.get("progress") or self._progress(0, ""), label="Failed"))
        elif restored:
            job.update(outputs_restored=True,
                       error=(job.get("error") or "") + " The outputs were restored later.")
        job["rollback_pending"] = restored is False
        self.store.save(job)

    def _recover(self) -> list[str]:
        """Fail jobs left pending/running by a process that has gone, and roll them back.

        A job whose company-year lock is still held belongs to a live process (or another
        manager) and is left alone. Each record is recovered on its own, so one bad record
        never stops start-up.
        """
        jobs, self.invalid_records = self.store.all()
        recovered = []
        for job in jobs:
            if job["state"] not in ACTIVE_STATES and not job.get("rollback_pending"):
                continue
            fd = self.locks.try_acquire(job["company"], job["period"])
            if fd is None:
                continue  # its owner is alive
            try:
                was_active = job["state"] in ACTIVE_STATES
                self._recover_record(job)
                if was_active:
                    recovered.append(job["job_id"])
            except Exception as error:  # noqa: BLE001 - keep starting up; report the record
                self.recovery_errors.append(f"{job['job_id']}: {error}")
            finally:
                KeyLocks.release(fd)
        return recovered


# --------------------------------------------------------------------------- module-level API
_manager: JobManager | None = None
_manager_guard = threading.Lock()


def get_manager() -> JobManager:
    global _manager
    with _manager_guard:
        if _manager is None:
            _manager = JobManager(os.environ.get("FINSIGHT_REPORT_JOBS_DIR") or DEFAULT_JOBS_DIR)
        return _manager


def set_manager(manager: JobManager | None) -> JobManager | None:
    """Swap the process-wide manager (tests). Returns the previous one."""
    global _manager
    with _manager_guard:
        previous, _manager = _manager, manager
        return previous


def submit(
    company: str | None,
    period: str | None,
    *,
    use_llm: bool = False,
) -> dict[str, Any]:
    return get_manager().submit(company, period, use_llm=use_llm)


def get(job_id: str) -> dict[str, Any] | None:
    return get_manager().get(job_id)


def generate(
    company: str | None,
    period: str | None,
    *,
    use_llm: bool = False,
) -> dict[str, Any]:
    """Synchronous wrapper kept for ``POST /api/reports/generate``: submit a job and wait.

    Raises ``mid2_web.BundleRequestError`` for an invalid or ineligible request,
    ``GenerationBusy`` if the same company-year is already running, ``GenerationTimeout`` if
    the run exceeded the timeout and ``GenerationFailed`` if it failed (outputs rolled back).
    """
    manager = get_manager()
    job = manager.submit(company, period, use_llm=use_llm)
    job = manager.wait(job["job_id"]) or job
    if job["state"] == COMPLETED:
        return dict(job["result"], job_id=job["job_id"])
    cls = GenerationTimeout if job.get("error_kind") == "timeout" else GenerationFailed
    raise cls(job.get("error") or "Report generation failed", exit_code=job.get("exit_code"),
              output_tail=job.get("output_tail") or [], job=job)
