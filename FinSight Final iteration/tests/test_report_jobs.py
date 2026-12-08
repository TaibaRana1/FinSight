"""Background report-generation jobs (report_jobs.JobManager and /api/reports/jobs).

Most tests run a small stand-in pipeline script as a real subprocess that writes into
temporary company folders, so the worker, progress, validation, rollback, concurrency and
restart paths are exercised without touching the generated company outputs. One test runs
the real pipeline end to end for GATM FY2025 (the company the existing live-generation test
already regenerates).
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path
from unittest import mock

FFI = Path(__file__).resolve().parents[1]
REPO = FFI.parent
for extra in (FFI, FFI / "data_ingestion", FFI / "initial_verification", FFI / "data_processing", REPO):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import mid2_web  # noqa: E402
import report_jobs  # noqa: E402

COMPANIES = FFI / "data" / "companies"
REGISTRY = json.loads((COMPANIES / "eligibility_registry.json").read_text(encoding="utf-8"))
TIER4 = next(e for e in REGISTRY["entries"] if e["tier"] == 4)

# Stand-in pipeline: prints the real stage markers, writes outputs and a manifest (last),
# and can fail, hang or wait for another job, controlled by a mode file per company.
FAKE_PIPELINE = textwrap.dedent('''
    import argparse, hashlib, json, sys, time
    from datetime import datetime, timezone
    from pathlib import Path

    ap = argparse.ArgumentParser()
    ap.add_argument("--company"); ap.add_argument("--period"); ap.add_argument("--root")
    a = ap.parse_args()
    root = Path(a.root)
    out = root / "companies" / a.company / a.period
    mode = json.loads((root / "modes" / f"{a.company}.json").read_text())
    def wait_for(path, limit):
        end = time.monotonic() + limit
        while not path.exists():
            if time.monotonic() > end:
                return False
            time.sleep(0.05)
        return True
    print(f"=== stand-in pipeline {a.company} {a.period} ===")
    print("\\n[1/6] Stage B curated input + reference store")
    (root / "started").mkdir(exist_ok=True)
    (root / "started" / a.company).write_text("1")
    if mode.get("wait_for"):
        if not wait_for(root / "started" / mode["wait_for"], 30):
            print("the other job never started", file=sys.stderr); sys.exit(1)
    if mode.get("hold"):
        wait_for(root / "release" / a.company, 60)
    out.mkdir(parents=True, exist_ok=True)
    print("\\n[2/6] Data processing (clean -> validate -> metrics)")
    (out / f"{a.company}_{a.period}_report.json").write_text(json.dumps({"entity": a.company, "run": mode.get("tag")}))
    (out / f"{a.company}_{a.period}_partial_{mode.get('tag')}.json").write_text("{}")
    print("\\n[3-6/6] Report generation -> claims -> verification")
    if mode.get("fail"):
        print("PIPELINE FAILED: simulated stage failure", file=sys.stderr); sys.exit(1)
    outputs = {}
    for p in sorted(out.glob(f"{a.company}_{a.period}_report.json")):
        outputs[p.stem] = {"path": p.name, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
    if not mode.get("skip_manifest"):
        (out / "run_manifest.json").write_text(json.dumps(
            {"generated_at": datetime.now(timezone.utc).isoformat() + mode.get("tag", ""), "outputs": outputs}))
    print("Summary -> done")
''')


def _tree(root: Path) -> dict[str, str]:
    if not root.exists():
        return {}
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


class _Sandbox:
    """Temp root with a stand-in pipeline and a JobManager wired to it."""

    def __init__(self, timeout: float = 120.0, max_workers: int = 2):
        self.root = Path(tempfile.mkdtemp(prefix="finsight_jobs_"))
        self.script = self.root / "fake_pipeline.py"
        self.script.write_text(FAKE_PIPELINE, encoding="utf-8")
        (self.root / "modes").mkdir()
        (self.root / "release").mkdir()
        self.jobs_dir = self.root / "jobs"
        self.manager = self.make_manager(timeout=timeout, max_workers=max_workers)

    def make_manager(self, **kw) -> report_jobs.JobManager:
        return report_jobs.JobManager(
            self.jobs_dir,
            command=lambda t, p: [sys.executable, str(self.script), "--company", t, "--period", p,
                                  "--root", str(self.root)],
            company_dir=self.company_dir,
            validator=self.validate,
            cwd=self.root,
            **{"rollback_retry_delays": (0.01, 0.02), **kw},
        )

    def company_dir(self, ticker: str, period: str) -> Path:
        return self.root / "companies" / ticker / period

    def validate(self, ticker, period, company_dir, stamp_before):
        manifest = json.loads((company_dir / "run_manifest.json").read_text())
        if manifest["generated_at"] == stamp_before:
            raise report_jobs.OutputValidationError("manifest not rewritten")
        for key, out in manifest["outputs"].items():
            path = company_dir / out["path"]
            if hashlib.sha256(path.read_bytes()).hexdigest() != out["sha256"]:
                raise report_jobs.OutputValidationError(f"{key} hash mismatch")
        return sorted(o["path"] for o in manifest["outputs"].values())

    def mode(self, ticker: str, **mode) -> None:
        (self.root / "modes" / f"{ticker}.json").write_text(json.dumps(mode))

    def release(self, ticker: str) -> None:
        (self.root / "release" / ticker).write_text("1")

    def seed(self, ticker: str, period: str) -> Path:
        """An existing saved report the next run must not corrupt."""
        d = self.company_dir(ticker, period)
        (d / "refined").mkdir(parents=True)
        (d / f"{ticker}_{period}_report.json").write_text(json.dumps({"entity": ticker, "run": "old"}))
        (d / "run_manifest.json").write_text(json.dumps({"generated_at": "old", "outputs": {}}))
        (d / "refined" / "attempt0_old.json").write_text("historical")
        return d

    def close(self) -> None:
        self.manager.shutdown()
        shutil.rmtree(self.root, ignore_errors=True)


class JobManagerTests(unittest.TestCase):
    def setUp(self):
        self.sb = _Sandbox()

    def tearDown(self):
        self.sb.close()

    def test_successful_generation_reports_real_stages_and_persists(self):
        self.sb.mode("NML", tag="new")
        job = self.sb.manager.submit("nml", "fy2025")
        self.assertEqual((job["company"], job["period"]), ("NML", "FY2025"))
        self.assertIn(job["state"], ("pending", "running"))
        self.assertRegex(job["job_id"], r"^[0-9a-f]{32}$")
        done = self.sb.manager.wait(job["job_id"], 60)
        self.assertEqual(done["state"], "completed", done.get("error"))
        self.assertEqual(done["progress"], {"step": 6, "total": 6, "label": "Completed"})
        self.assertTrue(done["result"]["generated"])
        self.assertEqual(done["result"]["files"], ["NML_FY2025_report.json"])
        self.assertIsNotNone(done["started_at"])
        self.assertIsNotNone(done["finished_at"])
        out = self.sb.company_dir("NML", "FY2025")
        self.assertEqual(json.loads((out / "NML_FY2025_report.json").read_text())["run"], "new")
        on_disk = json.loads((self.sb.jobs_dir / f"{job['job_id']}.json").read_text())
        self.assertEqual(on_disk["state"], "completed")
        self.assertFalse(self.sb.jobs_dir.joinpath("backups", job["job_id"]).exists())

    def test_progress_comes_from_pipeline_stage_markers(self):
        self.sb.mode("NML", tag="new", hold=True)
        job = self.sb.manager.submit("NML", "FY2025")
        deadline = time.monotonic() + 30
        seen = None
        while time.monotonic() < deadline:
            seen = self.sb.manager.get(job["job_id"])
            if seen["progress"]["step"] == 2:
                break
            time.sleep(0.05)
        self.assertEqual(seen["state"], "running")
        self.assertEqual(seen["progress"]["label"], "Stage B curated input and reference store")
        self.sb.release("NML")
        self.assertEqual(self.sb.manager.wait(job["job_id"], 60)["state"], "completed")

    def test_failed_generation_restores_existing_report(self):
        out = self.sb.seed("NML", "FY2025")
        before = _tree(out)
        self.sb.mode("NML", tag="broken", fail=True)
        job = self.sb.manager.wait(self.sb.manager.submit("NML", "FY2025")["job_id"], 60)
        self.assertEqual(job["state"], "failed")
        self.assertEqual(job["error_kind"], "pipeline")
        self.assertIn("exit 1", job["error"])
        self.assertTrue(any("simulated stage failure" in line for line in job["output_tail"]))
        self.assertTrue(job["outputs_restored"])
        self.assertIsNone(job["result"])
        self.assertEqual(_tree(out), before, "failed run must leave the saved report byte-identical")

    def test_failed_first_generation_leaves_no_partial_folder(self):
        self.sb.mode("NML", tag="broken", fail=True)
        job = self.sb.manager.wait(self.sb.manager.submit("NML", "FY2025")["job_id"], 60)
        self.assertEqual(job["state"], "failed")
        self.assertFalse(self.sb.company_dir("NML", "FY2025").exists())

    def test_exit_zero_without_saved_outputs_is_not_completed(self):
        out = self.sb.seed("NML", "FY2025")
        before = _tree(out)
        self.sb.mode("NML", tag="nomanifest", skip_manifest=True)
        job = self.sb.manager.wait(self.sb.manager.submit("NML", "FY2025")["job_id"], 60)
        self.assertEqual(job["state"], "failed")
        self.assertEqual(job["error_kind"], "validation")
        self.assertIn("manifest not rewritten", job["error"])
        self.assertEqual(_tree(out), before)

    def test_timeout_stops_the_run_and_restores(self):
        sb = _Sandbox(timeout=1.5)
        try:
            out = sb.seed("NML", "FY2025")
            before = _tree(out)
            sb.mode("NML", tag="slow", hold=True)  # never released
            job = sb.manager.wait(sb.manager.submit("NML", "FY2025")["job_id"], 60)
            self.assertEqual(job["state"], "failed")
            self.assertEqual(job["error_kind"], "timeout")
            self.assertIn("timed out", job["error"])
            self.assertEqual(_tree(out), before)
        finally:
            sb.close()

    def test_two_companies_generate_simultaneously_and_stay_isolated(self):
        # Each stand-in run waits until the other has started: if the jobs ran one after the
        # other, the first would give up and fail.
        nml_old = _tree(self.sb.seed("NML", "FY2025"))
        self.sb.mode("NML", tag="nml", wait_for="KOHC")
        self.sb.mode("KOHC", tag="kohc", wait_for="NML")
        a = self.sb.manager.submit("NML", "FY2025")
        b = self.sb.manager.submit("KOHC", "FY2025")
        a = self.sb.manager.wait(a["job_id"], 60)
        b = self.sb.manager.wait(b["job_id"], 60)
        self.assertEqual((a["state"], b["state"]), ("completed", "completed"), (a.get("error"), b.get("error")))
        nml, kohc = self.sb.company_dir("NML", "FY2025"), self.sb.company_dir("KOHC", "FY2025")
        self.assertEqual(json.loads((nml / "NML_FY2025_report.json").read_text()),
                         {"entity": "NML", "run": "nml"})
        self.assertEqual(json.loads((kohc / "KOHC_FY2025_report.json").read_text()),
                         {"entity": "KOHC", "run": "kohc"})
        self.assertFalse(list(nml.glob("KOHC*")))
        self.assertFalse(list(kohc.glob("NML*")))
        self.assertTrue(any(k.endswith("attempt0_old.json") for k in _tree(nml)),
                        "historical files in the company folder are kept")
        self.assertNotEqual(_tree(nml), nml_old)

    def test_concurrent_failure_does_not_touch_other_company(self):
        self.sb.mode("NML", tag="nml", wait_for="KOHC")
        self.sb.mode("KOHC", tag="kohc", wait_for="NML", fail=True)
        a = self.sb.manager.submit("NML", "FY2025")
        b = self.sb.manager.submit("KOHC", "FY2025")
        a = self.sb.manager.wait(a["job_id"], 60)
        b = self.sb.manager.wait(b["job_id"], 60)
        self.assertEqual((a["state"], b["state"]), ("completed", "failed"))
        self.assertTrue((self.sb.company_dir("NML", "FY2025") / "NML_FY2025_report.json").exists())
        self.assertFalse(self.sb.company_dir("KOHC", "FY2025").exists())

    def test_same_company_year_is_refused_while_running(self):
        self.sb.mode("NML", tag="new", hold=True)
        first = self.sb.manager.submit("NML", "FY2025")
        with self.assertRaises(report_jobs.GenerationBusy) as ctx:
            self.sb.manager.submit("NML", "FY2025")
        self.assertEqual(ctx.exception.job["job_id"], first["job_id"])
        other_year = self.sb.manager.submit("NML", "FY2024")  # different year: allowed
        self.sb.release("NML")
        self.assertEqual(self.sb.manager.wait(first["job_id"], 60)["state"], "completed")
        self.assertEqual(self.sb.manager.wait(other_year["job_id"], 60)["state"], "completed")
        again = self.sb.manager.submit("NML", "FY2025")  # allowed once finished
        self.assertEqual(self.sb.manager.wait(again["job_id"], 60)["state"], "completed")

    def test_invalid_and_ineligible_requests_create_no_job(self):
        with self.assertRaises(mid2_web.BundleRequestError):
            self.sb.manager.submit(TIER4["ticker"], TIER4["period"])
        with self.assertRaises(mid2_web.BundleRequestError):
            self.sb.manager.submit("NML", "")
        self.assertEqual(list(self.sb.jobs_dir.glob("*.json")), [])

    def test_sys_reference_is_never_regenerated(self):
        job = self.sb.manager.submit("SYS", "FY2025")
        self.assertEqual(job["state"], "completed")
        self.assertFalse(job["result"]["generated"])
        self.assertTrue(job["result"]["legacy_reference"])
        self.assertFalse((self.sb.root / "started").exists(), "no pipeline process may run for SYS")

    def test_unknown_or_malformed_job_ids(self):
        self.assertIsNone(self.sb.manager.get("0" * 32))
        self.assertIsNone(self.sb.manager.get("../../etc/passwd"))
        self.assertIsNone(self.sb.manager.get("ABC"))


class RestartRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.sb = _Sandbox()

    def tearDown(self):
        self.sb.close()

    def _orphan(self, state: str, *, backup: bool, complete: bool = True) -> tuple[dict, Path]:
        out = self.sb.seed("NML", "FY2025")
        store = report_jobs.JobStore(self.sb.jobs_dir)
        job = self.sb.manager._new_job("NML", "FY2025", tier=1)
        job["state"] = state
        store.save(job)
        if backup:
            report_jobs._snapshot(out, store.backup_dir(job["job_id"]))
            if not complete:
                (store.backup_dir(job["job_id"]) / report_jobs._BACKUP_MARKER).unlink()
        return job, out

    def test_interrupted_running_job_is_failed_and_rolled_back(self):
        job, out = self._orphan("running", backup=True)
        before = _tree(out)
        (out / "NML_FY2025_report.json").write_text("half-written")  # the run died mid-way
        (out / "NML_FY2025_partial.json").write_text("{}")
        restarted = self.sb.make_manager()
        try:
            self.assertEqual(restarted.recovered, [job["job_id"]])
            rec = restarted.get(job["job_id"])
            self.assertEqual(rec["state"], "failed")
            self.assertEqual(rec["error_kind"], "interrupted")
            self.assertTrue(rec["outputs_restored"])
            self.assertEqual(_tree(out), before)
        finally:
            restarted.shutdown()

    def test_incomplete_backup_never_deletes_files(self):
        job, out = self._orphan("running", backup=True, complete=False)
        before = _tree(out)
        restarted = self.sb.make_manager()
        try:
            rec = restarted.get(job["job_id"])
            self.assertEqual(rec["state"], "failed")
            self.assertIsNone(rec["outputs_restored"])
            self.assertEqual(_tree(out), before)
        finally:
            restarted.shutdown()

    def test_pending_job_is_failed_and_finished_jobs_are_kept(self):
        job, out = self._orphan("pending", backup=False)
        before = _tree(out)
        done = self.sb.manager.submit("SYS", "FY2025")
        restarted = self.sb.make_manager()
        try:
            self.assertEqual(restarted.get(job["job_id"])["state"], "failed")
            self.assertEqual(restarted.get(done["job_id"])["state"], "completed")
            self.assertEqual(_tree(out), before)
        finally:
            restarted.shutdown()


class JobApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import app as flask_app
        cls.client = flask_app.app.test_client()

    def setUp(self):
        self.sb = _Sandbox()
        self.previous = report_jobs.set_manager(self.sb.manager)

    def tearDown(self):
        report_jobs.set_manager(self.previous)
        self.sb.close()

    def _status(self, job_id: str) -> dict:
        r = self.client.get(f"/api/reports/jobs/{job_id}")
        self.assertEqual(r.status_code, 200)
        return r.get_json()["job"]

    def test_create_returns_immediately_with_job_id_then_status_completes(self):
        self.sb.mode("NML", tag="new", hold=True)
        r = self.client.post("/api/reports/jobs", json={"company": "NML", "period": "FY2025"})
        self.assertEqual(r.status_code, 202)
        body = r.get_json()
        job_id = body["job"]["job_id"]
        self.assertEqual(body["status_url"], f"/api/reports/jobs/{job_id}")
        self.assertIn(self._status(job_id)["state"], ("pending", "running"))  # still held
        busy = self.client.post("/api/reports/jobs", json={"company": "NML", "period": "FY2025"})
        self.assertEqual(busy.status_code, 409)
        self.assertEqual(busy.get_json()["job"]["job_id"], job_id)
        self.sb.release("NML")
        self.sb.manager.wait(job_id, 60)
        job = self._status(job_id)
        self.assertEqual(job["state"], "completed")
        self.assertEqual(job["result"]["files"], ["NML_FY2025_report.json"])

    def test_failed_job_status_carries_error(self):
        self.sb.mode("NML", tag="broken", fail=True)
        job_id = self.client.post("/api/reports/jobs", json={"company": "NML", "period": "FY2025"}).get_json()["job"]["job_id"]
        self.sb.manager.wait(job_id, 60)
        job = self._status(job_id)
        self.assertEqual(job["state"], "failed")
        self.assertIn("Pipeline failed for NML FY2025", job["error"])
        self.assertTrue(job["output_tail"])

    def test_request_validation(self):
        self.assertEqual(self.client.post("/api/reports/jobs", json={"company": "NML"}).status_code, 400)
        self.assertEqual(self.client.post("/api/reports/jobs", data="x").status_code, 400)
        r = self.client.post("/api/reports/jobs", json={"company": TIER4["ticker"], "period": TIER4["period"]})
        self.assertEqual(r.status_code, 422)
        r = self.client.post("/api/reports/jobs", json={"company": "SYS", "period": "FY2025"})
        self.assertEqual(r.status_code, 202)
        self.assertEqual(r.get_json()["job"]["state"], "completed")
        self.assertFalse(r.get_json()["job"]["result"]["generated"])
        self.assertEqual(self.client.get("/api/reports/jobs/" + "0" * 32).status_code, 404)
        self.assertEqual(self.client.get("/api/reports/jobs/not-a-job").status_code, 404)

    def test_synchronous_generate_route_keeps_its_contract(self):
        self.sb.mode("NML", tag="broken", fail=True)
        r = self.client.post("/api/reports/generate", json={"company": "NML", "period": "FY2025"})
        self.assertEqual(r.status_code, 500)
        self.assertIn("exit_code", r.get_json())
        self.assertTrue(r.get_json()["output_tail"])
        self.sb.mode("NML", tag="ok")
        r = self.client.post("/api/reports/generate", json={"company": "NML", "period": "FY2025"})
        self.assertEqual(r.status_code, 200, r.get_json())
        data = r.get_json()
        self.assertTrue(data["job"]["generated"])
        self.assertEqual(data["bundle"]["request"], {"company": "NML", "period": "FY2025"})


def _kill_tree(proc: subprocess.Popen) -> None:
    """Hard-kill a process and its children (a venv python.exe on Windows is a launcher)."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        proc.kill()
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        proc.kill()


