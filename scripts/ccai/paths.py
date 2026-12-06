"""Canonical paths for CCAI Phase 1–2 read-only access and derived outputs."""

from __future__ import annotations

from pathlib import Path

# scripts/ccai/ -> scripts/ -> repo root
REPO_ROOT = Path(__file__).resolve().parents[2]

FROZEN_PREFIXES: tuple[Path, ...] = tuple(
    (REPO_ROOT / rel).resolve()
    for rel in (
        "data/processed/phase13",
        "data/processed/phase14",
        "data/processed/phase15_dataset_remediation",
        "data/processed/phase16_readiness",
        "data/processed/phase17_experimental_evaluation",
        "data/processed/phase18_evidence_lineage",
        "data/processed/phase19_research_evaluation",
        "data/processed/expanded",
        "data/processed/phase12b_reconciliation",
        "data/processed/company_dataset_audit",
        "data/raw/psx",
        "data/raw/company_expansion",
        "data/metadata",
        "data/psx_collection",
    )
)

DERIVED_ROOT = (REPO_ROOT / "data" / "ccai" / "derived").resolve()
CCAI_CONFIG_ROOT = (REPO_ROOT / "data" / "ccai" / "config").resolve()

# Authoritative company sources (read-only)
EXPANDED_COMPANIES = REPO_ROOT / "data/processed/expanded/companies.csv"
METADATA_COMPANIES = REPO_ROOT / "data/metadata/companies.csv"
AUTHORITATIVE_INVENTORY = (
    REPO_ROOT / "docs/research_report/company_inventory_authoritative.csv"
)
CANONICAL_READINESS = (
    REPO_ROOT
    / "data/processed/phase12b_reconciliation/canonical_capability_readiness.csv"
)
EXCLUSION_DECISIONS = (
    REPO_ROOT
    / "data/processed/phase15_dataset_remediation/stage_b/exclusion_decisions.csv"
)
PHASE17_OVERLAY = (
    REPO_ROOT
    / "data/processed/phase17_experimental_evaluation/experimental_eligibility_overlay.csv"
)
LUCK_QUARANTINE = (
    REPO_ROOT
    / "data/processed/phase15_dataset_remediation/stage_b/luck_misextraction_quarantine.csv"
)

# Phase 13–19 research artefacts
PHASE13_UNIFIED_FINDINGS = REPO_ROOT / "data/processed/phase13/unified_findings.csv"
PHASE13_FINDING_EVIDENCE = REPO_ROOT / "data/processed/phase13/finding_evidence.csv"
PHASE13_EXPLANATIONS = REPO_ROOT / "data/processed/phase13/explanations.csv"
PHASE14_PEER_RESULTS = REPO_ROOT / "data/processed/phase14/peer_anomaly_results.csv"
PHASE15_CORRECTED_OBSERVATIONS = (
    REPO_ROOT
    / "data/processed/phase15_dataset_remediation/stage_b/corrected_observations.csv"
)
PHASE16_COMPANY_READINESS = REPO_ROOT / "data/processed/phase16_readiness/company_readiness.csv"
PHASE17_NEW_FINDINGS = (
    REPO_ROOT / "data/processed/phase17_experimental_evaluation/new_findings.csv"
)
PHASE17_FINDING_EVIDENCE = (
    REPO_ROOT
    / "data/processed/phase17_experimental_evaluation/experimental_finding_evidence.csv"
)
PHASE17_EXPLANATIONS = (
    REPO_ROOT
    / "data/processed/phase17_experimental_evaluation/experimental_explanations.csv"
)
PHASE18_REMEDIATED_FINDINGS = (
    REPO_ROOT / "data/processed/phase18_evidence_lineage/remediated_findings.csv"
)
PHASE18_OBSERVATION_MAPPING = (
    REPO_ROOT / "data/processed/phase18_evidence_lineage/observation_mapping.csv"
)
PHASE19_FINDING_RELATIONSHIPS = (
    REPO_ROOT / "data/processed/phase19_research_evaluation/finding_relationships.csv"
)
PHASE19_EVALUATION_LIMITATIONS = (
    REPO_ROOT / "data/processed/phase19_research_evaluation/evaluation_limitations.md"
)

