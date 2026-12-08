# FinSight — Phase 1: Controlled Trust-Only Company Expansion

**Status:** PASS  
**Date:** 2026-03-08  
**Companion:** `PHASE1_TRUST_ONLY_INTEGRATION.json`  
**Principle:** Expand company coverage, not research claims.

---

## 1. Companies integrated

All 8 audit-approved Trust-only companies are now selectable in the dossier catalog and assemble via the existing generalized Mid-2 adapter:

| Company | Display name | Default period | Trust findings | Causes | CCAI | Coverage |
|---|---|---|---|---|---|---|
| HCAR | Honda Atlas Cars (Pakistan) Limited | FY2024 | 28 | not_integrated | not_integrated | trust_only |
| HUBC | The Hub Power Company Limited | FY2024 | 24 | not_integrated | not_integrated | trust_only |
| ILP | Interloop Limited | FY2025 | 28 | not_integrated | not_integrated | trust_only |
| INDU | Indus Motor Company Limited | FY2024 | 24 | not_integrated | not_integrated | trust_only |
| KAPCO | Kot Addu Power Company Limited | FY2023 | 28 | not_integrated | not_integrated | trust_only |
| LUCK | Lucky Cement Limited | FY2024 | 16 | not_integrated | not_integrated | trust_only |
| PRL | Pakistan Refinery Limited | FY2024 | 11 | not_integrated | not_integrated | trust_only |
| SEARL | The Searle Company Limited | FY2024 | 23 | not_integrated | not_integrated | trust_only |

Catalogue size: **9 → 17** (no duplicates).

---

## 2. Files modified

| File | Change |
|---|---|
| `data/platform/company_registry.json` | Registry v4; added 8 Trust-only companies with `mid2_trust=true`, Causes/CCAI lanes off, gold periods, basis |
| `scripts/platform_kernel/dossier/service.py` | Catalog `coverage_class` (`trust_only` / `complete` / `partial` / `unsupported`) |
| `scripts/platform_kernel/dossier/presentation.py` | Generalized SYS-hardcoded Trust-only honesty messaging to lane/module-derived Trust-only coverage |
| `scripts/platform_kernel/dossier/assembler.py` | Generalized Trust-only limitation text from SYS-only to registry lane Trust-only |
| `static/dossier/dossier-app.js` | Catalog picker shows `[Trust-only]` for `coverage_class=trust_only` |
| `scripts/platform_kernel/tests/test_phase1_trust_only_integration.py` | **New** Phase 1 regression suite (14 tests) |
| `PHASE1_TRUST_ONLY_INTEGRATION_REPORT.md` | This report |
| `PHASE1_TRUST_ONLY_INTEGRATION.json` | Machine-readable results |

**Not modified:** Mid-2 / Causes / CCAI research engines, frozen artefacts, verification rules, scoring, SYS/KOHC research outputs.

---

## 3. Adapter and registry changes

- **No new company-specific adapters.** All 8 companies flow through existing `adapt_mid2_trust` / `data/companies/<T>/<FY>/` path scheme.
- Registry entries mirror SYS Trust-only lane pattern:
  - `mid2_trust: true`
  - `cause_identification: false`
  - `ccai: false`
  - `enterprise_fraud: false`
- Default Trust period prefers FY2025 when present (ILP); otherwise latest gold year (matches existing `default_trust_period`).
- Identity, fiscal year, reporting basis, finding IDs, claim IDs, evidence references, confidence/verification statuses preserved from Mid-2 gold.

---

## 4. Coverage representation

Existing conventions reused:

- Module states: Trust `completed_with_findings`; Causes/CCAI `not_integrated`.
- Presentation `research_coverage.trust_only = true`.
- Catalog `coverage_class = "trust_only"`.
- UI picker suffix: `[Trust-only]`.
- Trust-only gap notes: missing modules are coverage facts, **not** financial conclusions.
- No fabricated Causes/CCAI findings, peer/industry scenarios, or cross-module relationships.

Overall dossier coverage for these companies is **partial** (Trust available; Causes/CCAI not integrated).

---

## 5. Evidence validation results

For each Phase 1 company:

- FindingEnvelopes validate via kernel `validate_finding`.
- Evidence references retain `evidence_id` + `kind`; claim/verification rows retain `source` provenance (and page refs where present in gold).
- Company IDs, reporting periods, and default bases match registry/eligibility.
- Double-build determinism: identical finding IDs, ordering/statuses, and SHA-256 payload hashes.
- No fabricated findings introduced.

See per-company `evidence_validation` and `determinism_hash_sha256` in `PHASE1_TRUST_ONLY_INTEGRATION.json`.

---

## 6. Control companies preserved

| Control | Result |
|---|---|
| SYS | Still Trust-only; 33 Trust findings; Causes/CCAI `not_integrated` |
| KOHC | Still multi-module; 61 findings; CCAI peer **16/16 attenuated** (`evidence_available=False`); not upgraded to supported |

---

## 7. Test results

| Suite | Result |
|---|---|
| Prior baseline | **169/169** |
| Phase 1 focused (`test_phase1_trust_only_integration`) | **14/14** |
| Full `scripts/platform_kernel/tests` | **183/183** |

Existing coverage intact; new tests increase total without weakening prior checks.

Coverage areas in new tests: catalog/API, Trust envelopes, evidence provenance, Trust-only interpretation honesty, SYS/KOHC regression, determinism.

---

## 8. Remaining limitations

- Causes and CCAI remain **not integrated** for these 8 companies (no Tier A Causes research; 0 CCAI anomaly rows in audit).
- Wave 2 (10 Trust+CCAI partial companies) and Mid-2-excluded six are **out of scope** for Phase 1.
- Trust finding counts reflect existing Mid-2 gold density (e.g. PRL 11, LUCK 16) — not re-researched.
- Presentation honesty is coverage-accurate; analysts must not treat missing modules as clean-bill or fraud-absence signals.

---

## 9. Acceptance checklist

- [x] All 8 companies load successfully  
- [x] All 8 explicitly labeled Trust-only  
- [x] Existing Mid-2 gold reused without research modification  
- [x] Evidence provenance preserved  
- [x] Missing modules represented honestly (`not_integrated`)  
- [x] SYS and KOHC unchanged (incl. KOHC 16/16 attenuated peers)  
- [x] Existing tests pass; new tests added (169 → 183)  
- [x] No unrelated production / research-engine changes  
