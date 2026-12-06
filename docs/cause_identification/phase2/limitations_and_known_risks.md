# 11. Limitations and Known Risks

1. **Short histories** — ~51% of records are INSUFFICIENT_HISTORY; anomaly claims are sparse by design.
2. **Company-only baselines** — no peer/industry pooling in Phase 2.
3. **MAD floors** — prevent over-flagging stable series but may slightly reduce sensitivity to tiny structural shifts.
4. **Inflation / structural breaks** — not explicitly modelled; multi-year Pakistan inflation can look “large” in PKR levels while % history absorbs some of it.
5. **Interpretation notes ≠ conclusions** — statistical class does not prove collection failure, fraud, or distress.
6. **No restatement repair** — Phase 1 CUR values used as stored.
7. **Dual-basis issuers** — only audit-approved default tracks.
8. **Phase 3 not implemented** — flags are inputs to future contribution analysis, not causes.

## Risks if misused

- Treating WATCH as confirmed anomaly
- Treating ANOMALOUS as proven fraud/cause
- Re-running Phase 1 and breaking the freeze manifest
