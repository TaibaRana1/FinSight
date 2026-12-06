# 5. Contribution Classification Methodology

| Class | When |
|---|---|
| `DIRECT_MATHEMATICAL` | Complete identity; all components present; residual within tolerance |
| `PARTIAL_MATHEMATICAL` | Partial identity with available components; residual expected |
| `ASSOCIATIVE_ONLY` | Metric is related (e.g. component of GP) but not an identity target |
| `NOT_SUPPORTED` | Unsupported identity or complete identity failed reconciliation |
| `INSUFFICIENT_DATA` | Required observations missing (never zero-filled) |

Phase 2 labels are preserved on every output (`phase2_classification`). NORMAL records are never processed.
