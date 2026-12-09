"""Analyst report view: one structured, de-duplicated report per company-year (read-only).

Builds sections A–I of the FinSight analyst report from data that already exists:
the Mid-2 bundle (figures, verification, trust, independent sources), the stored writer
traces (reasoning anomalies, consistency differences) and, when present, the frozen Cause
Identification artefacts. Nothing is recalculated beyond simple differences between two
stored figures, nothing is written, and no explanation is invented: a section without
data says so or is left out.

Text fields mark numbers with **bold** markers; the browser escapes the text and turns the
markers into highlighted numbers. Evidence is referenced by ID and described once in
``evidence``, so the prose never carries raw evidence IDs.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent

# metric key, label, kind, higher-is-better (None = neutral)
METRICS = [
    ("Revenue", "Revenue", "money", True),
    ("NetIncome", "Net income", "money", True),
    ("GrossProfitMargin", "Gross profit margin", "pct", True),
    ("NetProfitMargin", "Net profit margin", "pct", True),
    ("CurrentRatio", "Current ratio", "ratio", True),
    ("DebtToEquity", "Debt-to-equity", "ratio", False),
]
SUPPORT_METRICS = [
    ("GrossProfit", "Gross profit", "money", True),
    ("TotalEquity", "Total equity", "money", True),
    ("TotalLiabilities", "Total liabilities", "money", None),
]
LABELS = {k: lbl for k, lbl, _, _ in METRICS + SUPPORT_METRICS}
KINDS = {k: kind for k, _, kind, _ in METRICS + SUPPORT_METRICS}
GOOD = {k: g for k, _, _, g in METRICS + SUPPORT_METRICS}


# ---------------------------------------------------------------- formatting
def _num(x: Any) -> float | None:
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def fmt(value: float | None, kind: str, cur: str = "PKR") -> str:
    """Consistent display: PKR in billions/millions, % with 2 decimals, ratios as x."""
    if value is None:
        return "—"
    if kind == "money":  # stored in billions
        sign = "-" if value < 0 else ""
        a = abs(value)
        return f"{sign}{cur} {a:,.1f}B" if a >= 1 else f"{sign}{cur} {a * 1000:,.0f}M"
    if kind == "pct":
        return f"{value:.2f}%"
    return f"{value:.2f}x"


def change(cur: float | None, prior: float | None, kind: str) -> dict[str, Any] | None:
    """Change between two stored figures; % for money, percentage points for %, x for ratios."""
    if cur is None or prior is None:
        return None
    diff = cur - prior
    if kind == "money":
        if prior == 0:
            return None
        pct = diff / abs(prior) * 100.0
        return {"value": pct, "unit": "%", "display": f"{pct:+.2f}%", "direction": _dir(pct)}
    if kind == "pct":
        return {"value": diff, "unit": "pp", "display": f"{diff:+.2f} pp", "direction": _dir(diff)}
    return {"value": diff, "unit": "x", "display": f"{diff:+.2f}x", "direction": _dir(diff)}


def _dir(x: float) -> str:
    return "flat" if abs(x) < 0.005 else ("up" if x > 0 else "down")


def _tone(metric: str, direction: str | None) -> str:
    good = GOOD.get(metric)
    if direction in (None, "flat") or good is None:
        return "neutral"
    return "good" if (direction == "up") == good else "bad"


def _b(text: str) -> str:
    return f"**{text}**"


# ---------------------------------------------------------------- inputs
def _report_json(bundle: dict[str, Any]) -> dict[str, Any]:
    path = (bundle.get("paths") or {}).get("report_json")
    if not path:
        return {}
    p = Path(path)
    if not p.is_absolute():
        p = REPO / "FinSight Final iteration" / p
        if not p.exists():
            p = REPO / path
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def causes_for(ticker: str, period: str) -> dict[str, Any]:
    """Frozen Cause Identification cards for one company-year; empty when none exist."""
    try:
        year = int(str(period).upper().replace("FY", ""))
    except ValueError:
        return {"available": False, "items": [], "note": "Period is not a fiscal year."}
    scripts = str(REPO / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    try:
        from platform_kernel.adapters import cause_identification as C  # noqa: WPS433

        if not C.causes_artefacts_available():
            return {"available": False, "items": [], "note": "Causes research artefacts are not present."}
        service = C._get_presentation_service()  # noqa: SLF001 - read-only presentation API
        service.ensure_loaded()
        cards = service.list_anomalies(ticker=ticker.upper(), financial_year=year)
        details = [service.anomaly_detail(c["explanation_id"]) for c in cards if c.get("explanation_id")]
    except Exception as error:  # noqa: BLE001 - never breaks the report
        return {"available": False, "items": [], "note": f"Causes research could not be read: {error}"}
    return {"available": True, "items": [d for d in details if d]}


# ---------------------------------------------------------------- builder
def build(bundle: dict[str, Any], causes: dict[str, Any] | None = None) -> dict[str, Any]:
    co = bundle.get("company") or {}
    cur = (co.get("currency") or "PKR").strip()
    P1, P0 = co.get("period"), co.get("prior_period")
    figures = bundle.get("figures") or {}
    if P0 and P0 not in figures:
        P0 = None
    snapshot = bundle.get("snapshot") or {}
    trust = bundle.get("trust") or {}
    report = bundle.get("report") or {}
    stored = _report_json(bundle)
    traces = stored.get("agent_traces") or {}

    def val(metric: str, period: str | None) -> float | None:
        return _num(((figures.get(period) or {}).get(metric) or {}).get("v")) if period else None

    # ------------------------------------------------ evidence catalogue
    status_of: dict[str, str] = {}
    for row in bundle.get("verification") or []:
        st = row.get("status") or "Unverifiable"
        for eid in row.get("evidence_ids") or []:
            prev = status_of.get(eid)
            if prev != "Contradicted" and (st == "Contradicted" or prev in (None, "Unverifiable")):
                status_of[eid] = st
    evidence: dict[str, dict[str, Any]] = {}
    for row in bundle.get("evidence") or []:
        eid = row.get("evidence_id")
        if not eid:
            continue
        evidence[eid] = {
            "id": eid, "metric": row.get("metric"), "period": row.get("period"),
            "value": row.get("value_display"), "source": row.get("source"),
            "page": row.get("pdf_page"), "pdf_url": row.get("pdf_url"),
            "kind": row.get("kind"), "formula": row.get("formula"),
            "status": status_of.get(eid, "Not a report claim"),
        }

    def refs(metric: str, period: str | None) -> list[str]:
        """Evidence IDs for one figure: the verified snapshot ID and the report's own ID."""
        out = []
        snap = (snapshot.get(metric) or {}).get(period) or {}
        if snap.get("id"):
            out.append(snap["id"])
            evidence.setdefault(snap["id"], {
                "id": snap["id"], "metric": metric, "period": period,
                "value": fmt(_num(snap.get("v")), KINDS.get(metric, "ratio"), cur),
                "source": snap.get("src"), "page": snap.get("page"), "pdf_url": None,
                "kind": "reference", "formula": None, "status": snap.get("status") or "Unverifiable"})
            evidence[snap["id"]]["status"] = snap.get("status") or evidence[snap["id"]]["status"]
        own = f"{co.get('ticker')}-{period}-{metric}"
        if own in evidence and own not in out:
            out.append(own)
        return out

    def status(metric: str, period: str | None) -> str | None:
        snap = (snapshot.get(metric) or {}).get(period) or {}
        if snap.get("status"):
            return snap["status"]
        prov = ((figures.get(period) or {}).get(metric) or {}).get("provenance")
        return "Derived" if prov == "derived" else None

    # ------------------------------------------------ C. key indicators
    indicators = []
    for metric, label, kind, _ in METRICS:
        v1, v0 = val(metric, P1), val(metric, P0)
        if v1 is None and v0 is None:
            continue
        ch = change(v1, v0, kind)
        indicators.append({
            "metric": metric, "label": label, "kind": kind,
            "current": fmt(v1, kind, cur), "prior": fmt(v0, kind, cur) if P0 else None,
            "current_value": v1, "prior_value": v0,
            "change": ch["display"] if ch else None,
            "direction": ch["direction"] if ch else None,
            "tone": _tone(metric, ch["direction"] if ch else None),
            "status": status(metric, P1), "evidence": refs(metric, P1),
            "derived": ((figures.get(P1) or {}).get(metric) or {}).get("provenance") == "derived",
        })
    ind = {r["metric"]: r for r in indicators}

    # ------------------------------------------------ B. executive summary (no repetition later)
    name = co.get("name") or co.get("ticker") or "The company"
    said: set[str] = set()
    summary: list[str] = []
    rev1, rev0 = val("Revenue", P1), val("Revenue", P0)
    if rev1 is not None:
        ch = change(rev1, rev0, "money")
        if ch:
            summary.append(f"{name} reported revenue of {_b(fmt(rev1, 'money', cur))} in {P1}, "
                           f"{'up' if ch['value'] > 0 else 'down'} {_b(format(abs(ch['value']), '.2f') + '%')} "
                           f"from {_b(fmt(rev0, 'money', cur))} in {P0}.")
        else:
            summary.append(f"{name} reported revenue of {_b(fmt(rev1, 'money', cur))} in {P1}"
                           + ("; no comparative year is available." if not P0 else "."))
        said.add("Revenue")
    ni1, ni0 = val("NetIncome", P1), val("NetIncome", P0)
    if ni1 is not None:
        word = "Net loss" if ni1 < 0 else "Net income"
        ch = change(ni1, ni0, "money")
        if ch and ch["direction"] != "flat":
            summary.append(f"{word} was {_b(fmt(ni1, 'money', cur))}, compared with "
                           f"{_b(fmt(ni0, 'money', cur))} in {P0} ({_b(ch['display'])}).")
        else:
            summary.append(f"{word} was {_b(fmt(ni1, 'money', cur))}.")
        said.add("NetIncome")
    nm = ind.get("NetProfitMargin")
    if nm and nm.get("change"):
        verb = {"up": "widened", "down": "narrowed", "flat": "was unchanged"}[nm["direction"]]
        summary.append(f"Net profit margin {verb} to {_b(nm['current'])}"
                       + (f" ({_b(nm['change'])})." if nm["direction"] != "flat" else "."))
        said.add("NetProfitMargin")

    # ------------------------------------------------ E. important findings (computed first so the
    # summary can name the most significant movement not already stated)
    findings = _findings(ind, val, P1, P0, cur, traces, refs, status, said)
    top = next((f for f in findings if f.get("metric") not in said), None)
    if top:
        summary.append(f"Most significant other point: {top['title'][0].lower() + top['title'][1:]} "
                       "(see Important findings).")
        said.add(top.get("metric"))

    # ------------------------------------------------ D. performance (new information only)
    perf = []
    gp1 = val("GrossProfit", P1)
    rev_text = []
    if gp1 is not None and rev1:
        rev_text.append(f"Gross profit was {_b(fmt(gp1, 'money', cur))}"
                        + (f", against {_b(fmt(val('GrossProfit', P0), 'money', cur))} in {P0}."
                           if val("GrossProfit", P0) is not None else "."))
    rch, nch = change(rev1, rev0, "money"), change(ni1, ni0, "money")
    if rch and nch and ni0 and ni0 > 0 and ni1 and ni1 > 0:
        faster = nch["value"] > rch["value"]
        rev_text.append(f"Net income {'grew faster than' if faster else 'did not keep pace with'} revenue, so "
                        f"{'more of each additional sale reached the bottom line' if faster else 'costs, finance charges or tax absorbed part of the change in sales'}.")
    perf.append({"id": "revenue", "title": "Revenue performance", "text": rev_text,
                 "chart": {"type": "bars", "unit": f"{cur} B", "series": [
                     {"label": LABELS[m], "points": [{"period": p, "value": val(m, p)} for p in (P0, P1) if p]}
                     for m in ("Revenue", "GrossProfit", "NetIncome") if val(m, P1) is not None]}})
    gm, prof_text = ind.get("GrossProfitMargin"), []
    if gm and nm and gm.get("current_value") is not None and nm.get("current_value") is not None:
        g, n = gm["current_value"], nm["current_value"]
        prof_text.append(f"Of every {cur} 100 of sales, {_b(f'{cur} {g:.2f}')} remained after direct costs and "
                         f"{_b(f'{cur} {n:.2f}')} after all expenses, finance costs and tax.")
        if gm.get("change") and gm["direction"] != "flat" and "GrossProfitMargin" not in said:
            prof_text.append(f"Gross margin {'improved' if gm['direction'] == 'up' else 'narrowed'} by "
                             f"{_b(gm['change'].lstrip('+-'))} from {_b(gm['prior'])}"
                             + (f" while net margin moved {_b(nm['change'])}." if nm.get("change") and "NetProfitMargin" not in said else "."))
    perf.append({"id": "profitability", "title": "Profitability", "text": prof_text,
                 "chart": {"type": "bars", "unit": "%", "series": [
                     {"label": LABELS[m], "points": [{"period": p, "value": val(m, p)} for p in (P0, P1) if p]}
                     for m in ("GrossProfitMargin", "NetProfitMargin") if val(m, P1) is not None]}})
    cr = ind.get("CurrentRatio")
    liq_text = []
    if cr and cr.get("current_value") is not None:
        x = cr["current_value"]
        liq_text.append(
            f"Current assets cover current liabilities {_b(f'{x:.2f} times')}: "
            + ("short-term obligations exceed liquid resources (below 1.0x)." if x < 1
               else "adequate cover, though below the 1.5x often treated as comfortable." if x < 1.5
               else "a comfortable short-term cushion (1.5x or more).")
            + (f" It {'rose' if cr['direction'] == 'up' else 'fell'} from {_b(cr['prior'])}."
               if cr.get("change") and cr["direction"] != "flat" and "CurrentRatio" not in said else ""))
    perf.append({"id": "liquidity", "title": "Liquidity", "text": liq_text,
                 "chart": {"type": "gauge", "metric": "CurrentRatio", "value": cr["current_value"] if cr else None,
                           "prior": cr["prior_value"] if cr else None, "max": 4, "zone": [1.5, 4],
                           "label": "Current ratio", "unit": "x"}})
    de = ind.get("DebtToEquity")
    sol_text = []
    tl1, te1 = val("TotalLiabilities", P1), val("TotalEquity", P1)
    if de and de.get("current_value") is not None:
        x = de["current_value"]
        sol_text.append(f"The company owes {_b(f'{cur} {x:.2f}')} for every {cur} 1 of equity"
                        + (f" (total liabilities {_b(fmt(tl1, 'money', cur))}, equity {_b(fmt(te1, 'money', cur))})"
                           if tl1 is not None and te1 is not None else "")
                        + (": it relies more on its own funds than on borrowing." if x < 1
                           else ": liabilities exceed equity, so creditors finance more of the business than owners."))
        if de.get("change") and de["direction"] != "flat" and "DebtToEquity" not in said:
            sol_text.append(f"Leverage {'increased' if de['direction'] == 'up' else 'decreased'} from {_b(de['prior'])}.")
    perf.append({"id": "solvency", "title": "Solvency", "text": sol_text,
                 "chart": {"type": "gauge", "metric": "DebtToEquity", "value": de["current_value"] if de else None,
                           "prior": de["prior_value"] if de else None, "max": 3, "zone": [0, 1],
                           "label": "Debt-to-equity", "unit": "x", "lower_is_better": True}})
    for p in perf:
        if not p["text"]:
            p["text"] = ["Not enough reported figures to analyse this area for the reported period(s)."]

    # ------------------------------------------------ E. important findings

    # ------------------------------------------------ F. verification and trust
    verification = _verification(bundle, trust, traces, cur)
    if trust.get("trust_score") is not None:
        comp = trust.get("components") or {}
        summary.append(
            f"Verification: {_b(str(comp.get('pdf_confirmed_claims', trust.get('pdf_confirmed_claims', 0))) + ' of ' + str(comp.get('total_claims', (bundle.get('summary') or {}).get('total_claims', 0))))} claims were "
            f"confirmed against the annual-report PDF, giving a Trust Score of {_b(str(trust['trust_score']))} "
            f"({trust.get('status_label', '').lower()}).")

    # ------------------------------------------------ G. temporal anomalies and causes
    temporal = _causes_section(causes or {"available": False, "items": []}, co, P1)

    # ------------------------------------------------ H. limitations
    limitations = []
    if not P0:
        limitations.append("Single reporting period: no year-over-year comparison is made.")
    derived = [r["label"] for r in indicators if r["derived"]] + (
        (bundle.get("header") or {}).get("derived_fields") or [])
    if derived:
        limitations.append("Some inputs are derived from reported figures (e.g. total liabilities = "
                           "total assets − equity), not read directly: " + ", ".join(dict.fromkeys(derived)) + ".")
    for item in (trust.get("checks_not_performed") or [])[:4]:
        limitations.append(f"Not checked: {item}.")
    limitations.append("Same-source checks confirm the report matches the extracted annual-report data, "
                       "not that the issuer's accounting is correct.")
    limitations.append("Historical analysis only: no forecast or investment recommendation.")

    return {
        "available": True,
        "header": {
            "company": name, "ticker": co.get("ticker"), "period": P1, "prior_period": P0,
            "basis": co.get("basis"), "currency": cur, "sector": co.get("sector"),
            "generated_at": report.get("generated_at") or stored.get("generated_at"),
            "generation_mode": report.get("generation_mode"),
            "generation_mode_label": "AI Writer (Groq)" if report.get("llm_used") else "Template Writer (Offline)",
            "generation_mode_note": report.get("mode_note"),
        },
        "kpis": _kpis(ind, trust),
        "executive_summary": summary[:5],
        "indicators": indicators,
        "performance": perf,
        "findings": findings,
        "verification": verification,
        "temporal": temporal,
        "limitations": limitations,
        "methodology": {
            "trust": trust.get("methodology"), "calculation": trust.get("calculation"),
            "changes": "Money changes are % of the prior year; margin changes are percentage points "
                       "(pp); ratio changes are absolute (x). All values come from the stored "
                       "cleaned figures and Python-computed metrics; nothing is recalculated here.",
            "generation": report.get("mode_note"),
        },
        "evidence": sorted(evidence.values(), key=lambda e: (str(e.get("period")), str(e.get("metric")), e["id"])),
    }


