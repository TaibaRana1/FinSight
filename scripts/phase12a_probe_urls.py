#!/usr/bin/env python3
"""Probe candidate Phase 12A annual-report PDF URLs."""
from __future__ import annotations

import requests

UA = {"User-Agent": "FinSightResearchBot/1.0 (academic research)"}
CANDIDATES = [
    "https://ogdcl.com/uploads/OGDCL_AR_2024_435eb15071.pdf",
    "https://www.ppl.com.pk/sites/default/files/2024-10/PPL%20AR%202024.pdf",
    "https://www.ppl.com.pk/sites/default/files/2023-10/PPL%20AR%202023.pdf",
    "https://www.ppl.com.pk/sites/default/files/2022-10/PPL%20AR%202022.pdf",
    "https://www.ppl.com.pk/sites/default/files/2021-10/PPL%20AR%202021.pdf",
    "https://psopk.com/files/financial-reports/annual/2024/PSO-Annual-Report-2024.pdf",
    "https://psopk.com/files/financial-reports/annual/2023/PSO-Annual-Report-2023.pdf",
    "https://psopk.com/files/financial-reports/annual/2022/PSO-Annual-Report-2022.pdf",
    "https://psopk.com/files/financial-reports/annual/2021/PSO-Annual-Report-2021.pdf",
    "https://www.sngpl.com.pk/download/AnnualReport-2024/SNGPLAR2024UPD080525.pdf",
    "https://www.sngpl.com.pk/download/AnnualReport-2023/SNGPLAR2023.pdf",
    "https://hubpower.com/wp-content/uploads/2024/09/HUBCO-AR-Final-Low-Res.pdf",
    "https://hubpower.com/wp-content/uploads/2023/09/HUBCO-AR-2023.pdf",
    "https://hubpower.com/wp-content/uploads/2023/10/HUBCO-Annual-Report-2023.pdf",
    "https://ffc.com.pk/wp-content/uploads/FFC-Annual-Integrated-Report-2023_a.pdf",
    "https://ffc.com.pk/wp-content/uploads/FFC-Annual-Integrated-Report-2022.pdf",
    "https://ffc.com.pk/wp-content/uploads/FFC-Annual-Integrated-Report-2021.pdf",
    "https://dps.psx.com.pk/download/document/249090.pdf",
    "https://www.engrofertilizers.com/themes/engro/documents/efert-annual-report-2024.pdf",
    "https://www.engrofertilizers.com/themes/engro/documents/efert-annual-report-2023.pdf",
    "https://www.engrofertilizers.com/themes/engro/documents/efert-annual-report-2022.pdf",
    "https://www.systemsltd.com/sites/default/files/2025-04/Annual%20Report-%202024%20-%20Systems%20Limited..pdf",
    "https://www.systemsltd.com/sites/default/files/2024-08/Annual%20Report_2023%20-%20Systems%20Limited.pdf",
    "https://toyota-indus.com/wp-content/uploads/2024/09/IMC-AR-2024-new.pdf",
    "https://toyota-indus.com/wp-content/uploads/2023/09/IMC-AR-2023.pdf",
    "https://honda.com.pk/images/2023/06/Honda-AR2023-Final.pdf",
    "https://honda.com.pk/images/2024/06/Honda-AR2024-Final.pdf",
    "https://honda.com.pk/images/2024/05/Honda-AR2024.pdf",
    "https://www.arl.com.pk/wp-content/uploads/ARL_Annual_2024.pdf",
    "https://www.arl.com.pk/wp-content/uploads/ARL_Annual_2023.pdf",
    "https://www.arl.com.pk/wp-content/uploads/ARL_Annual_2022.pdf",
    "https://www.nrlpak.com/assets/pdf/FinancialReport/2022-23/Annual%20Report%202023.pdf",
    "https://www.nrlpak.com/assets/pdf/FinancialReport/2023-24/Annual%20Report%202024.pdf",
    "https://www.nrlpak.com/assets/pdf/FinancialReport/2021-22/Annual%20Report%202022.pdf",
    "https://searlecompany.com/wp-content/uploads/2024/10/Annual-Report-2024-30-06-2024-1.pdf",
    "https://searlecompany.com/wp-content/uploads/2025/10/TSCL-Annual-Report-2025.pdf",
    "https://searlecompany.com/wp-content/uploads/2023/10/Annual-Report-2023-30-06-2023.pdf",
]


def probe(url: str) -> str:
    try:
        r = requests.get(
            url,
            headers={**UA, "Range": "bytes=0-8"},
            timeout=30,
            allow_redirects=True,
        )
        body = r.content[:5]
        is_pdf = body.startswith(b"%PDF")
        return f"{r.status_code} pdf={is_pdf} len={len(r.content)} {url}"
    except Exception as exc:  # noqa: BLE001
        return f"ERR {type(exc).__name__} {url}"


def main() -> None:
    for u in CANDIDATES:
        print(probe(u), flush=True)


if __name__ == "__main__":
    main()
