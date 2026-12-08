# FinSight — Multi-Company Research Integration Feasibility Audit

**Mode:** READ-ONLY (no production changes, no frozen-research regeneration)  
**Date:** 2026-03-08  
**Companion machine-readable matrix:** `MULTI_COMPANY_INTEGRATION_AUDIT.json`

---

## Executive answer

| Question | Answer (evidence-based) |
|---|---|
| How many **additional** companies can be integrated **today** from existing, valid research artefacts? | **Up to 18** Mid-2-eligible companies beyond the current 9, as **Trust-only** (or Trust + optional CCAI partial) dossiers — **engineering/registry work only**, no new Mid-2 gold runs. |
| How many **additional COMPLETE** (Trust + Causes + CCAI) dossiers can be added today? | **0.** Causes Phase 1–7 frozen outputs cover only the current Tier A eight (`FCCL, KML, KOHC, KTML, MLCF, NCL, NML, SFL`). |
| How many require **new research** before a trustworthy multi-module dossier? | **All non–Tier-A companies** need new **Causes** research for triad completeness. **6 Mid-2-excluded** names lack usable Trust gold. Several Tier A CCAI lanes are heavily **attenuated** (keep disclosed; do not upgrade). |

**Controls retained:** SYS = Trust-only control; KOHC = multi-module reference with **16/16 CCAI findings attenuated**.

---

## 1. Company sources inspected

| Source | What it governs | Observed size |
|---|---|---|
| `/api/companies/eligible` → `mid2_web.eligible_companies()` | Mid-2 report/verification eligibility | **27 eligible**, **6 excluded**, 33 total registry |
| `/api/dossier/companies` → `dossier_catalog()` | Dossier picker | **9** (`dossier_supported=true` for all 9) |
| `data/platform/company_registry.json` | Kernel identity + lanes | **9** companies |
| Mid-2 gold under `FinSight Final iteration/data/companies/<T>/<FY>/` (+ SYS legacy gold) | Trust artefacts | Required keys: metrics, claims, cleaned, verification |
| `data/cause_identification/phase{1,2,5,6}/…` | Causes frozen research | Artefacts **present**; companies in Phase 2 anomalies: **8 Tier A** |
| `data/processed/phase14/peer_anomaly_results.csv` (via `ccai.paths`) | CCAI peer anomalies | Artefact **present**; `is_anomaly=yes` companies: **22** tickers |
| Adapters | `mid2_sys_trust`, `cause_identification`, `ccai_peer` | All gate on `require_company` / registry lanes |
| FindingEnvelope / validation | Kernel schemas | Unchanged; audit did not regenerate research |

### Mid-2 eligible (27)

`ACPL, ANL, ATRL, BWCL, DGKC, FATIMA, FCCL, FML, GATM, HCAR, HUBC, ILP, INDU, KAPCO, KML, KOHC, KTML, LUCK, MLCF, NCL, NML, PIOC, POWER, PRL, SEARL, SFL, SYS`

### Mid-2 excluded (6) — incomplete / invalid Trust inputs

`CHCC, EFERT, FFC, NATF, NRL, SNGP` (missing revenue/NI and/or unit conflicts in Stage B)

### Current dossier (9)

`SYS` (Trust-only) + Tier A eight: `FCCL, KML, KOHC, KTML, MLCF, NCL, NML, SFL`

---

## 2. Complete company coverage matrix

Legend: **Trust gold** = required Mid-2 files present for ≥1 FY; **Causes frozen** = Phase 2 anomaly rows; **CCAI anom** = Phase 14 `is_anomaly=yes` rows; **Integrated** = builds via `build_company_dossier` today.

