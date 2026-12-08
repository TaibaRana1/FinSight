"""Audit A: independent re-read of every PDF figure, plus coverage, provenance and isolation.

Deliberately does NOT import the verifier (initial_verification/pdf_verify.py): PDF bytes come
straight from data.zip (or disk for the curated SYS PDFs) and page text straight from pypdf, so
the check is independent of the code under audit. For every figure the verifier says it read
from a PDF it confirms that the quoted line is on the cited page, that the quoted figure is in
that line, and that figure x page unit equals the stored value.

It also checks, for every company-year output and the legacy SYS FY2025 output:
  * a PDF verification file exists, uses the expected method version, and agrees with the
    merged independent-verification document (method, check time);
  * run-manifest output hashes and summary counts match the files on disk (company-years);
  * stored PDF SHA-256 fingerprints match the actual PDFs;
  * no other company's PDFs, evidence IDs or SYS strings leak into a company's outputs;
  * classification invariants: an independently PDF-verified claim uses only PDF inputs; a
    mixed-evidence claim is Contradicted, has a mixed_value and no pdf_value, and names the
    PDF input that disproves Stage B; no Supported claim has an input the PDF contradicts.

Usage (from anywhere):
    python tests/audits/audit_pdf_reads.py [--root REPO] [--archive data.zip]
                                           [--method pdf_line_item_v2] [--out claims.json]

Exit code 0 when no issue is found, 1 otherwise.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parents[3]  # tests/audits -> tests -> FFI -> repo
FFI_NAME = "FinSight Final iteration"


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="repository root")
    ap.add_argument("--archive", type=Path, default=None, help="PDF archive (default ROOT/data.zip)")
    ap.add_argument("--method", default="pdf_line_item_v2", help="expected verification method")
    ap.add_argument("--out", type=Path, default=None,
                    help="optional JSON file for the contradicted and limited claims")
    return ap.parse_args(argv)


class PdfStore:
    """Reads PDFs from the archive, then disk; never through the verifier."""

    def __init__(self, root: Path, archive: Path):
        self.root, self.ffi = root, root / FFI_NAME
        self.zip = zipfile.ZipFile(archive) if archive.is_file() else None
        self.names = set(self.zip.namelist()) if self.zip else set()
        self._bytes, self._readers, self._text = {}, {}, {}

    def bytes(self, rel):
        if rel not in self._bytes:
            if rel in self.names:
                self._bytes[rel] = self.zip.read(rel)
            elif (self.ffi / rel).is_file():
                self._bytes[rel] = (self.ffi / rel).read_bytes()
            elif (self.root / rel).is_file():
                self._bytes[rel] = (self.root / rel).read_bytes()
            else:
                self._bytes[rel] = None
        return self._bytes[rel]

    def page_text(self, rel, page, mode):
        from pypdf import PdfReader

        key = (rel, page, mode)
        if key not in self._text:
            if rel not in self._readers:
                b = self.bytes(rel)
                self._readers[rel] = PdfReader(io.BytesIO(b)) if b else None
            reader = self._readers[rel]
            try:
                pg = reader.pages[page - 1]
                self._text[key] = pg.extract_text(extraction_mode="layout") if mode == "layout" \
                    else pg.extract_text()
            except Exception:  # noqa: BLE001 - an unreadable page is reported as a failed re-read
                self._text[key] = ""
        return self._text[key]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def output_sets(ffi: Path):
    """(label, ticker, period, pdf_verification, independent_verification, manifest or None)."""
    for d in sorted(x for x in (ffi / "data/companies").glob("*/FY*") if x.is_dir()):
        t, fy = d.parent.name, d.name
        yield (f"{t}_{fy}", t, fy, d / f"{t}_{fy}_pdf_verification.json",
               d / f"{t}_{fy}_independent_verification.json", d / "run_manifest.json", d)
    v = ffi / "data/verification"
    yield ("SYS_FY2025 (legacy)", "SYS", "FY2025", v / "SYS_FY2025_pdf_verification.json",
           v / "SYS_FY2025_independent_verification.json", None, None)


def main(argv=None) -> int:
    args = parse_args(argv)
    root = args.root.resolve()
    ffi = root / FFI_NAME
    store = PdfStore(root, args.archive or root / "data.zip")
    issues = defaultdict(list)
    totals, reread, vs_stage_b = Counter(), Counter(), Counter()
    contradictions, limited = [], []
    sets = list(output_sets(ffi))
    for stem, T, FY, pv_p, iv_p, man_p, folder in sets:
        if not pv_p.exists():
            issues["missing_pdf_verification"].append(stem)
            continue
        pv = json.loads(pv_p.read_text(encoding="utf-8"))
        iv = json.loads(iv_p.read_text(encoding="utf-8"))
        totals["outputs"] += 1
        # ---- provenance
        if pv.get("method") != args.method:
            issues["unexpected_method_version"].append((stem, pv.get("method")))
        if pv["entity"] != T or pv["period"] != FY:
            issues["entity_period_mismatch"].append(stem)
        meta = iv.get("pdf_verification") or {}
        if meta.get("checked_at") != pv["checked_at"] or meta.get("method") != pv["method"]:
            issues["pdf_meta_mismatch_independent_vs_pdf"].append(stem)
        if pv.get("check_mode") != "pipeline_run":
            issues["stored_check_mode_not_pipeline_run"].append((stem, pv.get("check_mode")))
        for p in pv["pdfs"]:
            b = store.bytes(p["path"])
            if b is None:
                issues["pdf_not_found"].append((stem, p["path"]))
            elif hashlib.sha256(b).hexdigest() != p["sha256"]:
                issues["pdf_sha_mismatch"].append((stem, p["path"]))
        if man_p is not None:
            man = json.loads(man_p.read_text(encoding="utf-8"))
            for key, o in man.get("outputs", {}).items():
                fp = ffi / o["path"]
                if not fp.exists():
                    issues["manifest_output_missing"].append((stem, key))
                elif sha(fp) != o["sha256"]:
                    issues["manifest_sha_mismatch"].append((stem, key))
            if "pdf_verification_path" not in man.get("outputs", {}):
                issues["manifest_lacks_pdf_path"].append(stem)
            ms, ivs = man.get("verification_summary", {}), iv["summary"]
            for k in ("total_claims", "supported", "contradicted", "unverifiable"):
                if ms.get(k) != ivs.get(k):
                    issues["manifest_summary_mismatch"].append((stem, k, ms.get(k), ivs.get(k)))
        # ---- isolation
        if folder is not None:
            for f in folder.glob("*.json"):
                txt = f.read_text(encoding="utf-8")
                if T != "SYS" and re.search(r"Systems Limited|\bSYS[_-]FY|data/reports/SYS|/SYS/", txt):
                    issues["sys_string_in_other_company"].append(f.name)
                for m in re.findall(r"data/raw/[a-z_]+/[a-z_]+/([A-Z0-9]+)/", txt):
                    if m != T:
                        issues["foreign_pdf_path"].append((f.name, m))
        else:
            txt = pv_p.read_text(encoding="utf-8") + iv_p.read_text(encoding="utf-8")
            others = {m for m in re.findall(r"data/raw/[a-z_]+/[a-z_]+/([A-Z0-9]+)/", txt) if m != "SYS"}
            if others:
                issues["foreign_pdf_path"].append((stem, sorted(others)))
        for r in iv["results"]:
            for e in r.get("evidence_ids", []) or []:
                if not str(e).startswith(f"{T}-"):
                    issues["foreign_evidence_id"].append((stem, e))
        # ---- per claim
        pres = {r["claim_id"]: r for r in pv["results"]}
        for r in iv["results"]:
            totals["claims"] += 1
            totals[f"status={r['status']}"] += 1
            totals[f"independence={r.get('independence')}"] += 1
            p = pres.get(r["claim_id"])
            if p is None:
                issues["claim_without_pdf_result"].append((stem, r["claim_id"]))
                continue
            ind = r.get("independence")
            if ind == "independent_pdf":
                if p["outcome"] not in ("Supported", "Contradicted"):
                    issues["independent_without_pdf_decision"].append((stem, r["claim_id"]))
                if p.get("independence") != "independent_pdf" or p["method"] == "pdf_partial_recompute":
                    issues["mixed_labelled_independent"].append((stem, r["claim_id"]))
                for i in p.get("inputs", []):
                    if not i.get("ok") or not i.get("pdf_path") or store.bytes(i["pdf_path"]) is None:
                        issues["independent_input_not_from_pdf"].append((stem, r["claim_id"]))
                if any(s.get("source") != "pdf" for s in p.get("input_sources") or []):
                    issues["independent_with_non_pdf_source"].append((stem, r["claim_id"]))
                if p.get("mixed_value") is not None:
                    issues["independent_with_mixed_value"].append((stem, r["claim_id"]))
            if ind == "mixed_evidence":
                totals["mixed_evidence_contradictions"] += 1
                srcs = p.get("input_sources") or []
                disproof = any(s.get("status") == "pdf_contradicts_stage_b" or any(
                    c.get("status") == "pdf_contradicts_stage_b" for c in s.get("components") or [])
                    for s in srcs)
                if (r["status"] != "Contradicted" or p.get("pdf_value") is not None
                        or p.get("mixed_value") is None or not disproof
                        or not any(s.get("source") in ("stage_b", "mixed") for s in srcs)):
                    issues["bad_mixed_evidence_record"].append((stem, r["claim_id"]))
            if r["status"] == "Supported" and (p.get("input_contradicted")
                                               or p.get("independence") == "mixed_evidence"):
                issues["supported_with_contradicted_input"].append((stem, r["claim_id"]))
            if p.get("input_contradicted"):
                totals["input_contradicted"] += 1
            if r["status"] == "Contradicted":
                totals[f"contradicted_{ind}"] += 1
                contradictions.append((stem, r, p))
            if ind == "limited_independence":
                limited.append((stem, r, p))

            def leaves(inputs):
                for i in inputs:
                    comps = i.get("components")
                    if comps:
                        if all(x.get("ok") for x in comps) and len(comps) == 2:
                            diff = comps[0]["value_pkr"] - comps[1]["value_pkr"]
                            total = comps[0]["value_pkr"] + comps[1]["value_pkr"]
                            reread["derived"] += 1
                            if not (abs(diff - i["value_pkr"]) < 1 or abs(total - i["value_pkr"]) < 1):
                                issues["derived_arithmetic_wrong"].append((stem, r["claim_id"]))
                        yield from leaves(comps)
                    else:
                        yield i

            for i in leaves(p.get("inputs", [])):
                if not i.get("ok"):
                    continue
                txt = store.page_text(i["pdf_path"], i["pdf_page"], i.get("extraction_mode", "layout"))
                lines = [ws(x) for x in txt.splitlines()]
                on_page = (i["line"] in lines
                           or any(i["line"] in ws(a + " " + b) for a, b in zip(lines, lines[1:]))
                           or i["line"] in ws(txt))
                vt = i["value_text"]
                num = float(vt.strip("()").replace(",", "")) * (-1 if vt.startswith("(") else 1) * i["scale"]
                recon = abs(num - i["value_pkr"]) <= 0.5
                reread["figures"] += 1
                reread["line_on_page"] += on_page
                reread["figure_in_line"] += vt in i["line"]
                reread["figure_x_unit_matches_value"] += recon
                if not (on_page and vt in i["line"] and recon):
                    issues["reread_failed"].append((stem, r["claim_id"], i["metric"], i["pdf_page"], i["line"][:80]))
                sb = i.get("stage_b_value")
                if sb is not None:
                    vs_stage_b["figures_with_stage_b_value"] += 1
                    if abs(sb - i["value_pkr"]) > max(1.0, 1e-6 * abs(sb)):
                        vs_stage_b["pdf_differs_from_stage_b"] += 1

    out = {"outputs_checked": totals.pop("outputs", 0), "totals": dict(totals), "reread": dict(reread),
           "pdf_vs_stage_b": dict(vs_stage_b),
           "issues": {k: {"count": len(v), "examples": v[:8]} for k, v in issues.items()}}
    print(json.dumps(out, indent=1, default=str))
    if args.out:
        args.out.write_text(json.dumps({"contradictions": contradictions, "limited": limited},
                                       indent=1, default=str), encoding="utf-8")
    print("AUDIT A:", "PASS" if not issues else "FAIL")
    return 0 if not issues else 1


if __name__ == "__main__":
    sys.exit(main())
