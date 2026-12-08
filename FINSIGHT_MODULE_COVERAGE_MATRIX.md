# FinSight Module Coverage Matrix

**Date:** 2026-12-08  
**Mode:** Investigation only  
**Companion docs:** `FINSIGHT_VISION_ALIGNMENT_AUDIT.md`, `FINSIGHT_REMAINING_WORK.md`

---

## 1. Module execution modes

| Module | Primary UI | Primary API | Execution class | Contributes to dossier? | Notes |
| --- | --- | --- | --- | --- | --- |
| Mid-2 Report Generation | `/mid2`, jobs | `/api/reports/*`, CLI `pipeline_mid2.py` | LIVE_DYNAMIC when run; **84** precomputed eligible bundles + SYS FY2025 gold | Indirect (SYS gold only today) | Registry 123 cy; eligible 85; Tier 4 = 38 unsupported |
| Legacy POC writer | (not primary UI) | `report_generator.py` | DEMO_ONLY (intentional revenue inflation) | **No** | Must not be treated as real-company output |
| Mid-2 Verification + Independent sources | `/mid2` | `/api/mid2/bundle`, `/independent-coverage` | HYBRID | SYS only via adapter | SBP/PSX snapshots; no network at load |
| Mid-1 Report Generate/Verify | `/mid1` | `/api/mid1/*` | LIVE_DYNAMIC / DEMO_ONLY | **No** | US SEC/FinQA/sample |
| Legacy Streamlit Mid-2 | Streamlit app | — | DEMO_ONLY | **No** | Overlaps SYS gold |
| CCAI | `/ccai` | `/api/ccai/*` | PRECOMPUTED | Tier A only (8) | Phase 14 CSV; 33 selectable in UI |
| Cause Identification | `/causes` | `/api/causes/*` | PRECOMPUTED | Tier A only (8) | Frozen Phases 1–6 |
| Dossier Kernel | `/dossier` | `/api/dossier/*` | HYBRID synthesis | N/A (is the dossier) | Registry = 9 companies |
| Fraud Investigation | `/fraud` | `/api/fraud/*` | LIVE_DYNAMIC / DEMO_ONLY | **No** (by design) | Independent module |

---

## 2. Dossier lane matrix (platform registry)

Source: `data/platform/company_registry.json` + `dossier/service.py`.

| Company | Trust (Mid-2) | Causes | CCAI | Fraud | Dossier supported | Typical module_execution |
| --- | --- | --- | --- | --- | --- | --- |
| SYS | **Yes** (FY2025 gold) | No | No | No | Yes | trust completed; causes/ccai not_integrated |
| FCCL | **Yes** (FY2025 bundle) | Yes | Yes | No | Yes | **triad** when artefacts present |
| KML | **Yes** | Yes | Yes | No | Yes | triad |
| KOHC | **Yes** (**first validated triad**) | Yes | Yes | No | Yes | trust+causes+ccai completed_with_findings |
| KTML | **Yes** | Yes | Yes | No | Yes | triad |
| MLCF | **Yes** | Yes | Yes | No | Yes | triad |
| NCL | **Yes** | Yes | Yes | No | Yes | triad |
| NML | **Yes** | Yes | Yes | No | Yes | triad |
| SFL | **Yes** | Yes | Yes | No | Yes | triad |

**First validated complete triad:** KOHC (Trust FY2025 Mid-2 artefacts + frozen Causes + frozen CCAI).

---

## 3. Mid-2 eligibility vs folders vs dossier

| Metric | Value | Evidence |
| --- | --- | --- |
| Eligibility registry company-years / companies | 123 / 33 | `eligibility_registry.json` |
| Eligible Tier 1–3 company-years / companies | 85 / 27 | T1=23, T2=19, T3=43 cy |
| Generated non-legacy bundles | 84 | `generation_summary.json` (84/84 ok) |
| Legacy SYS FY2025 gold | 1 | `data/reports/generated/SYS_FY2025_report.txt` |
| Company folders under `data/companies/` | 30 | Disk listing |
| Folders not eligible | EFERT, FFC, NATF | Set difference |
| Dossier registry companies | 9 | `company_registry.json` |
| Mid-2 companies **with** dossier Trust | SYS + Tier A (9) when FY2025 artefacts exist | Generalized adapter |
| Mid-2 eligible **without** dossier entry | ~18+ | e.g. ACPL, ATRL, … |

**Classification key for Mid-2 rows below**

- **Fully supported (UI):** eligible + generated bundle viewable on `/mid2`  
- **Partially supported:** folder or partial years / Tier constraints  
- **Precomputed-only (dossier):** N/A for most — dossier trust missing  
- **Not supported:** Tier 4 / excluded

---

## 4. CCAI coverage

| Layer | Count | Companies (examples) | Class |
| --- | --- | --- | --- |
| CCAI-selectable UI | 33 | Full research catalogue | PRECOMPUTED serve |
| Phase 14 result companies | 23 | ACPL…SFL set | PRECOMPUTED |
| Phase 14 `is_anomaly=yes` companies | 22 | 177 anomaly rows | PRECOMPUTED |
| Dossier CCAI lane | 8 Tier A | FCCL, KML, KOHC, KTML, MLCF, NCL, NML, SFL | PRECOMPUTED + adapted |

Phase 14 path: `data/processed/phase14/peer_anomaly_results.csv`.  
Adapter filter: `is_anomaly=yes` only (`adapters/ccai_peer.py`, `findings_service.py`).

---

## 5. Causes coverage