| Company | Mid-2 eligible | Trust gold (periods) | Causes frozen | CCAI anom | In registry | Dossier now | Category | Notes |
|---|---|---|---|---|---|---|---|---|
| SYS | Y | Y (FY2023–25; legacy FY2025) | 0 | 0 | Y | Y | **C Trust-only** | Control |
| FCCL | Y | Y (FY22–25) | 53 | 2 | Y | Y | **A Complete** | CCAI 2/2 attenuated |
| KML | Y | Y (FY21–25) | 54 | 15 | Y | Y | **A Complete** | CCAI 15/15 attenuated |
| KOHC | Y | Y (FY21–25) | 47 | 16 | Y | Y | **A Complete** | CCAI **16/16 attenuated** (reference) |
| KTML | Y | Y (FY21–25) | 60 | 22 | Y | Y | **A Complete** | CCAI 3/22 attenuated |
| MLCF | Y | Y (FY21–25) | 52 | 5 | Y | Y | **A Complete** | CCAI 5/5 attenuated |
| NCL | Y | Y (FY21–25) | 60 | 32 | Y | Y | **A Complete** | CCAI 14/32 attenuated |
| NML | Y | Y (FY21–25) | 60 | 13 | Y | Y | **A Complete** | CCAI 5/13 attenuated |
| SFL | Y | Y (FY21–25) | 56 | 16 | Y | Y | **A Complete** | CCAI 11/16 attenuated |
| HCAR | Y | Y (FY23–24) | 0 | 0 | N | N | **C Trust-only** | Least-effort expansion |
| HUBC | Y | Y (FY24) | 0 | 0 | N | N | **C Trust-only** | Least-effort expansion |
| ILP | Y | Y (FY21–23,25) | 0 | 0 | N | N | **C Trust-only** | Least-effort expansion |
| INDU | Y | Y (FY24) | 0 | 0 | N | N | **C Trust-only** | Least-effort expansion |
| KAPCO | Y | Y (FY22–23) | 0 | 0 | N | N | **C Trust-only** | Least-effort expansion |
| LUCK | Y | Y (FY21–24) | 0 | 0 | N | N | **C Trust-only** | Least-effort expansion |
| PRL | Y | Y (FY24) | 0 | 0 | N | N | **C Trust-only** | Least-effort expansion |
| SEARL | Y | Y (FY23–24) | 0 | 0 | N | N | **C Trust-only** | Least-effort expansion |
| ACPL | Y | Y (FY23) | 0 | 1 | N | N | **D / Partial-capable** | Trust+CCAI possible; no Causes |
| ANL | Y | Y (FY21–22) | 0 | 7 | N | N | **D / Partial-capable** | Trust+CCAI; no Causes |
| ATRL | Y | Y (FY22–24) | 0 | 1 | N | N | **D / Partial-capable** | Trust+CCAI; no Causes |
| BWCL | Y | Y (FY22–25) | 0 | 7 | N | N | **D / Partial-capable** | Trust+CCAI; no Causes |
| DGKC | Y | Y (FY22–23,25) | 0 | 10 | N | N | **D / Partial-capable** | Trust+CCAI; no Causes |
| FATIMA | Y | Y (FY23–25) | 0 | 2 | N | N | **D / Partial-capable** | Trust+CCAI; no Causes |
| FML | Y | Y (FY25) | 0 | 1 | N | N | **D / Partial-capable** | Trust+CCAI; no Causes |
| GATM | Y | Y (FY23,25) | 0 | 7 | N | N | **D / Partial-capable** | Trust+CCAI; no Causes |
| PIOC | Y | Y (FY22–25) | 0 | 5 | N | N | **D / Partial-capable** | Trust+CCAI; no Causes |
| POWER | Y | Y (FY22–24) | 0 | 9 | N | N | **D / Partial-capable** | Trust+CCAI; no Causes |
| CHCC | N | N | 0 | 1 | N | N | **E / research** | Excluded Mid-2; CCAI only |
| EFERT | N | N | 0 | 3 | N | N | **E / research** | Excluded Mid-2; CCAI only |
| FFC | N | N | 0 | 1 | N | N | **E / research** | Excluded Mid-2; CCAI only |
| NRL | N | N | 0 | 1 | N | N | **E / research** | Excluded Mid-2; CCAI only |
| NATF | N | N | 0 | 0 | N | N | **E Not-ready** | Excluded; no usable artefacts |
| SNGP | N | N | 0 | 0 | N | N | **E Not-ready** | Excluded; no usable artefacts |

Full field-level detail (file presence, adapt attempts, dossier smoke): see `MULTI_COMPANY_INTEGRATION_AUDIT.json`.

### Dossier smoke (current 9) — all OK

| Company | Findings | Trust | Causes | CCAI |
|---|---|---|---|---|
| SYS | 33 | 33 | not_integrated | not_integrated |
| FCCL | 41 | 29 | 10 | 2 |
| KML | 69 | 28 | 26 | 15 |
| KOHC | 61 | 31 | 14 | 16 |
| KTML | 72 | 28 | 22 | 22 |
| MLCF | 58 | 29 | 24 | 5 |
| NCL | 66 | 28 | 6 | 32 |
| NML | 61 | 28 | 20 | 13 |
| SFL | 66 | 28 | 22 | 16 |

