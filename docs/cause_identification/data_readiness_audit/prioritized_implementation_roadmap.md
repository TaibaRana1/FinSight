# 15. Prioritized Implementation Roadmap

**Do not start Phase 5 / full product coding until CONDITIONAL GO conditions are accepted.**

## Sprint 0 — Scope lock (docs + contracts only)

1. Freeze alias map and excluded metrics (`trade_payables`, `selling_expenses`).  
2. Publish Tier A track list (one basis per company).  
3. Define `ChangeRecord` / `ContributionFactor` / `Explanation` JSON schemas.  
4. Accept “investigative signal ≠ proven cause” language.

## Sprint 1 — Eligibility + Change Detection

1. `EligibilityGate` over Stage B via existing observations service.  
2. Series builder (CUR, same basis, `analysis_value_pkr`).  
3. YoY absolute/% change with safe denominators.  
4. API: `/api/causes/eligibility`, `/api/causes/changes`.  
5. Minimal CCAI UI: company + basis + year pair.

## Sprint 2 — Contribution (IS target)

1. Additive PAT or operating-profit bridge from IS children.  
2. Residual + unexplained bucket.  
3. Factor typing (`direct_arithmetic` vs `correlated_only`).  
4. Evidence attach (observation_id, pdf path, page).

## Sprint 3 — Cross-statement investigation

1. Rev↔AR, Inv↔COS, Debt↔finance_cost, OCF↔WC-proxy (no AP).  
2. Optional read-only link to existing CCAI finding_id.  
3. ExplanationEngine full structured payload.

## Sprint 4 — Hardening

1. Multi-year trends; ratio deltas; revenue/asset scaling.  
2. Tests against Tier A goldens (no synthetic labels).  
3. Metrics dashboard for eligibility bands.

## Later (explicitly post-MVP)

1. User-upload → Mid normalize → cause engine.  
2. Trade-payables extraction project (new data).  
3. Broader company harvest only if eligibility expansion is a product goal.

## Explicit non-work

- Regenerating Phase 13–19  
- Modifying Phase 4 / 4.1 behavior beyond additive routes  
- Enterprise ledger integration for PSX statement causes  
- New Node.js analytics service