| Layer | Count | Companies | Class |
| --- | --- | --- | --- |
| Phase 2 anomaly records | 442 | 8 tickers | PRECOMPUTED |
| Tier A / dossier | 8 | FCCL, KML, KOHC, KTML, MLCF, NCL, NML, SFL | PRECOMPUTED |
| Algorithms offline | Phases 1–7 code | Same research set unless re-run | LIVE_DYNAMIC offline |

Artefacts: `data/cause_identification/phase{1,2,5,6}/...` (required list in adapter).

---

## 6. Mid-1 coverage

| Source | Companies | Class |
| --- | --- | --- |
| SEC CIK map | AAPL, MSFT, GOOGL | LIVE_DYNAMIC (cached) / DEMO |
| FinQA | Multi-ticker list from dataset | DEMO_ONLY / prepared |
| Sample JSON | Sample folder | DEMO_ONLY |

**Not connected** to PSX dossier or Mid-2.

---

## 7. Fraud coverage

| Mode | Data | Class | Dossier |
| --- | --- | --- | --- |
| Planted demo corpus | `fraud/data.py` | DEMO_ONLY inputs + LIVE engines | not_integrated |
| CSV ledger upload | Client CSV → API JSON | LIVE_DYNAMIC | not_integrated |
| XLSX | Not primary server workflow | PARTIALLY_IMPLEMENTED / UNVERIFIED | — |
| History | In-memory | DEMO_ONLY persistence | — |

---

## 8. Feature completeness vs vision

| Feature | Classification | Evidence |
| --- | --- | --- |
| PSX multi-company report generate | COMPLETE_WITH_LIMITATIONS | `pipeline_mid2.py` |
| PSX multi-company verify + independent sources | COMPLETE_WITH_LIMITATIONS | `mid2_web`, `multi_source.py` |
| US Mid-1 generate/verify | COMPLETE_WITH_LIMITATIONS | `finsight_mid1part` |
| Unified report architecture | NOT_IMPLEMENTED | Separate Mid-1/Mid-2/Streamlit |
| Dossier Trust (SYS) | COMPLETE_WITH_LIMITATIONS | `adapt_mid2_sys_trust` |
| Dossier Trust (Tier A + SYS) | COMPLETE_WITH_LIMITATIONS | Generalized adapter; non–Tier-A Mid-2 still outside registry |
| Dossier Trust (all 27 Mid-2 eligible) | PARTIALLY_IMPLEMENTED | Need registry expansion beyond Tier A |
| CCAI research UI | PRECOMPUTED_ONLY | Phase 14 |
| CCAI in dossier | PRECOMPUTED_ONLY | Tier A adapter |
| Dynamic CCAI for new co | NOT_IMPLEMENTED | — |
| Causes research UI | PRECOMPUTED_ONLY | Ph1–6 freeze |
| Causes in dossier | PRECOMPUTED_ONLY | Tier A |
| Dynamic causes for new co | NOT_IMPLEMENTED (product path) | Offline code exists |
| Unified triad dossier | COMPLETE_WITH_LIMITATIONS | KOHC validated; Causes/CCAI still precomputed |
| Fraud independent app | COMPLETE_WITH_LIMITATIONS | `fraud/` |
| Financial news module | NOT_IMPLEMENTED | — |
| Live dossier synthesis | COMPLETE_WITH_LIMITATIONS | `synthesis.py` on adapted findings |

---

## 9. Company × capability cheat sheet (representative)

| Ticker | Mid-2 UI | Ind. verify | Dossier | Trust | Causes | CCAI dossier | CCAI UI |
| --- | --- | --- | --- | --- | --- | --- | --- |
| SYS | Yes | Yes | Yes | Yes | No | No | No |
| KOHC | Yes* | Yes* | Yes | **Yes** | Yes | Yes | Yes |
| NML | Yes* | Yes* | Yes | **Yes** | Yes | Yes | Yes |
| FCCL | Yes* | Yes* | Yes | **Yes** | Yes | Yes | Yes |
| DGKC | Yes* | Yes* | **No** | No | No | No | Yes (Phase 14) |
| ACPL | Yes* | Yes* | **No** | No | No | No | Yes |
| AAPL | Mid-1 only | Mid-1 | No | No | No | No | No |

\*If eligible + generated for requested year — confirm on `/api/companies/eligible` / Mid-2 picker; do not assume all years.

---

## 10. Intended analyst journey × module readiness

| Journey step | Ready? | Blocking module gap |
| --- | --- | --- |
| Open app | Yes | — |
| Select one company for **all** intel | **No** | Divergent registries |
| Generate/view financial report | Yes (Mid-2/Mid-1) | Not dossier-native for Tier A |
| Trust assessment | Yes Mid-2 UI; dossier SYS only | P2 Trust adapter |
| Temporal anomalies | Frozen Tier A | Dynamic causes |
| Peer comparison | Frozen | Dynamic CCAI |
| Unified dossier | Partial | Triad impossible |
| Evidence drill-down | Yes per module | Cross-module only when overlap |
| Fraud ledger | Yes separate | Intentionally separate |

---

## 11. Quick answers

**What works operationally today?**  
Mid-2 PSX verification/generation; Mid-1 US demo; independent multi-source verification; fraud engines; dossier synthesis for 9 companies with honest lane splits; CCAI/Causes research browsers over freezes.

**What is only precomputed demonstration in the product path?**  
CCAI peer anomalies; Causes temporal/explanations (serving path).

**What is disconnected?**  
Mid-1 ↔ dossier; Mid-2 multi-company ↔ dossier trust; Fraud ↔ dossier; Streamlit legacy ↔ Flask primary path.

**What must be built next (see roadmap)?**  
Generalized Mid-2 trust adapter + registry expansion → first triad company → then dynamic CCAI/Causes **or** explicit freeze-ops productization.