def _wait_step(manager, job_id, step, limit=30):
    deadline = time.monotonic() + limit
    job = manager.get(job_id)
    while time.monotonic() < deadline and job["progress"]["step"] < step:
        time.sleep(0.05)
        job = manager.get(job_id)
    return job


class CrossProcessLockTests(unittest.TestCase):
    """A second manager on the same jobs folder stands in for a second server process."""

    def setUp(self):
        self.sb = _Sandbox()

    def tearDown(self):
        self.sb.close()

    def test_second_manager_leaves_a_live_job_alone(self):
        out = self.sb.seed("NML", "FY2025")
        self.sb.mode("NML", tag="new", hold=True)
        job = self.sb.manager.submit("NML", "FY2025")
        self.assertEqual(_wait_step(self.sb.manager, job["job_id"], 2)["state"], "running")
        other = self.sb.make_manager()
        try:
            self.assertEqual(other.recovered, [], "a live job must not be recovered")
            self.assertEqual(other.get(job["job_id"])["state"], "running")
            self.assertTrue(self.sb.jobs_dir.joinpath("backups", job["job_id"]).exists(),
                            "the live job's backup must be kept")
            with self.assertRaises(report_jobs.GenerationBusy) as ctx:
                other.submit("NML", "FY2025")
            self.assertIn("another server process", str(ctx.exception))
            self.assertEqual(ctx.exception.job["job_id"], job["job_id"])
            self.sb.release("NML")
            done = self.sb.manager.wait(job["job_id"], 60)
            self.assertEqual(done["state"], "completed", done.get("error"))
            self.assertEqual(json.loads((out / "NML_FY2025_report.json").read_text())["run"], "new")
            again = other.submit("NML", "FY2025")  # lock released when the job finished
            self.assertEqual(other.wait(again["job_id"], 60)["state"], "completed")
        finally:
            other.shutdown()

    def test_lock_is_released_when_the_owning_process_is_killed(self):
        out = self.sb.seed("NML", "FY2025")
        before = _tree(out)
        self.sb.mode("NML", tag="orphan", hold=True)
        child = textwrap.dedent(f"""
            import sys, time
            sys.path[:0] = {[str(FFI / "tests"), str(FFI), str(REPO)]!r}
            import test_report_jobs as T
            from pathlib import Path
            sb = T._Sandbox.__new__(T._Sandbox)
            sb.root = Path({str(self.sb.root)!r}); sb.script = sb.root / "fake_pipeline.py"
            sb.jobs_dir = sb.root / "jobs"
            m = sb.make_manager()
            job = m.submit("NML", "FY2025")
            deadline = time.monotonic() + 30
            while not (sb.root / "started" / "NML").exists():
                if time.monotonic() > deadline:
                    sys.exit(2)
                time.sleep(0.05)
            (sb.root / "child_job_id").write_text(job["job_id"])
            time.sleep(120)
        """)
        id_file = self.sb.root / "child_job_id"
        proc = subprocess.Popen([sys.executable, "-c", child])
        try:
            deadline = time.monotonic() + 60
            while not id_file.exists() and proc.poll() is None and time.monotonic() < deadline:
                time.sleep(0.05)
            self.assertTrue(id_file.exists(), f"child did not start its job (exit {proc.poll()})")
            job_id = id_file.read_text().strip()
            self.assertIsNone(self.sb.manager.locks.try_acquire("NML", "FY2025"),
                              "the live process holds the company-year lock")
        finally:
            _kill_tree(proc)
        restarted = self.sb.make_manager()
        try:
            self.assertEqual(restarted.recovered, [job_id])
            rec = restarted.get(job_id)
            self.assertEqual((rec["state"], rec["error_kind"]), ("failed", "interrupted"))
            self.assertEqual(_tree(out), before)
        finally:
            restarted.shutdown()
            self.sb.release("NML")  # let the orphaned stand-in pipeline exit

    def test_submit_recovers_an_orphan_before_the_new_run(self):
        out = self.sb.seed("NML", "FY2025")
        store = report_jobs.JobStore(self.sb.jobs_dir)
        orphan = self.sb.manager._new_job("NML", "FY2025", tier=1)
        orphan["state"] = "running"
        store.save(orphan)
        report_jobs._snapshot(out, store.backup_dir(orphan["job_id"]))
        (out / "NML_FY2025_report.json").write_text("half-written")
        self.sb.mode("NML", tag="fresh")
        job = self.sb.manager.submit("NML", "FY2025")  # same manager, no restart
        rec = self.sb.manager.get(orphan["job_id"])
        self.assertEqual((rec["state"], rec["error_kind"]), ("failed", "interrupted"))
        self.assertTrue(rec["outputs_restored"])
        done = self.sb.manager.wait(job["job_id"], 60)
        self.assertEqual(done["state"], "completed", done.get("error"))
        self.assertEqual(json.loads((out / "NML_FY2025_report.json").read_text())["run"], "fresh")


