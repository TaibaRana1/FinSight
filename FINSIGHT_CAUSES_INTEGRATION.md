# FinSight Causes Integration (Milestone 2)

**Status:** Implemented — Cause Identification frozen outputs → FindingEnvelope → Dossier temporal / cause sections  
**Does not integrate:** CCAI, Enterprise Fraud  
**Does not re-run:** Phases 1–7 pipelines or SHA256 freezes

## 1. Causes data flow

```text
data/cause_identification/phase{1–6}/   (frozen, read-only)
        │
        ▼
PresentationDataService (Phase 7, existing)
        │
        ▼
adapters/cause_identification.py
        │
        ├── temporal_anomaly FindingEnvelope     (Phase 2 ANOMALOUS/WATCH only)
        └── cause_identification FindingEnvelope (Phase 5 suggested explanation + factors/impacts in extras)
        │
        ▼
dossier/assembler.py  → temporal_anomaly_findings + cause_identification_findings
        │
        ├── GET /api/dossier/<Tier-A ticker>
        └── GET /dossier?company=<ticker>
```

SYS Trust flow from Milestone 1 is unchanged. SYS is **outside** Cause Identification Tier A, so Causes findings are not fabricated onto the SYS dossier.

## 2. Artefacts consumed (read-only)

| Artefact | Role |
|---|---|
| `phase1/financial_change_results.json` | Observed YoY change context (via presentation join) |
| `phase2/anomaly_results.json` | Historical anomaly classification / score |
| `phase5/explanations.json` | Suggested explanations (primary presentation unit) |
| `phase5/explanation_*.csv` | Contributions, relationships, evidence rows |
| `phase6/interpretations.json` | Potential impacts (`causation_asserted=false`) |

Consumed through `cause_identification.phase7.presentation_data_service.get_service()` — same surface as `/api/causes`.

## 3. Adapter mapping

| Causes concept | Finding type | Notes |
|---|---|---|
| Phase 2 `ANOMALOUS` / `WATCH` | `temporal_anomaly` | Detected historical pattern only |
| Phase 5 explanation | `cause_identification` | Suggested explanation, not confirmed cause |
| Phase 3 contributions | `extras.possible_contributing_factors` | Possible factors |
| Phase 4 relationships | `extras.statistical_associations` | Association ≠ causation |
| Phase 6 impacts | `extras.potential_impacts` | Potential impact; not confirmed cause |
| Phase 1 change values | `observed_value` / `reference_value` | Copied current / previous |

Not emitted as `temporal_anomaly`: NORMAL / insufficient-history rows; Mid-2 claim checks.

## 4. Finding types used

- `temporal_anomaly`
- `cause_identification`

Statuses: `unresolved` (ANOMALOUS), `watch` (WATCH), `informational` (explanations).  
`confidence` is never invented. Existing `anomaly_score` is preserved only in `extras`.

## 5. Evidence mapping

Evidence references prefer stable IDs:

- `AID::…` anomaly ids  
- `EXP::…` explanation ids  
- Phase 5 evidence rows  
- Observation IDs from source references  

Absolute machine paths are reduced to repo-relative paths or filenames.

## 6. Module states

| Company | Causes state when artefacts present |
|---|---|
| Tier A (FCCL, KML, KOHC, KTML, MLCF, NCL, NML, SFL) | `completed_with_findings` (or `completed_no_findings` if empty after a successful run) |
| SYS / other non-Tier-A | `not_integrated` (outside Tier A coverage — not “completed with zero findings”) |
| Tier A lane enabled but artefacts missing | `integrated_not_run` |

## 7. Limitations

- Tier A only; no SYS Causes coverage.  
- Explanations are associative / mathematical templates — not confirmed business causes.  
- No LLM rewrite; no anomaly recalculation.  
- Metric IDs use Causes canonical names (e.g. `gross_profit`); not assumed equivalent to Mid-2 ratio ids.  
- CCAI / Enterprise still `not_integrated`.

## 8. Tests executed

```bash
cd scripts
python -m unittest platform_kernel.tests.test_kernel platform_kernel.tests.test_mid2_adapter platform_kernel.tests.test_dossier platform_kernel.tests.test_causes_adapter -q
python ../scripts/cause_identification/_verify_finalization.py
```

## 9. Future considerations

- Optional identity bridge if a company ever appears in both Trust and Causes lanes.  
- Milestone 3: CCAI peer findings as `peer_anomaly` without inventing peers for empty companies.
