"""Download SBP workbooks and write FFC snapshots + refreshed company_map (no Stage B edits)."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

FFI = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FFI / "initial_verification"))
import sbp_fsa as sbp  # noqa: E402


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        books = {}
        for edition, url in sbp.EDITIONS.items():
            name = url.rsplit("/", 1)[-1]
            dest = Path(tmp) / name
            print("downloading", edition, url)
            books[edition] = sbp._download(url, dest)
        result = sbp.build_all(books, root=sbp.ROOT, retrieved_at="2026-12-08T10:30:00Z")
        print(json.dumps(result, indent=2))
    cmap = sbp.load_company_map()
    print("FFC mapped", "FFC" in (cmap.get("mapped") or {}))
    print("FFC entry", json.dumps((cmap.get("mapped") or {}).get("FFC"), indent=2))
    print("unmapped", sorted((cmap.get("unmapped") or {})))
    for ed in sbp.EDITIONS:
        path = sbp.snapshot_path("FFC", ed)
        print(ed, "exists" if path.exists() else "MISSING", path)


if __name__ == "__main__":
    main()