def _kpis(ind: dict[str, dict], trust: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for metric in ("Revenue", "NetIncome", "NetProfitMargin"):
        r = ind.get(metric)
        if r:
            out.append({k: r.get(k) for k in ("metric", "label", "current", "prior", "change",
                                                 "direction", "tone", "status", "evidence")})
    if trust.get("trust_score") is not None:
        out.append({"metric": "TrustScore", "label": "Trust Score", "current": f"{trust['trust_score']}",
                    "prior": None, "change": None, "direction": None, "tone": "neutral",
                    "status": trust.get("status_label"), "evidence": [], "gauge": trust["trust_score"]})
    return out


WHY = {
    "Revenue": "Revenue drives every other line: a large move changes the scale of the business.",
    "NetIncome": "Profit is what remains for shareholders after all costs; large swings affect "
                 "dividends and retained capital.",
    "GrossProfitMargin": "Gross margin shows pricing power over the direct cost of sales.",
    "NetProfitMargin": "Net margin shows how much of each sale is kept after all expenses.",
    "CurrentRatio": "Below 1.0x, short-term liabilities exceed current assets, so the company "
                    "depends on new cash flow or financing to meet them.",
    "DebtToEquity": "Higher leverage increases finance costs and sensitivity to interest rates.",
}


def _findings(ind, val, P1, P0, cur, traces, refs, status, said=frozenset()) -> list[dict[str, Any]]:
    """Movements and thresholds worth a card. A comparison the summary already states in full
    is not repeated unless it crosses a warning threshold (loss, liquidity, leverage)."""
    out: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(metric, title, what, score):
        r = ind.get(metric) or {}
        nums = [{"label": f"{r.get('label', LABELS.get(metric, metric))} {P1}", "value": r.get("current")}]
        if P0 and r.get("prior") not in (None, "—"):
            nums.append({"label": f"{P0}", "value": r.get("prior")})
        if r.get("change"):
            nums.append({"label": "Change", "value": r["change"], "tone": r.get("tone")})
        out.append({"metric": metric, "title": title, "what": what, "numbers": nums, "change": r.get("change"),
                    "why": WHY.get(metric, ""), "evidence": refs(metric, P1),
                    "status": status(metric, P1) or "Not checked", "score": score,
                    "tone": r.get("tone", "neutral")})
        seen.add(metric)

    for metric in ("Revenue", "NetIncome"):
        r = ind.get(metric)
        v1, v0 = val(metric, P1), val(metric, P0)
        if metric == "NetIncome" and v1 is not None and v1 < 0:
            add(metric, "Net loss for the year",
                f"The company reported a net loss of {_b(r['current'])}.", 100)
            continue
        if r and r.get("change") and v0 and metric not in said:
            pct = (v1 - v0) / abs(v0) * 100
            if abs(pct) >= 15:
                add(metric, f"{LABELS[metric]} {'jumped' if pct > 0 else 'fell sharply'}",
                    f"{LABELS[metric]} moved {_b(r['change'])}, from {_b(r['prior'])} to {_b(r['current'])}.",
                    abs(pct))
    for metric in ("GrossProfitMargin", "NetProfitMargin"):
        r = ind.get(metric)
        if r and r.get("change") and r.get("prior_value") is not None and metric not in said:
            d = r["current_value"] - r["prior_value"]
            if abs(d) >= 2:
                add(metric, f"{LABELS[metric]} {'expanded' if d > 0 else 'compressed'}",
                    f"{LABELS[metric]} moved {_b(r['change'])}, from {_b(r['prior'])} to {_b(r['current'])}.",
                    abs(d) * 5)
    cr = ind.get("CurrentRatio")
    if cr and cr.get("current_value") is not None and cr["current_value"] < 1:
        add("CurrentRatio", "Current liabilities exceed current assets",
            f"The current ratio is {_b(cr['current'])}, below 1.0x.", 60)
    de = ind.get("DebtToEquity")
    if de and de.get("current_value") is not None and (
            de["current_value"] >= 1 or (de.get("prior_value") is not None
                                         and abs(de["current_value"] - de["prior_value"]) >= 0.2)):
        add("DebtToEquity", "Leverage is high" if de["current_value"] >= 1 else "Leverage changed materially",
            f"Debt-to-equity is {_b(de['current'])}" + (f", from {_b(de['prior'])}." if de.get("prior") not in (None, "—") else "."),
            50 if de["current_value"] >= 1 else 30)
    # Formula-level anomalies flagged by the reasoning agent (stored trace, not re-derived).
    for a in ((traces.get("reasoning") or {}).get("anomalies") or []):
        ids = a.get("evidence_ids") or []
        metric = next((m for m in LABELS if any(i.endswith("-" + m) for i in ids)), None)
        if metric in seen or not a.get("message"):
            continue
        r = ind.get(metric) or {}
        out.append({"metric": metric, "title": str(a.get("code", "anomaly")).replace("_", " ").capitalize(),
                    "what": a["message"], "numbers": [{"label": r.get("label", ""), "value": r.get("current")}] if r else [],
                    "why": WHY.get(metric or "", ""), "evidence": ids, "status": status(metric, P1) if metric else "Not checked",
                    "score": 55, "tone": "bad"})
    out.sort(key=lambda f: -f["score"])
    return out[:5]


def _verification(bundle, trust, traces, cur) -> dict[str, Any]:
    comp = trust.get("components") or {}
    claims = []
    for row in bundle.get("verification") or []:
        claims.append({"claim_id": row.get("claim_id"), "metric": row.get("metric"),
                       "period": row.get("period"), "claimed": row.get("claimed_display"),
                       "verified": row.get("verified_display"), "status": row.get("status"),
                       "mode": row.get("verification_mode"), "source": row.get("source"),
                       "page": row.get("pdf_page"), "reason": row.get("reason"),
                       "evidence": row.get("evidence_ids") or []})
    ext = bundle.get("external_verification") or {}
    eff = trust.get("external_source") or {}
    mismatches, restated = [], []
    for r in ext.get("results") or []:
        if r.get("scope") != "report":
            continue
        row = {"metric": r.get("metric"), "period": r.get("fiscal_year"), "basis": r.get("basis"),
               "finsight": r.get("primary_value_display"), "independent": r.get("independent_value_display"),
               "difference": r.get("pct_difference_display"), "reason": r.get("explanation"),
               "reason_code": r.get("reason_code"), "status": r.get("status")}
        if r.get("status") == "Mismatch":
            mismatches.append(row)
        elif r.get("status") == "Restated":
            restated.append(row)
    seen = {(d["metric"], d["period"]) for d in restated}
    cross = []
    for d in ((traces.get("consistency") or {}).get("cross_source_differences") or []):
        key = (d.get("metric"), d.get("period"))
        if key in seen:
            continue
        seen.add(key)
        cross.append({"metric": d.get("metric"), "period": d.get("period"),
                      "report_value": d.get("generation_value"), "reference_value": d.get("reference_value"),
                      "difference": d.get("delta"), "status": d.get("status"),
                      "note": "May reflect a restatement in the later filing."})
    for d in bundle.get("restatement_diffs") or []:
        key = (d.get("metric"), d.get("period"))
        if key not in seen:
            seen.add(key)
            restated.append({"metric": d.get("metric"), "period": d.get("period"),
                             "reason": d.get("note") or d.get("reason") or "Restatement difference",
                             "status": "Restated"})
    sm = bundle.get("summary") or {}
    return {
        "trust_score": trust.get("trust_score"), "label": trust.get("status_label"),
        "headline": trust.get("headline"), "calculation": trust.get("calculation"),
        "counts": {
            "pdf_confirmed": comp.get("pdf_confirmed_claims", trust.get("pdf_confirmed_claims")),
            "same_source_only": comp.get("limited_independence_claims", trust.get("limited_independence_claims")),
            "contradicted": comp.get("contradicted_claims", sm.get("contradicted")),
            "unverifiable": comp.get("unverifiable_claims", sm.get("unverifiable")),
            "total": comp.get("total_claims", sm.get("total_claims")),
        },
        "coverage_pct": trust.get("evidence_coverage_pct"),
        "independent": {"providers": eff.get("providers") or [], "figures": eff.get("figures"),
                        "compared": eff.get("compared"), "verified": eff.get("verified"),
                        "mismatched": eff.get("mismatched"),
                        "unexplained": eff.get("mismatched_unexplained"),
                        "not_comparable": (eff.get("basis_mismatch") or 0) + (eff.get("period_mismatch") or 0)
                        + (eff.get("insufficient") or 0),
                        "unavailable": eff.get("unavailable")},
        "independent_mismatches": mismatches,
        "cross_source_differences": cross,
        "restatements": restated,
        "claims": claims,
    }


def _causes_section(causes: dict[str, Any], co: dict[str, Any], period: str | None) -> dict[str, Any]:
    items = []
    for d in causes.get("items") or []:
        a, e = d.get("anomaly") or {}, d.get("explanation") or {}
        metric = str(a.get("target_metric") or "").replace("_", " ")
        unit_cur = a.get("currency") or "PKR"

        def money(x):
            x = _num(x)
            return None if x is None else fmt(x / 1e9, "money", unit_cur)
        pct = a.get("percentage_change") if a.get("percentage_change_valid") else None
        items.append({
            "id": a.get("explanation_id"),
            "metric": metric, "basis": a.get("reporting_basis"),
            "basis_differs": bool(co.get("basis") and a.get("reporting_basis")
                                  and _basis(co.get("basis")) != _basis(a.get("reporting_basis"))),
            "anomaly": {
                "classification": a.get("anomaly_classification"), "score": _num(a.get("anomaly_score")),
                "direction": a.get("change_direction"),
                "previous": money(a.get("previous_value")), "current": money(a.get("current_value")),
                "change": money(a.get("absolute_change")),
                "pct": f"{pct:+.2f}%" if _num(pct) is not None else None,
                "years": f"FY{a.get('previous_financial_year')} → FY{a.get('financial_year')}",
            },
            "explanation": {
                "classification": e.get("classification"), "reason": e.get("classification_reason"),
                "narrative": e.get("narrative"), "unresolved": e.get("unresolved_questions"),
                "limitations": e.get("limitations"),
            },
            "confidence": e.get("evidence_strength"),
            "impacts": [i.get("impact_category") or i.get("category") for i in d.get("impacts") or []
                        if (i.get("impact_category") or i.get("category"))],
            "evidence": [_source_ref(s) for s in (d.get("source_references") or d.get("evidence") or [])][:6],
        })
    return {"available": bool(items), "items": items,
            "note": None if items else (causes.get("note") or
                                        f"No temporal anomaly research exists for {co.get('ticker')} {period}.")}


def _basis(b: Any) -> str:
    b = str(b).lower()
    return "standalone" if b in ("separate", "standalone", "unconsolidated", "un-consolidated") else b


def _source_ref(s: Any) -> str:
    if not isinstance(s, dict):
        return str(s)
    parts = [s.get(k) for k in ("source_document", "document", "source", "statement", "line_item",
                                "metric", "page", "evidence_id") if s.get(k) not in (None, "")]
    return " · ".join(str(p) for p in parts[:4]) or json.dumps(s, default=str)[:120]
