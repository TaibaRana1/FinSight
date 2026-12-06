# 14. Implementation Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Treating Phase 13 attribution % as contribution waterfall | High if rushed | Scientific invalidity | Hard rule: bridges from Stage B identities only |
| Mixing reporting bases | Medium | Invalid YoY | EligibilityGate refuses cross-basis |
| Presenting correlation as causation | High in UI copy | Misleading users / academic rejection | Factor `kind` enum + hedged templates |
| Building WC bridge without AP | Medium | Silent wrong residual | Mark AP unavailable; residual explicit |
| Fabricating evidence for historical gaps | Medium | Trust failure | Label unverified; reuse Phase 14 gap honesty |
| Silent “data fixes” in Stage B | Medium | Irreproducible research | Read-only data plane; quarantine flags only |
| Coupling to frozen CCAI detectors | Medium | Accidental corpus mutation | Separate module + separate API namespace |
| Upload bypass of verification | Medium post-MVP | Garbage-in bridges | Mandatory Mid normalize/verify gate |
| Over-claiming universe sufficiency | High in docs | Scope creep | CONDITIONAL GO + Tier lists |
| Zero / negative denominators in %Δ | High | NaN / absurd % | Safe change rules from Part 7A |
| Duplicate observation keys (9 CUR) | Low | Ambiguous pick | Deterministic observation_id preference |
| Node/Enterprise duplication | Low | Split brain | Keep Python Flask stack |

## Academic / defensibility risks

- Claiming “automatic cause identification” without disclosing explanatory-bridge framing.  
- Using 33 selectable companies as if all were analysis-ready (they are not).  
- Citing obsolete stats (127 PDFs / 3,694 usable) after recalculation (122 / 3,347).
