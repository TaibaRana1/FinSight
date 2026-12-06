# Company Registry Reconciliation

**Audit only.** No research datasets or application code were modified.  
**Evidence date:** inspection of on-disk artefacts under `data/` and consumers under `scripts/`, `enterprise/`, `app.py`.

---

## 1. Why `data/metadata/companies.csv` has 20 companies

This file is an **early collection / pilot catalogue** for cement + textile issuers used during PSX PDF gathering.

| Fact | Evidence |
| --- | --- |
| Row count = 20 | File itself |
| Tickers | ACPL, ADMM, ANL, BWCL, CHCC, DGKC, FCCL, FML, GATM, ILP, KML, KOHC, KTML, LUCK, MLCF, NCL, NML, PIOC, POWER, SFL |
| Sectors | cement + textile only |
| Same 20 in JSON catalog | `data/psx_collection/company_catalog.json` (`dataset_version` 1.0.0, `companies` length 20) |

It records IR URLs, PSX DPS links, and collection status notes. It was **not** rewritten when Phase 12A expansion added other industries.

**Conclusion:** 20 = collection-wave-1 registry, not the research analytic universe.

---

## 2. Why the authoritative research inventory has 34

| Artefact | Count | Role |
| --- | ---: | --- |
| `data/processed/expanded/companies.csv` | **34** | Research universe used by Phase 15–17 runners |
| `data/processed/phase15_.../corrected_company_inventory.csv` | **34** | Stage B inventory (includes ADMM shell) |
| `data/processed/phase12b_reconciliation/canonical_capability_readiness.csv` | **34** | Detector eligibility freeze |

**14 issuers in expanded but not in metadata (20):**  
ATRL, EFERT, FATIMA, FFC, HCAR, HUBC, INDU, KAPCO, NATF, NRL, PRL, SEARL, SNGP, SYS  

These arrived via **company expansion** (`data/psx_collection/expansion_company_catalog.json` documents expansion phase; `data/raw/company_expansion/` and/or `data/raw/psx/` hold PDFs).

**Conclusion:** 34 = locked research shell used for eligibility and detectors. Metadata 20 is a **subset ancestor**, not a conflict in the same layer.

---

## 3. Why the PDF ticker set includes PSO

Filesystem walk of `data/raw/**/*.pdf` yields **34 tickers including PSO** and **excluding ADMM**.

| Set | Membership note |
| --- | --- |
| PDF tickers | Includes **PSO**; excludes **ADMM** |
| Expanded companies.csv | Includes **ADMM**; excludes **PSO** |

Stage B exclusion decision (`exclusion_decisions.csv`):

```text
EX_PSO_CATALOGUE_ONLY, PSO, catalogue_only_outcome_B, in_expanded_34=no,
observations=not_merged,
reason=expansion_gate_requires_revenue; BS/CF only in company_expansion extracts
```

Phase 16 readiness: PSO is **outside expanded 34**, catalogue-only, **not assessed** for detector participation because P&L/revenue gate failed.

**Conclusion:** PSO PDFs exist for collection/recovery work, but PSO was **deliberately not merged** into the 34-company analytic universe (no fabricated P&L).

---

## 4. Why ADMM appears as an inventory shell

Metadata and catalog include ADMM with `data_collection_status=manual_required` and notes that FY PDFs were not independently verified.

Stage B:

```text
EX_ADMM_SHELL, ADMM, retain_excluded_shell, in_expanded_34=yes, observations=0,
reason=no_local_annual_pdfs; no fabricated values, detectors=all_blocked
```

- ADMM is **in** the 34-row company table as a placeholder shell.  
- **0 observations**; all detector participate flags blocked.  
- Verification audits assert ADMM remains zero-obs and PSO remains outside the 34.

**Conclusion:** ADMM preserves a planned textile slot without inventing numbers; it is not a usable analytic issuer.

---

## 5. Which catalogue each application module uses

| Module | Company source | Uses Phase 13–19 universe? |
| --- | --- | --- |
| PSX collection scripts / metadata | `data/metadata/companies.csv`, `company_catalog.json` (20) | Collection only |
| Expansion catalog | `expansion_company_catalog.json` | Expansion planning |
| Phase 13–19 research runners | `expanded/companies.csv` + Stage B inventory + readiness CSV (34) | **Yes** |
| Enterprise Next.js | Prisma `Company` model (tenant for ledger tokens)—**not** PSX tickers | **No** |
| Enterprise Claims / SYS | Mid-2 SYS snapshot (`enterprise/src/lib/finsight/data/sys.ts`) | **No** (SYS demo) |
| Flask Mid-1 | Hardcoded `_MID1_COMPANIES` AAPL/MSFT/GOOGL | **No** |
| Flask Mid-2 | Final Iteration SYS pipeline | **No** |

**Grep evidence:** no `phase13` / `unified_findings` / `companies.csv` references under `enterprise/src`.

---

## 6. Impact on selection, filtering, reporting

| Surface | Impact |
| --- | --- |
| Research reports / Phase artefacts | Must cite **34 / eligibility subsets**, not metadata 20 |
| Collection tooling | Still correctly scoped to cement+textile pilot if pointed at metadata |
| Enterprise company picker | Ledger **tenant** companies—orthogonal; no PSX filter bug from 20 vs 34 |
| Mid-1 | US mega-cap demo tickers only |
| User-facing risk of confusion | **High if UI ever loads metadata 20 as “all FinSight companies”** without labelling the layer |

No current Enterprise feature was found that incorrectly filters Phase findings by the 20-company file (because Phase findings are not exposed in Enterprise yet).

---

## 7. Recommended authoritative company registry architecture

**Do not rewrite** frozen Phase 13–19 CSVs. Introduce a **new** registry layer for the app:

### Proposed: `data/registry/company_registry.json` (or DB table later)

One row per issuer with explicit layers:

| Field | Purpose |
| --- | --- |
| `company_id` | Canonical ticker |
| `layers.collection_pilot_v1` | true if in metadata 20 |
| `layers.research_universe_v1` | true if in expanded 34 |
| `layers.pdf_on_disk` | true if raw PDF exists |
| `layers.analytic_usable` | Stage B usable flag |
| `layers.shell_only` | e.g. ADMM |
| `layers.catalogue_only_pdf` | e.g. PSO |
| `eligibility.peer/cross/hist/evidence` | from frozen readiness (read-only join) |
| `experimental_promotions` | Phase 17 overlay flags |

### API contract

- `GET /api/ccai/companies` → research universe with layer flags.  
- Never silently union PDF-only PSO into analytic endpoints.  
- Never treat ADMM as selectable for detectors.

### Ownership

| Layer | Owner | Mutability |
| --- | --- | --- |
| Frozen readiness / findings | Research artefacts | Immutable |
| Registry facade | Integration service | Additive versioning |
| Metadata 20 | Collection history | Archive / deprecate for app use |

This reconciles 20 vs 34 vs PDF membership **without modifying** existing research datasets.
