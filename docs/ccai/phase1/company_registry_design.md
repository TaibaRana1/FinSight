# Company Registry Design — Three Collections + Facade

**Status:** Design COMPLETE; facade scaffolding SAFE (read-only Python under `scripts/ccai/`); Enterprise/Prisma integration **DEFERRED**  
**Rule:** Do not merge the three collections into one physical company table.

---

## 1. Three collections (verified independently)

### 1.1 Research universe (34 companies)

| Attribute | Value |
| --- | --- |
| **Purpose** | Analytic shell for Phase 12B–19 detectors, eligibility, observations |
| **Authoritative source** | `data/processed/expanded/companies.csv` |
| **Supporting** | `phase15_.../corrected_company_inventory.csv`, `phase12b_reconciliation/canonical_capability_readiness.csv`, `docs/research_report/company_inventory_authoritative.csv` |
| **Identifier** | `company_id` = uppercase PSX `ticker` (redundant columns match) |
| **Tickers** | DGKC, FCCL, MLCF, KOHC, CHCC, ACPL, BWCL, LUCK, PIOC, POWER, NML, NCL, KTML, ILP, SFL, ANL, GATM, FML, KML, ADMM, SNGP, FFC, EFERT, FATIMA, HUBC, KAPCO, ATRL, NRL, PRL, SEARL, INDU, HCAR, SYS, NATF |
| **Metadata available** | name, sector/industry/peer_sector, PDF counts, observation counts, dataset_source (`phase6_baseline` \| `phase12a_expansion`) |
| **Suitable for** | **CCAI** (primary). Not Enterprise tenants. Not Mid-1. SYS also appears in Report Trust Mid-2 as a separate demo. |
| **Special cases** | **ADMM** shell (0 PDF, 0 obs, all detectors blocked). **PSO not included.** |

### 1.2 Metadata catalogue (20 companies)

| Attribute | Value |
| --- | --- |
| **Purpose** | Early cement+textile PDF collection / IR URL catalogue |
| **Authoritative source** | `data/metadata/companies.csv` + `data/psx_collection/company_catalog.json` |
| **Supporting** | `data/metadata/reports.csv` (103 report rows for these 20 only) |
| **Identifier** | `ticker` |
| **Tickers** | DGKC, FCCL, MLCF, KOHC, CHCC, ACPL, BWCL, LUCK, PIOC, POWER, NML, NCL, KTML, ILP, SFL, ANL, GATM, FML, KML, ADMM |
| **Relationship** | Strict **subset** of research universe 34 |
| **Suitable for** | Collection history / Report Trust PDF gathering provenance. **Not** proof of CCAI research readiness. |

### 1.3 Enterprise Prisma tenants

| Attribute | Value |
| --- | --- |
| **Purpose** | Ledger upload tenants + API tokens for Fraud & Transaction Intelligence |
| **Authoritative source** | `enterprise/prisma/schema.prisma` → `Company` |
| **Identifier** | `id` = `cuid()` (not PSX ticker) |
| **Fields** | `name`, `tokenHash`, timestamps, `uploads[]` |
| **Create path** | `POST /api/ledger/companies` → `createCompany(name)` |
| **Relationship to research** | **Orthogonal** — no automatic mapping to tickers |
| **Suitable for** | **Fraud & Transaction Intelligence** only |

---

## 2. Set algebra (critical)

```
metadata_20 ⊂ research_34
research_34 = metadata_20 ∪ {ATRL, EFERT, FATIMA, FFC, HCAR, HUBC, INDU, KAPCO, NATF, NRL, PRL, SEARL, SNGP, SYS}
JSON catalogs union = research_34 ∪ {PSO}   # 35 tickers in URL catalogues
PDF tickers on disk = (research_34 − {ADMM}) ∪ {PSO}   # 34 tickers with files; 127 PDFs
```

| Issuer | Metadata 20 | Research 34 | PDF on disk | CCAI analytic |
| --- | --- | --- | --- | --- |
| DGKC | yes | yes | yes | eligible per frozen gates |
| ADMM | yes | yes (shell) | **no** | **not usable** |
| PSO | no | **no** | yes | **catalogue-only** |
| SYS | no | yes | yes | CCAI + separate Mid-2 trust demo |