class MalformedRecordTests(unittest.TestCase):
    def test_bad_records_are_skipped_and_never_block_start_up(self):
        sb = _Sandbox()
        try:
            good, out = None, sb.seed("NML", "FY2025")
            store = report_jobs.JobStore(sb.jobs_dir)
            good = sb.manager._new_job("NML", "FY2025", tier=1)
            good["state"] = "running"
            store.save(good)
            bad = {
                "a" * 32: '{"state": "running"}',
                "b" * 32: "[1, 2]",
                "c" * 32: "{}",
                "d" * 32: '"text"',
                "e" * 32: "not json",
                "f" * 32: json.dumps(dict(good, job_id="0" * 32)),  # id does not match file
                "1" * 32: json.dumps(dict(good, job_id="1" * 32, state="exploded")),
            }
            for name, content in bad.items():
                (sb.jobs_dir / f"{name}.json").write_text(content)
            restarted = sb.make_manager()
            try:
                self.assertEqual(sorted(restarted.invalid_records), sorted(f"{n}.json" for n in bad))
                self.assertEqual(restarted.recovered, [good["job_id"]], "valid records still recovered")
                self.assertEqual(restarted.recovery_errors, [])
                for name in bad:
                    self.assertIsNone(restarted.get(name))
                job = restarted.submit("SYS", "FY2025")
                self.assertEqual(job["state"], "completed")
            finally:
                restarted.shutdown()
        finally:
            sb.close()


