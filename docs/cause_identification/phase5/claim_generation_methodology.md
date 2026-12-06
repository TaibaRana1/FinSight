# 4. Claim Generation Methodology

Claims are fixed templates. Each claim stores:

- `claim_id`, `claim_text`, `claim_classification`
- `supporting_evidence_ids`, `evidence_type`, `evidence_strength`
- `contradictory_evidence_ids`, `limitation_description`

## Claim families

| ID pattern | Purpose |
|---|---|
| `::C01` | Observed anomaly movement (Phase 2 + Phase 1) |
| `::C02` | Phase 3 contribution stance |
| `::C03-*` | Component signed contributions |
| `::C04-*` | Phase 4 relationship context |
| `::C05-*` | Explicit conflicts |
| `::C06` | Meta classification disclaimer |

## Language rules

- Association claims always state they do **not** prove causation  
- Partial claims forbid “complete identity” wording  
- Forbidden: payment failure, collection guilt, fraud, liquidity distress as asserted facts  
- Percentage text uses the negative-prior / zero-prior withhold safeguard  
