"""Stricter audit of PDF evidence for every observation the eligible reports use.

    python data_ingestion/audit_pdf_evidence.py            # writes data/companies/pdf_evidence_audit.json
    python data_ingestion/audit_pdf_evidence.py --sample 12 # also prints a manual-review sample

The registry's ``text_match`` (``pdf_evidence.value_text_on_page``) only proves that the
printed figure's digits occur somewhere on the cited page. Its fallback even compares
against page text with all spaces and commas removed. This audit checks each
observation separately for:

* ``value_token``: the printed figure occurs as a whole number token (not inside a
  longer number, and not only after removing spaces);
* ``label_on_page``: most significant words of the Stage B source label occur on the page;
* ``label_value_same_line``: some line holds both a label word and the figure, which
  associates the value with that line item;
* ``statement_on_page``: the page carries the expected statement title (financial
  position / profit or loss / cash flows);
* ``unit_on_page``: the page states the unit Stage B recorded (thousand / million /
  rupees);
* ``year_on_page``: the fiscal year (current, or comparative for comparative rows)
  appears on the page.

Each observation is then graded:

* ``strong``: value token, label on the same line, statement and year all match;
* ``moderate``: value token and label on the page;
* ``weak``: only the digits occur on the page;
* ``none``: not even the digits.

Read-only: neither Stage B nor the PDFs are modified, and no value is changed to improve
a match rate.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))

from data_ingestion import pdf_evidence  # noqa: E402
from data_ingestion import stage_b_loader as loader  # noqa: E402

OUT = loader.FFI_ROOT / "data" / "companies" / "pdf_evidence_audit.json"

STATEMENT_KEYWORDS = {
    "financial_position": ("financial position", "balance sheet"),
    "profit_or_loss": ("profit or loss", "profit and loss", "income statement", "statement of profit"),
    "cash_flows": ("cash flow",),
}
UNIT_KEYWORDS = {
    "thousand": ("thousand", "'000", "’000", "000s", "(000)"),
    "million": ("million", "mn"),
    "absolute": ("rupees", "rs.", "pkr"),
}
STOP = {"and", "or", "the", "of", "for", "to", "in", "on", "from", "net", "total", "a", "an",
        "less", "add", "by", "as", "at", "with", "after", "before", "other", "s"}


def _words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP and len(w) > 2]


def _value_token(value_text: str) -> str | None:
    core = re.sub(r"[^\d,.]", "", value_text or "").strip(",.")
    return core if core and re.search(r"\d", core) else None


def _token_re(core: str) -> re.Pattern:
    return re.compile(r"(?<![\d,.])" + re.escape(core) + r"(?![\d,]|\.\d)")


def audit_observation(row: dict, page_text: str | None) -> dict:
    result = {k: None for k in ("value_token", "value_digits_anywhere", "label_on_page",
                                "label_value_same_line", "statement_on_page", "unit_on_page",
                                "year_on_page")}
    if page_text is None:
        result["grade"] = "unavailable"
        return result
    text = page_text
    low = text.lower()
    core = _value_token(row.get("original_value_text") or "")
    if core is None:
        result["grade"] = "no_value_text"
        return result
    token = _token_re(core)
    result["value_token"] = bool(token.search(text))
    result["value_digits_anywhere"] = pdf_evidence.value_text_on_page(row.get("original_value_text"), text)

    label_words = _words(row.get("original_reported_label") or "")
    if label_words:
        present = sum(1 for w in label_words if w in low)
        result["label_on_page"] = present / len(label_words) >= 0.6
        same_line = False
        for line in text.splitlines():
            if token.search(line) and any(w in line.lower() for w in label_words):
                same_line = True
                break
        result["label_value_same_line"] = same_line

    keywords = STATEMENT_KEYWORDS.get(row.get("statement_type") or "")
    if keywords:
        result["statement_on_page"] = any(k in low for k in keywords)
    unit_kw = UNIT_KEYWORDS.get(row.get("unit") or "")
    if unit_kw:
        result["unit_on_page"] = any(k in low for k in unit_kw)

    fy = (row.get("financial_year") or row.get("reporting_period") or "").upper().replace("FY", "")
    if row.get("period_designation") == "comparative":
        label = row.get("comparative_period_label") or ""
        fy = label if label.isdigit() else (str(int(fy) - 1) if fy.isdigit() else fy)
    if fy.isdigit():
        result["year_on_page"] = fy in text

    if result["value_token"] and result["label_value_same_line"] and result["statement_on_page"] \
            and result["year_on_page"]:
        grade = "strong"
    elif result["value_token"] and result["label_on_page"]:
        grade = "moderate"
    elif result["value_digits_anywhere"]:
        grade = "weak"
    else:
        grade = "none"
    result["grade"] = grade
    return result


def run_audit() -> dict:
    registry = json.loads(loader.REGISTRY_PATH.read_text(encoding="utf-8"))
    by_obs = {r["observation_id"]: r for r in loader.load_rows()}
    cache = pdf_evidence.PdfTextCache()
    rows_out = []
    for entry in registry["entries"]:
        if not entry.get("eligible") or entry.get("legacy_reference"):
            continue
        for obs in entry.get("evidence_observations") or []:
            row = by_obs.get(obs["observation_id"])
            if row is None:
                continue
            text = None
            if obs.get("pdf_location") and obs.get("page_valid"):
                text = cache.page_text(obs["pdf_path"], obs["pdf_page"])
            checks = audit_observation(row, text)
            rows_out.append({
                "ticker": entry["ticker"], "report": entry["period"], "period": obs["period"],
                "metric": obs["metric"], "observation_id": obs["observation_id"],
                "statement_type": row.get("statement_type"), "unit": row.get("unit"),
                "label": row.get("original_reported_label"),
                "value_text": row.get("original_value_text"),
                "pdf_path": obs["pdf_path"], "pdf_page": obs["pdf_page"],
                "registry_text_match": obs.get("text_match"),
                **checks,
            })
    # One observation can back several report-years; count each once.
    unique = {r["observation_id"]: r for r in rows_out}
    grades = Counter(r["grade"] for r in unique.values())
    by_check = {k: Counter(str(r[k]) for r in unique.values())
                for k in ("value_token", "label_on_page", "label_value_same_line",
                          "statement_on_page", "unit_on_page", "year_on_page")}
    by_company: dict[str, Counter] = defaultdict(Counter)
    for r in unique.values():
        by_company[r["ticker"]][r["grade"]] += 1
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "method": __doc__.split("Read-only")[0].strip(),
        "observations_audited": len(unique),
        "grades": dict(grades),
        "checks": {k: dict(v) for k, v in by_check.items()},
        "registry_text_match_true": sum(1 for r in unique.values() if r["registry_text_match"]),
        "by_company": {k: dict(v) for k, v in sorted(by_company.items())},
        "non_strong": sorted((r for r in unique.values() if r["grade"] != "strong"),
                             key=lambda r: (r["grade"], r["ticker"], r["observation_id"])),
    }


def print_sample(audit: dict, size: int) -> None:
    """Print a spread of observations with the page lines that carry the value."""
    registry = json.loads(loader.REGISTRY_PATH.read_text(encoding="utf-8"))
    by_obs = {r["observation_id"]: r for r in loader.load_rows()}
    seen_keys, picks = set(), []
    for entry in registry["entries"]:
        if not entry.get("eligible") or entry.get("legacy_reference"):
            continue
        for obs in entry.get("evidence_observations") or []:
            row = by_obs.get(obs["observation_id"])
            key = (entry.get("sector"), row and row.get("statement_type"), obs["metric"])
            if row and key not in seen_keys and obs.get("page_valid"):
                seen_keys.add(key)
                picks.append((entry, obs, row))
    picks = picks[:: max(1, len(picks) // size)][:size]
    cache = pdf_evidence.PdfTextCache()
    for entry, obs, row in picks:
        text = cache.page_text(obs["pdf_path"], obs["pdf_page"]) or ""
        core = _value_token(row["original_value_text"]) or "?"
        lines = [ln.strip() for ln in text.splitlines() if core in ln][:2]
        head = " | ".join(ln.strip() for ln in text.splitlines()[:4])[:200]
        print(f"\n== {entry['ticker']} {obs['period']} {obs['metric']} ({row['statement_type']}, "
              f"unit={row['unit']}) p.{obs['pdf_page']} obs={obs['observation_id']}")
        print(f"   Stage B label: {row['original_reported_label']!r}  value: {row['original_value_text']!r}")
        print(f"   page head:  {head}")
        for ln in lines:
            print(f"   value line: {ln[:200]}")
        print(f"   checks: {audit_observation(row, text)}")


MANUAL_SAMPLE_OUT = loader.FFI_ROOT / "data" / "companies" / "pdf_evidence_manual_sample.json"


def manual_sample(size: int) -> list[dict]:
    """Deterministic stratified sample for manual review, with the page lines that carry each value.

    Strata: grade (strong / moderate) x statement type x whether the page declares a detectable
    unit. Within a stratum, observations are taken round-robin across companies (sorted by
    ticker and observation id, no randomness), so the sample spans companies and sectors.
    """
    registry = json.loads(loader.REGISTRY_PATH.read_text(encoding="utf-8"))
    by_obs = {r["observation_id"]: r for r in loader.load_rows()}
    cache = pdf_evidence.PdfTextCache()
    strata: dict[tuple, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    seen = set()
    for entry in sorted(registry["entries"], key=lambda e: (e["ticker"], e["period"])):
        if not entry.get("eligible") or entry.get("legacy_reference"):
            continue
        for obs in entry.get("evidence_observations") or []:
            oid = obs["observation_id"]
            row = by_obs.get(oid)
            if oid in seen or row is None or not obs.get("page_valid"):
                continue
            seen.add(oid)
            text = cache.page_text(obs["pdf_path"], obs["pdf_page"]) or ""
            checks = audit_observation(row, text)
            declared = pdf_evidence.declared_unit(text)
            key = (checks["grade"], row.get("statement_type"), declared is not None)
            strata[key][entry["ticker"]].append((entry, obs, row, text, checks, declared))
    # Round-robin over strata, and within each stratum over companies.
    queues = {k: [list(v[t]) for t in sorted(v)] for k, v in sorted(strata.items(), key=lambda kv: str(kv[0]))}
    picks, used_tickers_by_stratum = [], defaultdict(int)
    while len(picks) < size and any(any(q) for q in queues.values()):
        for key, company_queues in queues.items():
            if len(picks) >= size:
                break
            nonempty = [q for q in company_queues if q]
            if not nonempty:
                continue
            q = nonempty[used_tickers_by_stratum[key] % len(nonempty)]
            used_tickers_by_stratum[key] += 1
            picks.append(q.pop(0))
    out = []
    for entry, obs, row, text, checks, declared in picks:
        core = _value_token(row.get("original_value_text") or "") or "?"
        token = _token_re(core) if core != "?" else None
        lines = [ln.strip() for ln in text.splitlines() if token and token.search(ln)][:3]
        out.append({
            "ticker": entry["ticker"], "sector": entry.get("sector"), "report": entry["period"],
            "period": obs["period"], "metric": obs["metric"],
            "statement_type": row.get("statement_type"), "observation_id": obs["observation_id"],
            "stage_b_label": row.get("original_reported_label"),
            "stage_b_value_text": row.get("original_value_text"),
            "stage_b_unit": loader.effective_unit(row), "page_declared_unit": declared,
            "pdf_path": obs["pdf_path"], "pdf_page": obs["pdf_page"],
            "page_head": [ln.strip() for ln in text.splitlines()[:5]],
            "value_lines": lines, "checks": checks,
        })
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Strict PDF evidence audit")
    parser.add_argument("--sample", type=int, default=0)
    parser.add_argument("--manual-sample", type=int, default=0,
                        help="write a stratified sample with page excerpts for manual review")
    args = parser.parse_args(argv)
    audit = run_audit()
    OUT.write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT}")
    print(json.dumps({k: audit[k] for k in ("observations_audited", "grades", "checks",
                                             "registry_text_match_true")}, indent=2))
    if args.sample:
        print_sample(audit, args.sample)
    if args.manual_sample:
        sample = manual_sample(args.manual_sample)
        MANUAL_SAMPLE_OUT.write_text(json.dumps({
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "selection": manual_sample.__doc__.strip(),
            "size": len(sample),
            "observations": sample,
        }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Wrote {MANUAL_SAMPLE_OUT} ({len(sample)} observations)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