class RollbackRetryTests(unittest.TestCase):
    def setUp(self):
        self.sb = _Sandbox()
        self.real_rollback = report_jobs._rollback

    def tearDown(self):
        self.sb.close()

    def _failing(self, times):
        calls = {"n": 0}

        def flaky(company_dir, backup, existed):
            calls["n"] += 1
            if calls["n"] <= times:
                raise PermissionError("[WinError 32] file in use")
            return self.real_rollback(company_dir, backup, existed)
        return flaky, calls

    def test_transient_lock_is_retried_and_restores(self):
        out = self.sb.seed("NML", "FY2025")
        before = _tree(out)
        self.sb.mode("NML", tag="broken", fail=True)
        flaky, calls = self._failing(2)
        with mock.patch.object(report_jobs, "_rollback", side_effect=flaky):
            job = self.sb.manager.wait(self.sb.manager.submit("NML", "FY2025")["job_id"], 60)
        self.assertEqual(calls["n"], 3)
        self.assertEqual(job["state"], "failed")
        self.assertTrue(job["outputs_restored"])
        self.assertFalse(job["rollback_pending"])
        self.assertEqual(_tree(out), before)

    def test_persistent_lock_blocks_new_runs_until_restored(self):
        out = self.sb.seed("NML", "FY2025")
        before = _tree(out)
        self.sb.mode("NML", tag="broken", fail=True)
        flaky, _ = self._failing(10 ** 6)
        with mock.patch.object(report_jobs, "_rollback", side_effect=flaky):
            job = self.sb.manager.wait(self.sb.manager.submit("NML", "FY2025")["job_id"], 60)
            self.assertEqual(job["state"], "failed")
            self.assertIs(job["outputs_restored"], False)
            self.assertTrue(job["rollback_pending"])
            self.assertTrue(self.sb.jobs_dir.joinpath("backups", job["job_id"]).exists())
            self.assertNotEqual(_tree(out), before, "folder is still half-restored")
            with self.assertRaises(report_jobs.RollbackPending) as ctx:
                self.sb.manager.submit("NML", "FY2025")
            self.assertEqual(ctx.exception.job["job_id"], job["job_id"])
            restarted = self.sb.make_manager()  # start-up retry also still blocked
            restarted.shutdown()
            self.assertTrue(self.sb.manager.get(job["job_id"])["rollback_pending"])
        # the file is no longer locked: the next submission restores first, then runs
        self.sb.mode("NML", tag="fresh")
        new = self.sb.manager.submit("NML", "FY2025")
        rec = report_jobs.JobStore(self.sb.jobs_dir).load(job["job_id"])
        self.assertTrue(rec["outputs_restored"])
        self.assertFalse(rec["rollback_pending"])
        self.assertIn("restored later", rec["error"])
        self.assertFalse(self.sb.jobs_dir.joinpath("backups", job["job_id"]).exists())
        self.assertEqual(self.sb.manager.wait(new["job_id"], 60)["state"], "completed")

    def test_pending_rollback_is_retried_at_start_up(self):
        out = self.sb.seed("NML", "FY2025")
        before = _tree(out)
        self.sb.mode("NML", tag="broken", fail=True)
        flaky, _ = self._failing(10 ** 6)
        with mock.patch.object(report_jobs, "_rollback", side_effect=flaky):
            job = self.sb.manager.wait(self.sb.manager.submit("NML", "FY2025")["job_id"], 60)
        self.assertTrue(job["rollback_pending"])
        restarted = self.sb.make_manager()
        try:
            rec = restarted.get(job["job_id"])
            self.assertTrue(rec["outputs_restored"])
            self.assertFalse(rec["rollback_pending"])
            self.assertEqual(_tree(out), before)
        finally:
            restarted.shutdown()

    @unittest.skipUnless(os.name == "nt", "Windows refuses to delete a file that is open")
    def test_real_open_handle_is_reported_not_hidden(self):
        out = self.sb.seed("NML", "FY2025")
        backup = self.sb.jobs_dir / "backups" / ("9" * 32)
        report_jobs._snapshot(out, backup)
        (out / "created_by_run.json").write_text("{}")
        with open(out / "created_by_run.json", "rb"):
            self.assertIs(self.sb.manager._safe_rollback(out, backup), False)
        self.assertTrue(backup.exists(), "backup kept while the restore is blocked")
        self.assertTrue(self.sb.manager._safe_rollback(out, backup))
        self.assertFalse((out / "created_by_run.json").exists())

    def test_api_refuses_new_run_while_rollback_is_pending(self):
        import app as flask_app
        client = flask_app.app.test_client()
        previous = report_jobs.set_manager(self.sb.manager)
        try:
            self.sb.seed("NML", "FY2025")
            self.sb.mode("NML", tag="broken", fail=True)
            flaky, _ = self._failing(10 ** 6)
            with mock.patch.object(report_jobs, "_rollback", side_effect=flaky):
                job = self.sb.manager.wait(self.sb.manager.submit("NML", "FY2025")["job_id"], 60)
                r = client.post("/api/reports/jobs", json={"company": "NML", "period": "FY2025"})
            self.assertEqual(r.status_code, 409)
            body = r.get_json()
            self.assertIn("could not be restored yet", body["error"])
            self.assertEqual((body["job"]["job_id"], body["job"]["state"]), (job["job_id"], "failed"))
        finally:
            report_jobs.set_manager(previous)


