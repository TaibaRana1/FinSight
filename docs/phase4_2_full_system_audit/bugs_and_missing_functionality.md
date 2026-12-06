# 8. Bugs and Missing Functionality

Severity for **demo readiness**, not production CVE ranking.

## CRITICAL (demo-breaking)

None observed when gold Mid-2 files, CCAI derived artefacts, and Enterprise planted mode are present. CCAI regression **81/81** green.

## HIGH

| ID | Issue | Evidence |
|---|---|---|
| H-RT1 | Mid-1 “three companies” overstates offline readiness | Only AAPL sample on disk |
| H-RT2 | Mid-2 is primarily a gold viewer | `mid2_web` docstring; no live pipeline on load |
| H-ENT1 | Ledger graph cannot emit planted-style cycle/shared/RP findings | `orchestrator.resolveGraph` filters those types |
| H-ID1 | No unified company identity across lanes | Empty tenant↔ticker map |
| H-AUTH | Simulated auth only | CCAI + Enterprise |

## MEDIUM

| ID | Issue | Evidence |
|---|---|---|
| M-RT1 | FinQA `dataset/` largely missing | `finqa` depends on cached AAPL |
| M-RT2 | Mid-2 sample PDF list empty | `list_sample_pdfs()` → 0 |
| M-RT3 | Live Mid-2 demo-error flattens independent/generation split until reset | `mid2_actions._ui_rows_from_verification` |
| M-ENT1 | JSON ledger as **file** not supported | `parseLedgerFile` csv/xlsx only |
| M-ENT2 | Smart Audit “package” is checklist/event, not downloadable archive | `smartaudit.tsx` / README |
| M-CCAI1 | Phase 14 121 findings lack OIDs | Historical; documented 4.1 |
| M-CCAI2 | Browser E2E still thin | API/static tests only |
| M-NAV | Enterprise↔CCAI links require env vars | Easy to miss in demo |

## LOW

| ID | Issue |
|---|---|
| L1 | Streamlit Mid-2 lags Flask independent-verification UX |
| L2 | `GET /api` Hello World leftover |
| L3 | Multiple “trust/risk” vocabulary collisions across modules |
| L4 | CCAI LOW leftovers (dead loop, dual evidence shapes) from prior audit |

## Misleading UX risks (call out in viva)

1. Labelling Mid KPI as “trust” without always showing “claim support rate”.  
2. Planted Enterprise graph stories vs ledger-mode capabilities.  
3. Implying CCAI is live fraud detection rather than research explorer.
