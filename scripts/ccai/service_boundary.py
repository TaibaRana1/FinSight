"""Phase 3 service boundary for CCAI data access.

HTTP handlers in ``scripts/ccai/api`` must call into ``CcaiDataAccess`` only.
"""

from __future__ import annotations

import json
from typing import Any

from .coverage_service import CoverageService
from .evidence_service import EvidenceService
from .findings_service import (
    CORPUS_PHASE13,
    CORPUS_PHASE14,
    CORPUS_PHASE17,
    FindingsService,
)
from .observations_service import ObservationsService
from .paths import (
    DERIVED_COMPANY_REGISTRY,
    DERIVED_CORPUS_INDEX,
    DERIVED_GENERATION_MANIFEST,
    DERIVED_PDF_ALLOWLIST,
    EXPECTED_SHA256,
    METADATA_COMPANIES,
    PHASE13_FINDING_EVIDENCE,
    PHASE13_UNIFIED_FINDINGS,
    PHASE14_PEER_RESULTS,
    PHASE15_CORRECTED_OBSERVATIONS,
    PHASE17_NEW_FINDINGS,
    REPO_ROOT,
)
from .pdf_allowlist import PdfAccessError, validate_allowlisted_path
from .registry_service import RegistryService
from .readonly_guard import open_research_text
from .source_loader import clear_caches, sha256_file

_LIMITATION_BANNER = (
    "Cross-Company Financial Anomaly Intelligence presents investigative anomaly "
    "signals from a frozen academic research corpus. Findings are not proof of "
    "fraud, misstatement, or regulatory violation."
)


