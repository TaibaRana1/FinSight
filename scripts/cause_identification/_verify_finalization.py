"""One-shot finalization verification: SHA256 freezes + HTTP smoke. Do not regenerate data."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


PAIRS = [
    ("phase1", ROOT / "data/cause_identification/phase2/phase1_freeze_manifest.json", ROOT / "data/cause_identification/phase1"),
    ("phase2", ROOT / "data/cause_identification/phase3/phase2_freeze_manifest.json", ROOT / "data/cause_identification/phase2"),
    ("phase3", ROOT / "data/cause_identification/phase4/phase3_freeze_manifest.json", ROOT / "data/cause_identification/phase3"),
    ("phase4", ROOT / "data/cause_identification/phase5/phase4_freeze_manifest.json", ROOT / "data/cause_identification/phase4"),
    ("phase5", ROOT / "data/cause_identification/phase6/phase5_freeze_manifest.json", ROOT / "data/cause_identification/phase5"),
    ("phase6", ROOT / "data/cause_identification/phase7/phase6_freeze_manifest.json", ROOT / "data/cause_identification/phase6"),
]


def check_freezes() -> bool:
    all_ok = True
    for name, man, directory in PAIRS:
        data = json.loads(man.read_text(encoding="utf-8"))
        expected = data.get("sha256") or {}
        bad = {}
        for fn, dig in expected.items():
            path = directory / fn
            if not path.is_file():
                bad[fn] = "MISSING"
                continue
            actual = sha256_file(path)
            if actual != dig:
                bad[fn] = {"expected": dig, "actual": actual}
        ok = not bad
        all_ok = all_ok and ok
        print(f"{name}: {'PASS' if ok else 'FAIL'} files={len(expected)} mismatches={len(bad)}")
        if bad:
            print(json.dumps(bad, indent=2))
    print("FREEZES", "PASS" if all_ok else "FAIL")
    return all_ok


def check_http() -> bool:
    from app import app

    client = app.test_client()
    ok = True
    for path, expected in [
        ("/causes", 200),
        ("/api/causes/health", 200),
        ("/mid1", 200),
        ("/mid2", 200),
        ("/ccai", 200),
    ]:
        status = client.get(path).status_code
        mark = "OK" if status == expected else "FAIL"
        if status != expected:
            ok = False
        print(path, status, mark)

    html = client.get("/causes").data.decode("utf-8", "replace")
    js = client.get("/static/causes/causes-app.js").data.decode("utf-8", "replace")
    checks = {
        "banner_potential_impacts": "potential financial impacts" in html.lower(),
        "rbac_not_real_auth": "not real authentication" in html.lower()
        or "simulated role claim" in html.lower()
        or "not production authentication" in html.lower(),
        "js_not_confirmed_cause": "Not a confirmed cause" in js,
        "js_potential_impact_title": "Potential financial impact" in js,
        "js_evidence_explanation": "Evidence-grounded explanation" in js,
    }
    for key, passed in checks.items():
        print(key, "OK" if passed else "FAIL")
        ok = ok and passed
    print("HTTP", "PASS" if ok else "FAIL")
    return ok


def main() -> int:
    freezes_ok = check_freezes()
    http_ok = check_http()
    overall = freezes_ok and http_ok
    print("OVERALL", "PASS" if overall else "FAIL")
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
