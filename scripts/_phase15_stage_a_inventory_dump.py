import csv
from pathlib import Path

rows = list(
    csv.DictReader(
        open(
            Path("data/processed/company_dataset_audit/company_inventory.csv"),
            encoding="utf-8",
        )
    )
)
print(
    "company_id,usable,years_usable,consec,obs,pdf,overall,peer,cross,hist,evid"
)
for r in rows:
    print(
        ",".join(
            [
                r["company_id"],
                r["observation_count_usable_current_abs_pkr"],
                r["years_with_usable_abs_pkr"].replace(",", "|"),
                r["consecutive_usable_years"],
                r["observation_count_total"],
                r["local_pdf_count_disk"],
                r["overall_readiness"],
                r["participate_peer_relative"],
                r["participate_cross_statement"],
                r["participate_historical"],
                r["participate_evidence_explanations"],
            ]
        )
    )
