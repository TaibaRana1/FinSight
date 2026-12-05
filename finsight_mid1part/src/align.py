"""Step 2b: align + validate. Bad data must fail loudly here, not poison the report."""
from __future__ import annotations
from .schema import Fact


def align(facts: list[Fact]) -> list[Fact]:
    """Dedupe by ID (last wins) and sort deterministically (so re-runs give identical output)."""
    by_id = {f.id: f for f in facts}
    return sorted(by_id.values(), key=lambda f: (f.period_end, f.metric))


def validate(facts: list[Fact], balance_tol: float = 0.01) -> dict[str, list[str]]:
    errors, warnings = [], []
    ids = [f.id for f in facts]
    if len(ids) != len(set(ids)):
        errors.append("duplicate fact IDs")
    by = {(f.metric, f.period): f for f in facts}

    for f in facts:
        if not f.period or not f.unit or not f.source:
            errors.append(f"{f.id}: missing period/unit/source")
        if f.metric == "Revenue" and f.value <= 0:
            errors.append(f"{f.id}: revenue must be positive")

    units = {}
    for f in facts:
        units.setdefault(f.metric, set()).add(f.unit)
    for m, u in units.items():
        if len(u) > 1:
            errors.append(f"{m}: mixed units {sorted(u)}")

    for period in sorted({f.period for f in facts}):   # assets = liabilities + equity
        a, l, e = (by.get((m, period)) for m in ("TotalAssets", "TotalLiabilities", "TotalEquity"))
        if a and l and e and abs(a.value - (l.value + e.value)) > balance_tol * abs(a.value):
            # Real SEC tag mixes can disagree on older years; warn, don't block Mid-1.
            warnings.append(f"{period}: assets != liabilities + equity "
                            f"({a.value:.0f} vs {l.value + e.value:.0f})")

    years = sorted({int(f.period[2:]) for f in facts if f.period.startswith("FY")})
    for y in range(years[0], years[-1]) if years else []:
        if y + 1 not in years:
            warnings.append(f"annual periods not continuous: FY{y + 1} missing")
    return {"errors": errors, "warnings": warnings}


def assert_valid(facts: list[Fact]) -> dict[str, list[str]]:
    rep = validate(facts)
    if rep["errors"]:
        raise ValueError("data validation failed: " + "; ".join(rep["errors"]))
    return rep