---

## 3. Evidence quality validation

### What was verified (read-only)

- **Empty dirs not counted:** Trust “usable” requires all of `metrics`, `claims`, `cleaned`, `verification` files present (`mid2_artefacts_available_for`).
- **Spot-check:** LUCK/FY2024, HCAR/FY2024, DGKC/FY2025 — all required + independent verification + report.txt present on disk.
- **Causes:** Phase 2 JSON has 442 anomaly rows across **only** Tier A eight; required Phase 1/2/5/6 artefacts exist (`causes_artefacts_available=True`).
- **CCAI:** Phase 14 CSV present; adapter emits `evidence_available=False` attenuation without upgrading (KOHC 16/16; FCCL/KML/MLCF fully attenuated; KTML/NCL/NML/SFL mixed).
- **No synthetic findings** introduced by this audit; frozen files not rewritten.
- **Identifier alignment:** Mid-2 / Causes / CCAI use PSX tickers; kernel `require_company` rejects non-registry tickers (adapt attempts return `not_in_platform_registry`).
- **Definition guard preserved:** Mid-2 D/E ≠ CCAI peer D/E remains adapter/synthesis policy (not re-audited as a change).

### Limits of this audit

- Did not re-parse every PDF page for all 27 companies (would be a research re-run). Eligibility + on-disk gold + adapter gates are the binding feasibility signals.
- CCAI observation-linkage quality varies by company; attenuation must remain visible in any expansion.

---

## 4. Integration blockers (engineering vs research)

| Blocker | Type | Who it blocks | Evidence |
|---|---|---|---|
| Not in `company_registry.json` | **Engineering** | All 18 eligible non-dossier companies | `adapt_mid2_trust` → `not_in_platform_registry` |
| `lanes.cause_identification=false` / no Phase 2 rows | **Research** (for triad) | Any non–Tier-A | Causes companies set = 8 only |
| `lanes.ccai` + `require_company` | **Engineering** | Non-registry firms with Phase 14 rows | `ccai_peer.py` status/adapt gates |
| Hardcoded `TIER_A_CCAI` frozenset | **Engineering** (cleanup) | Documents Tier A intent | Present in `ccai_peer.py` (lane gate is primary) |
| Mid-2 exclusion (missing NI/revenue, unit conflicts) | **Research / data quality** | CHCC, EFERT, FFC, NATF, NRL, SNGP | `/api/companies/eligible` excluded payload |
| Fully attenuated peer packs | **Evidence limitation** (not missing module) | FCCL, KML, KOHC, MLCF (and partial others) | Adapter extras; do not upgrade |

**Distinguish:** Adding LUCK as Trust-only is an **engineering** task (registry + catalog). Adding LUCK as Trust+Causes+CCAI requires **new Causes research** (and CCAI already has **0** anomaly rows for LUCK).

---

## 5. Expansion candidate classes

### A. COMPLETE — Trust + Causes + CCAI with artefacts (already integrated)

`FCCL, KML, KOHC, KTML, MLCF, NCL, NML, SFL` — **8** (no additional today).

### B. PARTIAL — two usable lanes after wiring (Trust gold + CCAI frozen; **no Causes**)

`ACPL, ANL, ATRL, BWCL, DGKC, FATIMA, FML, GATM, PIOC, POWER` — **10**  
→ Eligible for **B_PARTIAL** dossiers only after registry + honest missing-Causes limitations. Not triad-complete.

### C. TRUST-ONLY — valid Mid-2 gold, no Causes/CCAI research

**Already:** `SYS`  
**Expandable with least effort:** `HCAR, HUBC, ILP, INDU, KAPCO, LUCK, PRL, SEARL` — **8**

### D. RESEARCH-READY / incomplete

- Mid-2 excluded but CCAI anomaly rows exist: `CHCC, EFERT, FFC, NRL` — need Trust gold repair/new runs before Trust dossier.  
- Partial-capable (B) companies also need Causes research for class A.

### E. NOT-READY

`NATF, SNGP` (and any year still excluded for the six Mid-2 failures).