---

## 3. Identifier consistency assessment

| Question | Answer |
| --- | --- |
| Are research IDs consistent across Phase 13–19? | **Yes** — `company_id` / `ticker` uppercase PSX symbols |
| Do metadata tickers match research tickers? | **Yes** for the 20 overlap |
| Do Enterprise IDs match research? | **No** — cuid vs ticker; by design |
| Sector field naming | Inconsistent labels: `sector` (metadata) vs `industry` / `peer_sector` (expanded) — facade must expose both without collapsing |

---

## 4. Proposed registry facade (Phase 1 design)

### 4.1 Goals

- Expose company information **across lanes** without duplicating frozen research rows into Prisma.
- Carry availability flags for each intelligence lane.
- Never auto-promote quarantine/shell/catalogue-only issuers into research eligibility.

### 4.2 Proposed record shape (application DTO — not a Prisma model)

```json
{
  "company_id": "KOHC",
  "canonical_ticker": "KOHC",
  "display_name": "Kohat Cement Company Limited",
  "industry": "cement",
  "peer_sector": "cement",
  "reporting_bases_available": ["separate", "consolidated"],
  "reporting_periods_available": [2021, 2022, 2023, 2024, 2025],
  "data_source_provenance": {
    "collection_pilot_v1": true,
    "research_universe_v1": true,
    "pdf_on_disk": true,
    "dataset_source": "phase6_baseline"
  },
  "report_trust_available": false,
  "transaction_intelligence_available": false,
  "ccai_available": true,
  "ccai_flags": {
    "shell_only": false,
    "catalogue_only_pdf": false,
    "frozen_participate_peer": true,
    "frozen_participate_cross": true,
    "frozen_participate_historical": true,
    "frozen_participate_evidence": true,
    "phase17_experimental": false
  }
}
```

### 4.3 Availability flag semantics

| Flag | True when |
| --- | --- |
| `report_trust_available` | Issuer has an active Report Trust demo path (today: Mid-1 US tickers or Mid-2 SYS) — **not** inferred from metadata 20 alone |
| `transaction_intelligence_available` | A Prisma ledger tenant exists for this org **or** planted demo context applies — never inferred from PSX membership |
| `ccai_available` | In research universe **and** not shell-only **and** has Stage B usable observations (or explicit experimental overlay for ILP/LUCK Phase 17 rows) |

### 4.4 Non-goals / prohibitions

- Do not duplicate 34 research companies into Prisma `Company`.
- Do not treat metadata catalogue membership as research readiness.
- Do not treat Enterprise tenants as research-universe members.
- Do not change existing Enterprise company records.
- Do not rewrite `expanded/companies.csv` or readiness CSVs from the facade.
- Do not auto-promote ADMM, PSO, or quarantined LUCK rows.

---

## 5. Phase 1 implementation decision

| Option | Decision |
| --- | --- |
| Create `data/registry/company_registry.json` materialization | **Deferred** — would be derived data; safe later under `data/ccai/derived/` |
| Enterprise TypeScript facade + `/api/ccai/companies` | **Deferred** to Phase 2+ (requires API surface approval) |
| Prisma schema changes | **Forbidden** in Phase 1 |
| Read-only Python facade scaffolding | **Implemented** in `scripts/ccai/registry_facade.py` — joins existing CSVs in memory; write APIs raise |

### Why scaffolding is safe

- Read-only file I/O against frozen paths guarded by `scripts/ccai/readonly_guard.py`.
- No Flask/Next.js route registration.
- No Prisma writes.
- Unit tests assert frozen artefact hashes and write rejection.

---

## 6. Recommended Phase 2 integration sequence (not started)

1. Materialize versioned read model under `data/ccai/derived/company_registry_v1.json` from facade.
2. Add `GET /api/ccai/companies` reading that derived file (or streaming facade).
3. Keep Prisma `Company` untouched; optional future **explicit** mapping table only if product requires linking a tenant to a ticker.
