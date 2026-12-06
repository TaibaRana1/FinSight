# Registry Integration Report

**Status:** COMPLETE

---

## 1. Three collections preserved

| Collection | Count | Source | Role in registry |
| --- | ---: | --- | --- |
| Research universe | **34** | `data/processed/expanded/companies.csv` | `layers.research_universe_v1=true` |
| Metadata catalogue | **20** | `data/metadata/companies.csv` | `layers.collection_pilot_v1=true` (subset flag) |
| Enterprise Prisma tenants | DB-local cuid rows | `enterprise/prisma/schema.prisma` | **Never auto-joined**; only via explicit map |

Derived registry rows also include catalogue-only **PSO** for transparency (`research_universe_v1=false`, `ccai_available=false`).

---

## 2. Derived registry fields

Each company record in `company_registry_v1.json` exposes:

- `company_id`, `canonical_ticker`, `display_name`, `industry`, `peer_sector`
- `reporting_periods_available`, `reporting_bases_available` (from Stage B observations)
- Availability: `ccai_available`, `report_trust_available`, `transaction_intelligence_available`
- Provenance / layers / `ccai_flags`
- `enterprise_tenant_association.status` = `mapped` | `unmapped`

---

## 3. Enterprise mapping policy

File: `data/ccai/config/explicit_tenant_ticker_map.json`

```json
{ "mappings": [] }
```

Rules enforced:

- No name-based auto matching
- Unmapped companies remain `unmapped`
- `transaction_intelligence_available` is true **only** when an explicit mapping exists
- Phase 2 ships with **0** mappings

---

## 4. Exclusions / non-promotion

| Company | Status |
| --- | --- |
| ADMM | Shell-only; `ccai_available=false` |
| PSO | Catalogue-only PDF; not in research universe; `ccai_available=false` |
| Quarantined LUCK revenue rows | Remain quarantined in observation store; not “fixed” by registry |

---

## 5. Generation

```text
python scripts/ccai/generate_derived.py
```

Deterministic (`json.dumps(..., sort_keys=True)`; no wall-clock in payload). Re-run yields identical registry bytes when sources unchanged.