### Least engineering effort (recommended first wave)

1. **Wave 1 (Trust-only like SYS):** 8 companies in class C above — registry entries + `mid2_trust` lane + dossier catalog.  
2. **Wave 2 (Partial Trust+CCAI):** 10 class B companies — registry + `ccai` lane + explicit “Causes not integrated”.  
3. **Wave 3 (new research):** Causes runs for priority tickers; Mid-2 repairs for excluded set; peer evidence linkage for attenuated Tier A.

---

## 6. Adapter generalization assessment

| Adapter | Already generalized? | Remaining company-specific coupling |
|---|---|---|
| `mid2_sys_trust` | **Yes** — `data/companies/<T>/<FY>/` path scheme; SYS legacy gold special-case only | Still requires registry membership |
| `cause_identification` | Reads shared frozen Phase 1–6 via presentation service | Lane gate; research coverage is Tier A only (not an adapter clone issue) |
| `ccai_peer` | Reads shared Phase 14 CSV | `require_company`; skips unknown tickers; `TIER_A_CCAI` frozenset documents intent |

### Reusable changes (recommendations — not implemented)

1. Extend `company_registry.json` via a reviewed template (periods, basis, lanes) — **do not** copy adapter modules per company.  
2. Drive CCAI eligibility from registry `lanes.ccai` + artefact presence; keep `TIER_A_CCAI` as documentation or derive it from registry.  
3. Keep SYS Trust-only and missing-module honesty paths as the template for Wave 1.  
4. Preserve deterministic FindingEnvelope ID schemes already used by adapters.  
5. Never auto-add all Mid-2 eligible tickers without per-company gold + evidence checks.

---

## 7. Phased expansion plan

1. **Generalize Trust catalog** — register Wave 1 (8 Trust-only) with verified gold periods; SYS remains control.  
2. **Optional Partial CCAI** — Wave 2 (10) with Causes marked `not_integrated`; do not invent Causes findings.  
3. **Cross-module consistency tests** — company_id/period/basis; Mid-2 D/E ≠ CCAI D/E; attenuation preserved.  
4. **Catalog UX** — expose coverage badges: Trust-only / Partial / Complete (already partially implied by lanes).  
5. **New research backlog** — Causes for Wave 2 priorities; Mid-2 repair for CHCC/EFERT/FFC/NRL/NATF/SNGP; peer linkage improvement for KOHC/FCCL/KML/MLCF attenuation.

---

## 8. Risks, limitations, test requirements

### Risks

- Treating Mid-2 eligibility as dossier readiness (false — 27 ≠ 9).  
- Opening CCAI for non-registry firms without attenuation disclosure.  
- Claiming “complete” dossiers where Causes research does not exist.  
- Diluting KOHC reference narrative if attenuation is hidden.

### Limitations

- Causes Tier A is a fixed research cohort (8).  
- Peer evidence completeness uneven across Tier A.  
- Excluded Mid-2 firms blocked by source/unit integrity, not by dossier UI.

### Test requirements (when implementation is approved)

- Registry + Trust adapt for each Wave 1 ticker (finding counts > 0; no Causes/CCAI fabrication).  
- SYS regression unchanged (33 Trust; Causes/CCAI not_integrated).  
- KOHC regression unchanged (61; CCAI attenuated flags remain).  
- Wave 2: CCAI findings only when Phase 14 rows exist; Causes section unavailable ≠ zero-anomaly claim.  
- Determinism double-build; no frozen artefact writes in CI.

---

## Final conclusion

**Today, using existing valid artefacts only:**

- **0** additional **Complete** (Trust+Causes+CCAI) companies.  
- **18** additional Mid-2-eligible companies have **usable Trust gold on disk** and can enter the dossier after **registry/engineering** work:  
  - **8** as clean **Trust-only** (HCAR, HUBC, ILP, INDU, KAPCO, LUCK, PRL, SEARL)  
  - **10** as **Partial** Trust (+ frozen CCAI, no Causes) if CCAI lanes are opened carefully  
- **6** Mid-2-excluded companies need **data/Trust research repair** before Trust integration.  
- **Any** expansion to true triad coverage outside the current 8 Causes companies requires **new Causes research runs**.

Do **not** automatically include all ~27 Mid-2 eligible companies in the dossier. Expand by explicit coverage class, with SYS and KOHC retained as controls.
