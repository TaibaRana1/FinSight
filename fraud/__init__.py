"""FinSight Fraud Detection — Python port of the Enterprise (Next.js) engines.

Same dual-pipeline / multi-agent architecture, risk framework and demo corpus as
the original TypeScript implementation, served from Flask so the whole platform
runs without Node.js:

    structured ledger -> DBSCAN -> structured anomalies  --+
    unstructured docs -> graph analysis (optional scan)   --+--> 6 agents
    SYS claim verification (Mid-2 snapshot)               --+        |
                                                                     v
                                    cross-agent validation (>= 2 agents)
                                                                     v
                        compliance (SOX/SEC/GAAP/FinCEN) -> risk 70/20/10
"""
