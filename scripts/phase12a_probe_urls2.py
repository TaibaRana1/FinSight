#!/usr/bin/env python3
"""Second-pass URL probes for Phase 12A peer completion."""
from __future__ import annotations

import requests

UA = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "application/pdf,*/*",
}

CANDIDATES = [
    # NATF / food
    "https://www.nfoods.com/app/uploads/2024/08/annual-report-2024.pdf",
    "https://www.nfoods.com/app/uploads/2025/09/National-Foods-Annual-Report-2025.pdf",
    "https://www.nfoods.com/app/uploads/2023/09/annual-report-2023.pdf",
    "https://www.nfoods.com/app/uploads/2023/08/annual-report-2023.pdf",
    # Colgate
    "https://www.colgate.com.pk/content/dam/cp-sites/oral-care/oral-care-landing-page/en/investor/annual-reports/colgate-palmolive-pakistan-annual-report-2024.pdf",
    "https://www.colgate.com.pk/content/dam/cp-sites/oral-care/oral-care-landing-page/en_PK/investor/COLG-Annual-Report-2024.pdf",
    # Fatima Fertilizer
    "https://fatima-group.com/ffcl/wp-content/uploads/2024/09/Fatima-Fertilizer-Annual-Report-2023.pdf",
    "https://fatima-group.com/ffcl/wp-content/uploads/2025/03/Fatima-Fertilizer-Company-Limited-Annual-Report-2024.pdf",
    "https://fatima-group.com/ffcl/investor-relations/annual-reports/",
    # KAPCO
    "https://www.kapco.com.pk/wp-content/uploads/2024/09/KAPCO-Annual-Report-2024.pdf",
    "https://www.kapco.com.pk/wp-content/uploads/2023/10/KAPCO-Annual-Report-2023.pdf",
    # Nishat Power
    "https://www.nishatpower.com/wp-content/uploads/2024/10/NPL-Annual-Report-2024.pdf",
    # AGP
    "https://agp.com.pk/wp-content/uploads/2024/10/AGP-Annual-Report-2024.pdf",
    "https://agp.com.pk/wp-content/uploads/2024/09/AGP-Limited-Annual-Report-2024.pdf",
    # Glaxo
    "https://pk.gsk.com/media/6341/gsk-pakistan-annual-report-2023.pdf",
    "https://pk.gsk.com/media/6349/gsk-pakistan-annual-report-2024.pdf",
    # TRG
    "https://trgpakistan.com/wp-content/uploads/2024/10/TRG-Annual-Report-2024.pdf",
    # Avanceon
    "https://www.avanceon.ae/wp-content/uploads/2024/10/AVN-Annual-Report-2024.pdf",
    "https://avanceon.com/wp-content/uploads/2024/04/Avanceon-Annual-Report-2023.pdf",
    # PRL
    "https://www.prl.com.pk/wp-content/uploads/2024/10/PRL-Annual-Report-2024.pdf",
    "https://www.prl.com.pk/assets/uploads/PRL-Annual-Report-2024.pdf",
    # SSGC
    "https://www.ssgc.com.pk/web/wp-content/uploads/2024/10/SSGC-Annual-Report-2024.pdf",
    # OGDC / PPL with browser UA
    "https://ogdcl.com/uploads/OGDCL_AR_2024_435eb15071.pdf",
    "https://www.ppl.com.pk/sites/default/files/2024-10/PPL%20AR%202024.pdf",
    "https://www.ppl.com.pk/sites/default/files/2023-10/PPL%20AR%202023.pdf",
    # HUBC older
    "https://hubpower.com/wp-content/uploads/2024/09/HUBCO-AR-Final-Low-Res.pdf",
    "https://hubpower.com/investors/",
    # EFERT archive variants
    "https://www.engrofertilizers.com/documents/efert-annual-report-2023.pdf",
    "https://www.engrofertilizers.com/themes/engro/documents/EFERT-Annual-Report-2023.pdf",
    # Honda 2022
    "https://honda.com.pk/images/2022/06/Honda-AR2022-Final.pdf",
    "https://honda.com.pk/images/2022/07/Honda-AR2022-Final.pdf",
    # Systems 2022
    "https://www.systemsltd.com/sites/default/files/2023-05/Annual%20Report_2022%20-%20Systems%20Limited.pdf",
    "https://www.systemsltd.com/sites/default/files/2023-04/Annual%20Report%202022%20-%20Systems%20Limited.pdf",
    # ARL 2021
    "https://www.arl.com.pk/wp-content/uploads/ARL_Annual_2021.pdf",
    # NRL 2021
    "https://www.nrlpak.com/assets/pdf/FinancialReport/2020-21/Annual%20Report%202021.pdf",
    # PSO older naming
    "https://psopk.com/files/financial-reports/annual/2022/PSO-Annual-Report-2022-1.pdf",
    "https://www.psopk.com/files/financial-reports/annual/2022/PSO-Annual-Report-2022.pdf",
]


def probe(url: str) -> str:
    try:
        r = requests.get(
            url,
            headers={**UA, "Range": "bytes=0-16"},
            timeout=35,
            allow_redirects=True,
        )
        is_pdf = r.content[:5].startswith(b"%PDF")
        ctype = r.headers.get("content-type", "")[:40]
        return f"{r.status_code} pdf={is_pdf} ct={ctype} {url}"
    except Exception as exc:  # noqa: BLE001
        return f"ERR {type(exc).__name__} {url}"


def main() -> None:
    for u in CANDIDATES:
        print(probe(u), flush=True)


if __name__ == "__main__":
    main()