class CcaiDataAccess:
    """Single entrypoint aggregating Phase 2 read-only services."""

    def __init__(self) -> None:
        clear_caches()
        self.observations = ObservationsService()
        self.findings = FindingsService()
        self.registry = RegistryService(observations=self.observations)
        self.coverage = CoverageService(
            registry=self.registry.facade,
            findings=self.findings,
            observations=self.observations,
        )
        self._allowlist = self._load_allowlist()
        self.evidence = EvidenceService(pdf_allowlist=self._allowlist)

    def _load_allowlist(self) -> set[str]:
        if not DERIVED_PDF_ALLOWLIST.exists():
            return set()
        with open_research_text(DERIVED_PDF_ALLOWLIST, "r") as fh:
            doc = json.load(fh)
        return set(doc.get("paths") or [])

    def reload_allowlist(self) -> None:
        self._allowlist = self._load_allowlist()
        self.evidence.set_allowlist(self._allowlist)

    def companies(self) -> list[dict[str, Any]]:
        return [self.registry.enrich(c) for c in self.registry.facade.list_companies()]

    def ccai_selectable_companies(self) -> list[dict[str, Any]]:
        return [
            self.registry.enrich(c)
            for c in self.registry.facade.ccai_selectable()
        ]

    def company(self, company_id: str) -> dict[str, Any] | None:
        hit = self.registry.facade.get(company_id)
        return self.registry.enrich(hit) if hit else None

    def company_detail(self, ticker: str) -> dict[str, Any] | None:
        base = self.company(ticker)
        if base is None:
            return None
        cid = base["company_id"]
        counts = {
            CORPUS_PHASE13: 0,
            CORPUS_PHASE14: 0,
            CORPUS_PHASE17: 0,
        }
        for corpus in counts:
            counts[corpus] = len(
                self.findings.list(corpus=corpus, company_id=cid)
            )
        obs = self.observations.list(company_id=cid)
        evidence_hits = 0
        for corpus in counts:
            for finding in self.findings.list(corpus=corpus, company_id=cid):
                evidence_hits += len(self.evidence.for_finding(finding.finding_id))
        return {
            **base,
            "finding_counts_by_corpus": counts,
            "observation_coverage": {
                "count": len(obs),
                "reporting_bases": sorted(
                    {o.reporting_basis for o in obs if o.reporting_basis}
                ),
                "years": sorted(
                    {o.financial_year for o in obs if o.financial_year is not None}
                ),
            },
            "evidence_coverage": {"evidence_row_count_for_company_findings": evidence_hits},
            "research_limitations": {
                "banner": _LIMITATION_BANNER,
                "keys": self.coverage.summary().get("limitations_keys", []),
            },
            "disclaimer": (
                "Financial anomalies are investigative signals, not confirmed fraud."
            ),
        }

    def list_findings(self, **kwargs: Any) -> list[dict[str, Any]]:
        return [f.to_dict() for f in self.findings.list(**kwargs)]

    def get_finding(self, finding_id: str, *, corpus: str | None = None) -> dict[str, Any] | None:
        rec = self.findings.get(finding_id, corpus=corpus)
        return rec.to_dict() if rec else None

    def finding_corpora(self, finding_id: str) -> list[str]:
        return self.findings.corpora_for(finding_id)

    def finding_detail(self, finding_id: str, *, corpus: str | None = None) -> dict[str, Any]:
        """Return finding detail or an ambiguity / not-found structure.

        Returns dict with keys:
          status: ok | ambiguous | not_found
          data / corpora / message as appropriate
        """
        corpora = self.findings.corpora_for(finding_id)
        if not corpora:
            return {"status": "not_found", "message": "Finding not found."}
        if corpus is None and len(corpora) > 1:
            return {
                "status": "ambiguous",
                "message": (
                    "Finding ID exists in multiple corpora; pass corpus query parameter."
                ),
                "corpora": corpora,
                "finding_id": finding_id,
            }
        if corpus is not None and corpus not in corpora:
            return {
                "status": "not_found",
                "message": "Finding not found in the requested corpus.",
                "corpora_available": corpora,
            }
        chosen = corpus or corpora[0]
        finding = self.findings.get(finding_id, corpus=chosen)
        assert finding is not None
        evidence = [e.to_dict() for e in self.evidence.for_finding(finding_id)]
        # Prefer evidence matching this corpus when possible
        if chosen == CORPUS_PHASE13:
            evidence = [e for e in evidence if e["corpus"] == "phase13_evidence"] or evidence
        elif chosen == CORPUS_PHASE17:
            evidence = [
                e
                for e in evidence
                if e["corpus"] in {"phase17_evidence", "phase18_lineage"}
            ] or evidence

        observations = []
        for oid in finding.observation_ids:
            obs = self.observations.get(oid)
            if obs:
                observations.append(obs.to_dict())
            else:
                observations.append(
                    {
                        "observation_id": oid,
                        "unavailable": True,
                        "note": "Referenced observation ID not found in Stage B store.",
                    }
                )
        # Also pull observation ids from evidence rows if finding lacked them
        if not observations:
            seen: set[str] = set()
            for ev in evidence:
                oid = ev.get("observation_id")
                if not oid or oid in seen:
                    continue
                seen.add(oid)
                obs = self.observations.get(oid)
                if obs:
                    observations.append(obs.to_dict())

        return {
            "status": "ok",
            "data": {
                "finding": finding.to_dict(),
                "evidence": evidence,
                "observations": observations,
                "research_limitations": {
                    "banner": _LIMITATION_BANNER,
                    "experimental": finding.experimental,
                },
                "disclaimer": (
                    "Financial anomalies are investigative signals, not confirmed fraud."
                ),
            },
        }

    def list_evidence_for_finding(self, finding_id: str) -> list[dict[str, Any]]:
        return [e.to_dict() for e in self.evidence.for_finding(finding_id)]

    def get_evidence(self, evidence_id: str) -> dict[str, Any] | None:
        rec = self.evidence.get(evidence_id)
        if rec is None:
            return None
        payload = rec.to_dict()
        # Never expose absolute filesystem paths — only repo-relative allowlisted refs.
        if payload.get("pdf_relative_path"):
            try:
                payload["pdf_relative_path"] = validate_allowlisted_path(
                    payload["pdf_relative_path"], self._allowlist
                )
                payload["pdf_access"] = "allowlisted"
            except PdfAccessError:
                payload["pdf_access"] = "not_allowlisted"
                # Keep relative string for provenance but mark as non-servable.
        if payload.get("observation_id"):
            obs = self.observations.get(payload["observation_id"])
            if obs:
                payload["company_id"] = payload.get("company_id") or obs.company_id
        payload["disclaimer"] = (
            "Evidence checks are not equivalent to a visual PDF audit."
        )
        return payload

    def get_observation(self, observation_id: str) -> dict[str, Any] | None:
        rec = self.observations.get(observation_id)
        return rec.to_dict() if rec else None

    def list_observations(self, **kwargs: Any) -> list[dict[str, Any]]:
        return [o.to_dict() for o in self.observations.list(**kwargs)]

    def coverage_summary(self) -> dict[str, Any]:
        summary = self.coverage.summary()
        summary["research_limitations"] = {
            "banner": _LIMITATION_BANNER,
            "keys": summary.get("limitations_keys", []),
        }
        summary["disclaimer"] = (
            "Corpus finding counts must not be summed as unique anomalies."
        )
        return summary

    def resolve_pdf(self, rel_path: str) -> str:
        if not self._allowlist:
            raise PdfAccessError(
                "PDF allowlist not generated; run scripts/ccai/generate_derived.py"
            )
        return validate_allowlisted_path(rel_path, self._allowlist)

    def health(self) -> dict[str, Any]:
        checks: dict[str, Any] = {}
        degraded = False

        def _file_check(name: str, path) -> None:
            nonlocal degraded
            exists = path.exists()
            entry: dict[str, Any] = {"available": exists}
            if not exists:
                degraded = True
                entry["status"] = "missing"
            else:
                entry["status"] = "ok"
            checks[name] = entry

        _file_check("findings_phase13", PHASE13_UNIFIED_FINDINGS)
        _file_check("findings_phase14", PHASE14_PEER_RESULTS)
        _file_check("findings_phase17", PHASE17_NEW_FINDINGS)
        _file_check("evidence_phase13", PHASE13_FINDING_EVIDENCE)
        _file_check("observations_phase15", PHASE15_CORRECTED_OBSERVATIONS)
        _file_check("metadata_catalogue", METADATA_COMPANIES)
        _file_check("derived_registry", DERIVED_COMPANY_REGISTRY)
        _file_check("derived_pdf_allowlist", DERIVED_PDF_ALLOWLIST)
        _file_check("derived_corpus_index", DERIVED_CORPUS_INDEX)
        _file_check("derived_manifest", DERIVED_GENERATION_MANIFEST)

        hash_ok = True
        hash_failures: list[str] = []
        for rel, expected in EXPECTED_SHA256.items():
            path = REPO_ROOT / rel
            if not path.exists():
                hash_ok = False
                degraded = True
                hash_failures.append(rel)
                continue
            actual = sha256_file(path)
            if actual != expected.upper():
                hash_ok = False
                degraded = True
                hash_failures.append(rel)
        checks["source_hash_validation"] = {
            "status": "ok" if hash_ok else "mismatch",
            "failures": hash_failures,
        }

        try:
            counts = self.findings.counts_by_corpus()
            checks["data_access_initialization"] = {
                "status": "ok",
                "finding_counts_by_corpus": counts,
                "observation_count": self.observations.count(),
                "ccai_selectable": len(self.registry.facade.ccai_selectable()),
            }
        except Exception:  # noqa: BLE001 — health must not raise
            degraded = True
            checks["data_access_initialization"] = {"status": "error"}

        status = "degraded" if degraded else "ok"
        return {
            "status": status,
            "service": "ccai",
            "read_only": True,
            "checks": checks,
            "disclaimer": _LIMITATION_BANNER,
        }


# Process-level singleton for Flask request handlers (lazy).
_ACCESS: CcaiDataAccess | None = None


def get_data_access() -> CcaiDataAccess:
    global _ACCESS
    if _ACCESS is None:
        _ACCESS = CcaiDataAccess()
    return _ACCESS


def reset_data_access() -> None:
    """Test helper to force re-initialization."""
    global _ACCESS
    _ACCESS = None
