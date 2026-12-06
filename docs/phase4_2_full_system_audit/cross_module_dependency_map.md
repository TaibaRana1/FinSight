# 3. Cross-Module Dependency Map

## Runtime dependencies

```mermaid
flowchart LR
  Flask[app.py]
  Mid1[finsight_mid1part]
  Mid2W[mid2_web / mid2_actions]
  Mid2D[FinSight Final iteration]
  CCAI[scripts/ccai]
  Ent[enterprise Next]
  Prisma[(Prisma SQLite)]
  Frozen[data/processed phase13-19]

  Flask --> Mid1
  Flask --> Mid2W
  Flask --> CCAI
  Mid2W --> Mid2D
  CCAI --> Frozen
  Ent --> Prisma
  Ent -.->|optional link only| Flask
  Flask -.->|optional FINSIGHT_ENTERPRISE_ORIGIN| Ent
```

Solid arrows = code/data dependency. Dashed = navigation / env URL only.

## Identity consistency

| Identifier space | Used by | Consistent with others? |
|---|---|---|
| US tickers AAPL/MSFT/GOOGL | Mid-1 | **No** overlap with CCAI PSX universe |
| SYS | Mid-2 Report Trust | CCAI registry includes SYS (`report_trust_available`); not Enterprise tenant by default |
| PSX `company_id` tickers | CCAI / Phase research | Primary CCAI key |
| Prisma `Company.id` | Enterprise ledger | **Unmapped** — `explicit_tenant_ticker_map.json` empty |

**Verdict:** Identifiers are **lane-local**. Soft link only for SYS Mid-2 ↔ CCAI flag.

## Financial year / basis / metrics

| Concern | Finding |
|---|---|
| Years | Mid-1 periods from store; Mid-2 fixed FY2025; CCAI years from Stage B / findings CSVs — **not synchronized** |
| Reporting bases | CCAI enforces basis filters + compare shared bases; Mid-2 dual-basis ratios exist for SYS; Enterprise ledger largely **basis-agnostic** |
| Metric definitions | Mid-1/Mid-2 ratio names differ slightly from Phase research standardized metrics; CCAI Stage B uses research metric vocabulary (`revenue`, `total_assets`, …) |
| Evidence traceability | Mid: fact store citations; Mid-2: cleaned+metrics index; CCAI: OID + PDF allowlist; Enterprise: finding evidence IDs in agents — **separate provenance models** |

## Findings duplication / merge risk

| Risk | Status |
|---|---|
| Merging Phase 13+14+17 into one unique total | **Guarded** in CCAI UI/API |
| Enterprise findings vs CCAI findings | **Never merged** (different engines) |
| Mid claim verification vs CCAI anomalies | **Independent** |
| Ambiguous finding IDs across corpora | API supports 409; live count currently **0** ambiguous |

## Independence (required for demo)

| Module | Can run alone? | Evidence |
|---|---|---|
| Mid-1 | Yes (with AAPL sample) | Flask `/mid1` + sample fixture |
| Mid-2 | Yes (gold files present) | `/api/mid2/status` 200, bundle load |
| Enterprise | Yes (planted mode) | Auto-run planted analysis on load |
| CCAI | Yes (derived + frozen present) | `/api/ccai/health` + SPA |

## Architectural duplication

1. **Two Flask UIs + Streamlit** for Mid-1/Mid-2 (Streamlit Mid-2 lags independent-verification split).  
2. **Multiple “trust/risk” scores** with different meanings (claim support vs 70/20/10 risk vs CCAI severity heuristic).  
3. **Three auth stories** (none production): Mid none; CCAI role header; Enterprise role + ledger Bearer.  
4. **Offline phase detectors** vs **Enterprise live detectors** — intentional dual research/product tracks, but easy to confuse in FYP narrative.
