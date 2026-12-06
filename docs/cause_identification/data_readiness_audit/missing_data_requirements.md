# 13. Missing Data Requirements

## Required for MVP? **No new annual reports**

Stage B already supplies usable absolute-PKR histories for cross-statement fully eligible issuers (FCCL, KML, KOHC, KTML, MLCF, NCL, NML, SFL).

## Gaps that constrain scope (not collection blockers)

| Gap | Impact | Remediation |
|---|---|---|
| `trade_payables` absent | Incomplete WC / OCF payables channel | Exclude from v1 claims; optional future extraction project |
| No separate `selling_expenses` | Selling vs admin split incomplete | Use `distribution_cost` + disclose |
| Thin `operating_profit` / `long_term_borrowings` | Some tracks fail IS/BS full bands | Metric-level eligibility |
| Sparse universe tickers (ACPL, HUBC, EFERT, …) | No YoY | Leave out of MVP; collect PDFs only if product expands |
| Phase 14 OID 56/177 | Weak finding↔observation attach | Do not depend on Phase 14 for bridges |
| User-upload → Stage B bridge | Uploads cannot enter engine yet | Design only; Mid extract exists |
| Prior brief PDF count 127 vs allowlist **122** | Planning hygiene | Use 122 |

## When additional reports *would* be needed

1. Expanding beyond eligible set to issuers with &lt;2 consecutive years.  
2. Adding trade-payables extraction as a first-class WC bridge.  
3. Academic claim of “full PSX universe coverage.”

Until those goals are explicit, **do not** request a new annual-report harvest.
