"""Deterministic generator for CCAI-owned derived artefacts under data/ccai/derived/.

Usage:
  python -m scripts.ccai.generate_derived
  # or
  python scripts/ccai/generate_derived.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Allow direct script execution
_SCRIPTS = Path(__file__).resolve().parents[1]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from ccai.coverage_service import CoverageService  # noqa: E402
from ccai.evidence_service import EvidenceService  # noqa: E402
from ccai.findings_service import FindingsService  # noqa: E402
from ccai.observations_service import ObservationsService  # noqa: E402
from ccai.paths import (  # noqa: E402
    BASELINE_HASH_TARGETS,
    CCAI_CONFIG_ROOT,
    DERIVED_CORPUS_INDEX,
    DERIVED_GENERATION_MANIFEST,
    DERIVED_PDF_ALLOWLIST,
    DERIVED_ROOT,
    EXPLICIT_TENANT_TICKER_MAP,
    EXPECTED_SHA256,
    REPO_ROOT,
)
from ccai.pdf_allowlist import build_allowlist_from_paths  # noqa: E402
from ccai.readonly_guard import assert_path_is_writable_target, open_research_text  # noqa: E402
from ccai.registry_service import RegistryService  # noqa: E402
from ccai.source_loader import sha256_file  # noqa: E402


def _ensure_explicit_map_config() -> None:
    CCAI_CONFIG_ROOT.mkdir(parents=True, exist_ok=True)
    if EXPLICIT_TENANT_TICKER_MAP.exists():
        return
    # Config seed: empty mappings only — never invent tenant↔ticker links.
    payload = {
        "schema_version": "ccai_explicit_tenant_ticker_map_v1",
        "description": (
            "Explicit Enterprise Prisma tenant_id → PSX ticker mappings only. "
            "Do not auto-match by company name."
        ),
        "mappings": [],
    }
    # Config is CCAI-owned but outside derived/; write via plain open after ensuring
    # parent exists. Treat as CCAI-controlled input, not a frozen research artefact.
    EXPLICIT_TENANT_TICKER_MAP.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def _write_json(path: Path, document: dict) -> None:
    DERIVED_ROOT.mkdir(parents=True, exist_ok=True)
    assert_path_is_writable_target(path)
    text = json.dumps(document, indent=2, sort_keys=True) + "\n"
    with open_research_text(path, "w", newline="\n") as fh:
        fh.write(text)


def generate() -> dict:
    _ensure_explicit_map_config()

    source_hashes = {
        rel: sha256_file(REPO_ROOT / rel) for rel in BASELINE_HASH_TARGETS
    }
    # Integrity gate: refuse to generate if frozen sources drifted.
    for rel, expected in EXPECTED_SHA256.items():
        actual = source_hashes[rel]
        if actual != expected.upper():
            raise RuntimeError(
                f"Frozen artefact hash mismatch for {rel}: "
                f"expected {expected}, got {actual}"
            )

    observations = ObservationsService()
    findings = FindingsService()
    evidence = EvidenceService()
    registry = RegistryService(observations=observations)
    coverage = CoverageService(
        registry=registry.facade, findings=findings, observations=observations
    )

    # PDF allowlist from observations + evidence paths; exclude catalogue-only PSO
    # for analytic serving by filtering companies marked catalogue_only later.
    catalogue_only = {
        c.company_id
        for c in registry.facade.list_companies()
        if c.ccai_flags.get("catalogue_only_pdf")
    }
    raw_paths = observations.pdf_paths() + evidence.pdf_paths()
    filtered_paths: list[str] = []
    for p in raw_paths:
        # Path pattern includes ticker segment; drop PSO catalogue-only analytic paths.
        parts = p.replace("\\", "/").split("/")
        if any(part.upper() in catalogue_only for part in parts):
            continue
        filtered_paths.append(p)
    allowlist = build_allowlist_from_paths(filtered_paths)
    evidence.set_allowlist(set(allowlist))

    registry_doc = registry.build_registry_document(source_hashes=source_hashes)
    registry.write_derived_registry(registry_doc)

    allowlist_doc = {
        "schema_version": "ccai_pdf_allowlist_v1",
        "policy": "phase1_pdf_evidence_access_policy",
        "allowed_roots": [
            "data/raw/psx",
            "data/raw/company_expansion",
        ],
        "excluded_catalogue_only_tickers": sorted(catalogue_only),
        "count": len(allowlist),
        "paths": allowlist,
        "source_hashes": {
            k: source_hashes[k]
            for k in (
                "data/processed/phase15_dataset_remediation/stage_b/corrected_observations.csv",
                "data/processed/phase13/finding_evidence.csv",
            )
            if k in source_hashes
        },
    }
    _write_json(DERIVED_PDF_ALLOWLIST, allowlist_doc)

    corpus_doc = {
        "schema_version": "ccai_corpus_index_v1",
        "coverage": coverage.summary(),
        "evidence_row_count": evidence.count(),
        "missing_evidence_note": (
            "Evidence gaps are reported via EvidenceRecord.missing_fields and "
            "EvidenceService.missing_evidence_findings; values are never invented."
        ),
    }
    _write_json(DERIVED_CORPUS_INDEX, corpus_doc)

    manifest = {
        "schema_version": "ccai_generation_manifest_v1",
        "generator": "scripts/ccai/generate_derived.py",
        "outputs": {
            "company_registry": "data/ccai/derived/company_registry_v1.json",
            "pdf_allowlist": "data/ccai/derived/pdf_allowlist_v1.json",
            "corpus_index": "data/ccai/derived/corpus_index_v1.json",
        },
        "source_hashes": source_hashes,
        "counts": {
            "research_universe": registry.research_universe_count(),
            "metadata_catalogue": registry.metadata_catalogue_count(),
            "findings_by_corpus": findings.counts_by_corpus(),
            "observations": observations.count(),
            "evidence_rows": evidence.count(),
            "pdf_allowlist": len(allowlist),
            "explicit_enterprise_mappings": registry.explicit_mapping_count(),
        },
        "reproducibility": {
            "json_sort_keys": True,
            "wall_clock_excluded": True,
            "notes": "Re-running with identical sources yields identical derived JSON.",
        },
    }
    _write_json(DERIVED_GENERATION_MANIFEST, manifest)
    return manifest


def main() -> int:
    manifest = generate()
    print(json.dumps(manifest["counts"], indent=2, sort_keys=True))
    print("Derived artefacts written under data/ccai/derived/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
