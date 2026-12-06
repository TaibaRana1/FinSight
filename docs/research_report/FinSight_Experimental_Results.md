# FinSight Experimental Results (Phases 13–19)

**Scope rule:** Phase 13 unified findings, Phase 14 peer expansion, and Phase 17 experimental findings are **different corpora**. Do **not** add 313 + 177 + 52 as “unique anomalies.”

Frozen canonical gates and findings remain unchanged by later experimental overlays unless a phase explicitly regenerates them (Phases 15–19 did **not** rewrite Phase 13/14 finding files).

---

## Phase 13 — Canonical multi-detector run

| Item | Value | Source |
| --- | --- | --- |
| Objective | Run peer, cross, historical under canonical eligibility; explain with evidence | `run_phase13_anomaly_detection.py`, `phase13_run_summary.json` |
| Catalogue companies | 34 | summary |
| Peer eligible / anomalies | 23 / **144** | summary |
| Cross eligible / flagged | 31 / **102** | summary |
| Historical eligible / anomalies | 25 / **67** | summary |
| Unified findings | **313** (=144+102+67) | `unified_findings.csv` |
| Evidence rows | **717** (with PDF page fields recorded) | `finding_evidence.csv` / summary |
| Validation | 21 pass / 0 fail | summary |

**Limitations at this stage:** peer density uneven; ILP/LUCK not in peer participate set; small groups; heuristic cross thresholds; R5 proxy.

---

## Phase 14 — Canonical peer expansion

| Item | Value | Source |
| --- | --- | --- |
| Objective | Expand peer evaluation with standalone harmonization; primary n≥4 + extended n=3 multi-method | `phase14_run_summary.json`, results CSV |
| Scored peer rows | 659 | `peer_anomaly_results.csv` |
| Anomalies (`is_anomaly=yes`) | **177** | recalculated |
| Primary n4 / extended n3 | 167 / 10 | recalculated |
| Canonical peer gate | **23** companies (unchanged freeze) | readiness recon |
| Method agreement among anomalies | 78 with 3 methods; 45 with 2; 54 with 1 | recalculated |

**Note:** Phase 14 is a **peer-only** expanded result set relative to Phase 13 peer logic/eligibility presentation—not an additive third detector suite on top of the 313 unified rows.

---

## Phase 15 — Dataset remediation (Stage B)

| Item | Value | Source |
| --- | --- | --- |
| Source-verified corrections | **777** | `remediation_manifest.json` |
| ILP / LUCK unit corrections | 310 / 449 | manifest |
| LUCK quarantines | **18** | quarantine CSV + manifest |
| Usable companies | 31 → **33** | manifest |
| Usable current abs-PKR obs | 3305 → **3694** | manifest |
| Frozen eligibility changed? | **No** (peer 23 / cross 31 / hist 25 / evidence 33) | Stage B report |
| Independent verification | SAFE (verification summary) | `stage_b_verification/` |

Original expanded observations **preserved**; corrections versioned under Stage B.

---

## Phase 16 — Readiness reassessment

| Item | Value | Source |
| --- | --- | --- |
| Authoritative input | Stage B corrected observations | `run_summary.json` |
| Data-supports peer / cross / hist / evidence | 25 / 33 / 27 / 33 | summary |
| Newly data-supported pending gate review | ILP, LUCK (peer, cross, hist) | summary |
| Auto-promoted | **none** | summary |
| Verification status | `SAFE_FOR_SUBSEQUENT_EXPERIMENTS` | summary |

---

## Phase 17 — Controlled experimental promotion

| Item | Value | Source |
| --- | --- | --- |
| Gate decisions | 8 rows; **6 PROMOTE** (ILP+LUCK × peer/cross/hist); evidence already participating | `company_gate_decisions.csv` |
| New experimental findings | **52** | `new_findings.csv` |
| Peer / cross / historical | **26 / 7 / 19** | recalculated Counter |
| Evidence complete at Phase 17 write | **37/52** | `evidence_validation.csv` era |
| Missing OIDs | **15** peer standalone findings | Phase 17/18 |
| Canonical files overwritten? | **No** | Phase 17 reports |

---

## Phase 18 — Evidence lineage

| Item | Value | Source |
| --- | --- | --- |
| Root cause | Provenance used harmonized `standalone` vs observation `separate`/`unconsolidated` | Phase 18 reports + `detect.py` fix |
| Recovered | **15/15** | `affected_findings.csv` |
| Completeness (Phase 17+18 merged view) | **52/52** | Phase 18 completion |
| Validation / tests | 12/12 checks; 8/8 pytest | Phase 18 |
| Phases 13–17 checksums | Unchanged | Phase 18 |

Visual PDF re-OCR: **not performed**.

---

## Phase 19 — Independent research evaluation

| Item | Value | Source |
| --- | --- | --- |
| Peer quality rows | **347** (P13 peer + P14 anomalies + P17 peer) | `peer_detection_quality.csv` |
| Cross quality rows | **109** | `cross_statement_quality.csv` |
| Historical quality rows | **86** | `historical_detection_quality.csv` |
| Multi-method + adequate sample (peer quality label) | **133** | Phase 19 summary |
| Weak statistical support (peer quality label) | **53** | Phase 19 |
| Relationship pairs | **897** | `finding_relationships.csv` |
| Cross-detector related pairs | **191** | Phase 19 |
| Robustness experiments | **15** | `robustness_experiments.csv` |
| Phase 17 evidence complete in audit | **52/52** | evidence audit |
| Phase 13 evidence complete in audit | **313/313** | evidence audit |
| Validation / tests | 12/12; 6/6 pytest | Phase 19 |
| Academic demo readiness | Yes, with caveats (triage, not fraud prediction) | completion report |

Experiments include peer threshold sweeps, outlier-peer drop, historical abs-% floors, method-agreement severity gate, and duplicate-signal inventory. **No precision/recall/F1** reported (no fraud labels).

---

## Cross-phase interpretation guide

```text
Phase 13 unified anomalies     = 313  (canonical multi-detector)
Phase 14 peer anomalies        = 177  (canonical peer result set; separate file)
Phase 17 experimental findings =  52  (ILP/LUCK overlay; separate file)
Phase 18                       = evidence repair for 15 of the 52
Phase 19                       = evaluation rows over the above (not new detections)
```