PDF_ALLOWED_ROOTS: tuple[Path, ...] = tuple(
    (REPO_ROOT / rel).resolve()
    for rel in (
        "data/raw/psx",
        "data/raw/company_expansion",
    )
)

# Explicit Enterprise tenant ↔ ticker maps only (never inferred).
EXPLICIT_TENANT_TICKER_MAP = CCAI_CONFIG_ROOT / "explicit_tenant_ticker_map.json"

# Derived artefacts produced by Phase 2 generator
DERIVED_COMPANY_REGISTRY = DERIVED_ROOT / "company_registry_v1.json"
DERIVED_PDF_ALLOWLIST = DERIVED_ROOT / "pdf_allowlist_v1.json"
DERIVED_CORPUS_INDEX = DERIVED_ROOT / "corpus_index_v1.json"
DERIVED_GENERATION_MANIFEST = DERIVED_ROOT / "generation_manifest.json"

# Baseline hash targets for immutability tests
BASELINE_HASH_TARGETS: tuple[str, ...] = (
    "data/processed/phase13/unified_findings.csv",
    "data/processed/phase13/finding_evidence.csv",
    "data/processed/phase14/peer_anomaly_results.csv",
    "data/processed/phase15_dataset_remediation/stage_b/corrected_observations.csv",
    "data/processed/phase16_readiness/company_readiness.csv",
    "data/processed/phase17_experimental_evaluation/new_findings.csv",
    "data/processed/phase18_evidence_lineage/remediated_findings.csv",
    "data/processed/phase19_research_evaluation/finding_relationships.csv",
    "data/processed/expanded/companies.csv",
    "data/metadata/companies.csv",
    "docs/research_report/company_inventory_authoritative.csv",
    "enterprise/prisma/schema.prisma",
)

EXPECTED_SHA256: dict[str, str] = {
    "data/processed/phase13/unified_findings.csv": (
        "30B1AB6DFBA4321A01D1F3CD56DAB401F4E5264D6CDB6AF6D684C1DEF46E45D9"
    ),
    "data/processed/phase13/finding_evidence.csv": (
        "DC2950E6BC40182AA2C54038F0183305BF9684BA36B8FC93DFFF9C95FCE2E0DA"
    ),
    "data/processed/phase14/peer_anomaly_results.csv": (
        "62A6BF45B2BF07FB16EF24EFEEBF2AF81DCB98CADFD7264E287B1EB70C66D9CC"
    ),
    "data/processed/phase15_dataset_remediation/stage_b/corrected_observations.csv": (
        "5E5C083C107C5162ED9A8990C4AE550BEF7F2EAA2BDBADAC6B8D352501BB2228"
    ),
    "data/processed/phase16_readiness/company_readiness.csv": (
        "F7F39EC886D024CF8E276AA11800E8F8B27F693D44933EAB5C5A2EB9B7F11682"
    ),
    "data/processed/phase17_experimental_evaluation/new_findings.csv": (
        "54CDAEF135346B8E1FB322F2A5B127A8F13BA09EB47159C88D41683F87A8A833"
    ),
    "data/processed/phase18_evidence_lineage/remediated_findings.csv": (
        "0B738929A70E8A4F5A6255EE12426B1B5DC7D8D81D961585D91413342BF16C5B"
    ),
    "data/processed/phase19_research_evaluation/finding_relationships.csv": (
        "D59651F1DA7BCC7A2D4D935EA9770392874674737848CC6D79EF792D5EFB32F3"
    ),
    "data/processed/expanded/companies.csv": (
        "65CFAD9D122E2D88A9A22C4BD42908DA04BEDFFAFAEA3B8BF57CEACE7E5B7E0E"
    ),
    "data/metadata/companies.csv": (
        "8A6E9181973EBCAE6AA1C57303E5E94C43BF48EF24F18E306B6538091152C2FB"
    ),
    "docs/research_report/company_inventory_authoritative.csv": (
        "541786BEB676E722BB4D2A32AF3599A38FB3DB6AAE0E264F92D3674DC267F189"
    ),
    "enterprise/prisma/schema.prisma": (
        "6114C8FA7AD908CFF5F9859E8373C1A22340DD0F2999134BB8C6BB281755A397"
    ),
}
