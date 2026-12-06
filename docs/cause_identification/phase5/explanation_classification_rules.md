# 3. Explanation Classification Rules

No confidence percentages are invented. Classes are discrete and evidence-driven.

| Classification | Rule |
|---|---|
| **MATHEMATICALLY_SUPPORTED** | Phase 3 `DIRECT_MATHEMATICAL` and no classifier-level conflict flag |
| **PARTIALLY_SUPPORTED** | Phase 3 `PARTIAL_MATHEMATICAL`; **or** Direct math with conflict flag; **or** strong/moderate association with conflict flag |
| **ASSOCIATION_SUPPORTED** | No complete math bridge; Phase 4 `STRONG_ASSOCIATION` or `MODERATE_ASSOCIATION` without conflict flag |
| **POSSIBLE_EXPLANATION** | Phase 3 `ASSOCIATIVE_ONLY` and/or Phase 4 `TEMPORAL_ASSOCIATION` / `POSSIBLE_EXPLANATION` without stronger support |
| **UNRESOLVED** | Phase 3 `NOT_SUPPORTED` (or missing) with no supportive Phase 4; or conflicted signals without a defensible single story |
| **INSUFFICIENT_EVIDENCE** | Phase 3 `INSUFFICIENT_DATA`; or no Phase 3/4 supportive evidence linked |

## Precedence (high → low)

1. `INSUFFICIENT_DATA` → INSUFFICIENT_EVIDENCE  
2. `DIRECT_MATHEMATICAL` → MATHEMATICALLY_SUPPORTED (or PARTIAL if conflict)  
3. `PARTIAL_MATHEMATICAL` → PARTIALLY_SUPPORTED  
4. Strong/moderate Phase 4 → ASSOCIATION_SUPPORTED (or PARTIAL if conflict)  
5. Associative / temporal / possible → POSSIBLE_EXPLANATION  
6. Else → UNRESOLVED or INSUFFICIENT_EVIDENCE  

## Explicit non-promotions

- Association never becomes MATHEMATICALLY_SUPPORTED  
- Partial never becomes MATHEMATICALLY_SUPPORTED  
- UNSUPPORTED Phase 4 never invents a cause  
