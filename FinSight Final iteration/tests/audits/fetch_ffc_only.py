"""Download SBP workbooks and write only FFC snapshots + company_map patch."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

FFI = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FFI / "initial_verification"))
import sbp_fsa as sbp  # noqa: E402

ORG = "360019 - Fauji Fertilizer Co. Ltd."


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        books = {}
        for edition, url in sbp.EDITIONS.items():
            dest = Path(tmp) / url.rsplit("/", 1)[-1]
            print("downloading", edition)
            books[edition] = sbp._download(url, dest)
        parsed = {ed: (sbp.read_workbook(p), lm) for ed, (p, lm) in books.items()}
        newest = next(iter(parsed))
        companies = parsed[newest][0]["companies"]
        if ORG not in companies:
            raise SystemExit(f"org missing: {ORG!r}")
        tickers = sbp._registry_tickers()
        cmap = sbp.build_company_map(
            companies, tickers,
            corroborate=lambda t, org: sbp.corroboration_count(t, companies[org]))
        cmap["built_from_edition"] = newest
        cmap["built_at"] = "2026-12-08T10:30:00Z"
        if "FFC" not in cmap["mapped"]:
            raise SystemExit(f"FFC still unmapped: {cmap.get('unmapped', {}).get('FFC')}")
        # Write map first
        sbp.MAP_PATH.write_text(json.dumps(cmap, indent=1), encoding="utf-8")
        print("FFC map", json.dumps(cmap["mapped"]["FFC"], indent=2))
        written = []
        for ed, (wb, last_modified) in parsed.items():
            if ORG not in wb["companies"]:
                print("skip", ed, "no org")
                continue
            snap = sbp.build_company_snapshot(
                "FFC", wb, ORG, edition=ed, url=sbp.EDITIONS[ed],
                retrieved_at="2026-12-08T10:30:00Z", last_modified=last_modified,
                year_end_month=companies[ORG]["year_end_month"])
            path = sbp.save_snapshot(snap, sbp.ROOT)
            written.append(str(path))
            print("wrote", path, "ye", snap["content"].get("year_end_month"),
                  "years", snap.get("fiscal_years"))
        print("done", written)


if __name__ == "__main__":
    main()
