# 4. Data-Flow Diagram

## Report Trust Mid-1

```mermaid
flowchart LR
  SRC[Sample JSON / SEC / FinQA] --> IN[ingest.load_raw]
  IN --> CL[clean.parse_companyfacts]
  CL --> AL[align.align]
  AL --> ST[EvidenceStore]
  ST --> MET[metrics.compute_all]
  MET --> WR[writer.generate_report]
  WR --> EX[extract_claims]
  EX --> VF[verify_report]
  VF --> UI[mid1.js KPIs]
```

Paths: `finsight_mid1part/src/{ingest,clean,align,store,pipeline,metrics,writer,extract,verify}.py`

## Report Trust Mid-2 (Flask path)

```mermaid
flowchart LR
  GOLD[Gold SYS_FY2025_* files] --> BW[mid2_web.load_bundle]
  BW --> UI2[mid2.js dashboard]
  DEMO[demo-error] --> IV[initial_verification.verify_claims_document]
  IV --> UI2
  PDF[Upload / demo narrative] --> EXT[external_audit.pipeline]
  EXT --> UI2
```

Offline full rebuild (not on every page load): `pipeline_mid2.run_pipeline` → clean/metrics/report/claims/verification under `FinSight Final iteration/data/`.

## Enterprise fraud lane

```mermaid
flowchart TB
  UP[CSV/XLSX upload or planted corpus] --> ORCH[runAnalysis]
  ORCH --> DBSCAN[dbscan]
  ORCH --> GRAPH[analyzeGraph]
  ORCH --> AG[runAgents x6]
  ORCH --> CV[crossValidate]
  ORCH --> COMP[compliance]
  ORCH --> RAT[ratios]
  ORCH --> RISK[computeRisk 70/20/10]
  RISK --> HIST[AnalysisRun Prisma]
  ORCH --> UI[page.tsx tabs]
```

## CCAI research lane

```mermaid
flowchart LR
  P13[phase13 CSVs] --> FS[FindingsService]
  P14[phase14 peer CSV] --> FS
  P17[phase17 + phase18 map] --> FS
  SB[Stage B observations] --> OS[ObservationsService]
  EV[evidence CSVs] --> ES[EvidenceService]
  REG[expanded+metadata+inventory] --> RF[registry_facade]
  FS --> DA[CcaiDataAccess]
  OS --> DA
  ES --> DA
  RF --> DA
  DA --> API[/api/ccai GET]
  API --> SPA[ccai-app.js]
```

**Important:** CCAI request path does **not** invoke `scripts/peer_anomaly/detect.py` or other detectors; it reads frozen outputs only.