class RealPipelineJobTests(unittest.TestCase):
    """One real background run of the unchanged pipeline (about 10-20 s)."""

    def test_real_background_generation_saves_verified_outputs_in_own_folder(self):
        target = ("GATM", "FY2025")
        watch = [("NML", "FY2025"), ("KOHC", "FY2025"), ("GATM", "FY2023")]
        before = {k: _tree(COMPANIES / k[0] / k[1]) for k in watch}
        sys_before = _tree(FFI / "data" / "verification")
        jobs_dir = Path(tempfile.mkdtemp(prefix="finsight_real_jobs_"))
        gatm_dir = COMPANIES / "GATM" / "FY2025"
        gatm_before = _tree(gatm_dir)
        keep = jobs_dir / "test_snapshot"
        report_jobs._snapshot(gatm_dir, keep)  # put the committed outputs back afterwards
        manager = report_jobs.JobManager(jobs_dir)
        try:
            job = manager.submit(*target)
            done = manager.wait(job["job_id"], report_jobs.TIMEOUT_SECONDS)
            self.assertEqual(done["state"], "completed", done.get("error"))
            result = done["result"]
            self.assertTrue(result["generated"])
            manifest = json.loads((COMPANIES / "GATM" / "FY2025" / "run_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(result["generated_at"], manifest["generated_at"])
            self.assertIn("GATM_FY2025_independent_verification.json", result["files"])
            bundle = mid2_web.load_bundle(*target)
            self.assertEqual(bundle["request"], {"company": "GATM", "period": "FY2025"})
            for key in watch:
                self.assertEqual(_tree(COMPANIES / key[0] / key[1]), before[key], f"{key} was modified")
            self.assertEqual(_tree(FFI / "data" / "verification"), sys_before)
        finally:
            manager.shutdown()
            report_jobs._rollback(gatm_dir, keep, True)
            self.assertEqual(_tree(gatm_dir), gatm_before, "test must leave GATM outputs unchanged")
            shutil.rmtree(jobs_dir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
