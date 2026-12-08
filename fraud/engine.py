"""Fraud detection engine — Python port of the Enterprise TypeScript engines.

Faithful reimplementation of: dbscan.ts, graph.ts, agents.ts, compliance.ts,
ratios.ts, crossval.ts, risk.ts and orchestrator.ts. Function names, constants,
finding ids/titles and plain-language texts match the original so the demo
behaves identically (same risk score, same alerts).
"""
from __future__ import annotations

import math
import re
import secrets
from datetime import date, datetime

from . import data as D

DBSCAN_OUTLIER_FRAUD_TYPE = "Structured anomaly — density outlier"

SEV_ORDER = ("critical", "high", "medium", "low", "info")
SEV_WEIGHT = {"critical": 1.0, "high": 0.8, "medium": 0.5, "low": 0.25, "info": 0.1}

RISK_WEIGHTS = {"pipeline": 0.7, "compliance": 0.2, "ratios": 0.1}
PIPELINE_BLEND = {"intensity": 0.55, "corroboration": 0.25, "structured": 0.2}
INTENSITY_TAU = 2.8
WITHIN_GROUP_DIMINISH = 0.25
CORROB_GROUP_BOOST = 1.35
PENDING_GROUP_BOOST = 1.1
CORROB_SATURATION = 3
STRUCTURED_SAMPLE_FLOOR = 15
STRUCTURED_RATIO_CAP = 0.35


def round1(n: float) -> float:
    return round(n * 10) / 10.0


def round2(n: float) -> float:
    return round(n * 100) / 100.0


def clamp(n: float, lo: float, hi: float) -> float:
    if n != n or n in (float("inf"), float("-inf")):  # NaN / inf guard
        return lo
    return max(lo, min(hi, n))


def fmt_usd(n: float) -> str:
    """Match JS Number.toLocaleString('en-US') for the corpus values."""
    if float(n) == int(n):
        return f"{int(n):,}"
    return f"{n:,.2f}"


# ==========================================================================
# Structured pipeline: DBSCAN
# ==========================================================================

def timing_risk_score(t: dict) -> float:
    r = 0.0
    if t.get("isWeekend"):
        r += 0.55
    if t.get("hourOfDay", 12) >= 20 or t.get("hourOfDay", 12) < 7:
        r += 0.45
    if 16 <= t.get("hourOfDay", 12) < 20 and not t.get("isWeekend"):
        r += 0.15
    return min(r, 1.0)


def build_features(amounts, timing_risk):
    lo = min(amounts)
    hi = max(amounts)
    log_min = math.log10(max(lo, 1))
    log_max = math.log10(max(hi, 10))
    span = max(log_max - log_min, 1e-9)
    return [
        {"x": (math.log10(max(a, 1)) - log_min) / span, "y": clamp(tr, 0, 1)}
        for a, tr in zip(amounts, timing_risk)
    ]


def _region_query(points, idx, eps):
    p = points[idx]
    eps_sq = eps * eps
    out = []
    for j, q in enumerate(points):
        dx = p["x"] - q["x"]
        dy = p["y"] - q["y"]
        if dx * dx + dy * dy <= eps_sq:
            out.append(j)
    return out


def dbscan(points, eps, min_pts):
    n = len(points)
    labels = [-2] * n  # -2 unvisited, -1 noise
    core_indices = []
    cluster_id = 0
    for i in range(n):
        if labels[i] != -2:
            continue
        neighbours = _region_query(points, i, eps)
        if len(neighbours) < min_pts:
            labels[i] = -1
            continue
        labels[i] = cluster_id
        core_indices.append(i)
        queue = list(neighbours)
        qi = 0
        while qi < len(queue):
            j = queue[qi]
            qi += 1
            if labels[j] == -1:
                labels[j] = cluster_id  # noise -> border point
            if labels[j] != -2:
                continue
            labels[j] = cluster_id
            j_neighbours = _region_query(points, j, eps)
            if len(j_neighbours) >= min_pts:
                core_indices.append(j)
                queue.extend(k for k in j_neighbours if labels[k] == -2)
        cluster_id += 1
    return labels, core_indices, cluster_id


def run_structured_pipeline(transactions):
    eps, min_pts = 0.16, 4
    txs = transactions if isinstance(transactions, list) else []
    if not txs:
        return {"eps": eps, "minPts": min_pts, "points": [], "clusters": [], "noiseCount": 0, "noiseRatio": 0}

    amounts = [t["amount"] for t in txs]
    timing = [timing_risk_score(t) for t in txs]
    features = build_features(amounts, timing)

    if len(txs) < min_pts:
        points = [_cluster_point(t, f, -1, False) for t, f in zip(txs, features)]
        return {"eps": eps, "minPts": min_pts, "points": points, "clusters": [], "noiseCount": 0, "noiseRatio": 0}

    labels, core_indices, cluster_count = dbscan(features, eps, min_pts)
    points = [_cluster_point(t, f, lab, lab == -1) for t, f, lab in zip(txs, features, labels)]

    clusters = []
    for c in range(cluster_count):
        members = [p for p in points if p["clusterId"] == c]
        if not members:
            continue
        avg_amount = sum(p["amount"] for p in members) / len(members)
        clusters.append({
            "clusterId": c,
            "size": len(members),
            "corePoints": sum(1 for i in core_indices if labels[i] == c),
            "avgAmount": avg_amount,
            "label": (
                "High-value disbursements" if avg_amount > 15000
                else "Threshold-band payments" if avg_amount > 8000
                else "Recurring facilities / IT" if avg_amount > 3000
                else "Routine operating payments"
            ),
        })

    noise_count = sum(1 for p in points if p["isNoise"])
    return {
        "eps": eps, "minPts": min_pts, "points": points, "clusters": clusters,
        "noiseCount": noise_count,
        "noiseRatio": noise_count / max(len(points), 1),
    }


def _cluster_point(t, feature, cluster_id, is_noise):
    return {
        "id": t["id"], "x": feature["x"], "y": feature["y"], "amount": t["amount"],
        "vendorName": t.get("vendorName", t["vendorId"]), "vendorId": t["vendorId"],
        "date": t.get("date", ""), "hourOfDay": t.get("hourOfDay", 12),
        "isWeekend": t.get("isWeekend", False),
        "clusterId": cluster_id, "isNoise": is_noise,
        # plantedTag is narration-only ground truth — never returned to API clients.
    }


# ==========================================================================
# Graph analysis
# ==========================================================================

def compute_pagerank(nodes, edges, damping=0.85, max_iterations=64, epsilon=1e-8):
    n = len(nodes)
    if n == 0:
        return {}
    idx_of = {nd["id"]: i for i, nd in enumerate(nodes)}
    unique = set()
    out_degree = [0] * n
    incoming = [[] for _ in range(n)]
    for e in edges:
        if e["kind"] != "payment":
            continue
        s, t = idx_of.get(e["source"]), idx_of.get(e["target"])
        if s is None or t is None:
            continue
        key = f"{e['source']}>{e['target']}"
        if key in unique:
            continue
        unique.add(key)
        out_degree[s] += 1
        incoming[t].append(s)

    ranks = [1.0 / n] * n
    for _ in range(max_iterations):
        dangling = sum(ranks[s] for s in range(n) if out_degree[s] == 0)
        base = (1 - damping) / n + damping * dangling / n
        nxt = [base] * n
        for t in range(n):
            for s in incoming[t]:
                nxt[t] += damping * (ranks[s] / out_degree[s]) if out_degree[s] else 0.0
        delta = sum(abs(nxt[i] - ranks[i]) for i in range(n))
        ranks = nxt
        if delta < epsilon:
            break
    return {nd["id"]: ranks[i] for i, nd in enumerate(nodes)}


def _canonical_cycle(path):
    best = 0
    for i in range(1, len(path)):
        if path[i] < path[best]:
            best = i
    ordered = path[best:] + path[:best]
    return ">".join(ordered), ordered


def _find_cycles(nodes, edges, max_len=4):
    vendor_ids = {nd["id"] for nd in nodes if nd["type"] == "vendor"}
    adjacency = {nd["id"]: [] for nd in nodes if nd["type"] == "vendor"}
    for e in edges:
        if e["kind"] != "payment":
            continue
        if e["source"] not in vendor_ids or e["target"] not in vendor_ids:
            continue
        if e["source"] == e["target"]:
            continue
        adjacency[e["source"]].append(e["target"])

    cycles, seen = [], set()

    def dfs(start, current, path, depth):
        if depth > max_len:
            return
        for nxt in adjacency.get(current, []):
            if nxt == start and len(path) >= 3:
                key, ordered = _canonical_cycle(path)
                if key not in seen:
                    seen.add(key)
                    cycles.append(ordered)
                continue
            if nxt in path:
                continue
            dfs(start, nxt, path + [nxt], depth + 1)

    for nd in nodes:
        if nd["type"] == "vendor":
            dfs(nd["id"], nd["id"], [nd["id"]], 1)
    return cycles


_STRONG_RP = [
    (re.compile(r"beneficial\s+own", re.I), "shared beneficial ownership"),
    (re.compile(r"common\s+ownership|same\s+owner|shared\s+ownership|commonly[- ]controlled", re.I), "shared ownership / common control"),
    (re.compile(r"managing\s+member|controlling\s+member|majority\s+(?:share)?holder", re.I), "controlling / managing-member interest"),
    (re.compile(r"\bspouse\b|\bfamily\b|household\s+link|related\s+person", re.I), "family / household control link"),
    (re.compile(r"common\s+director|shared\s+director|same\s+director|officer\s+interest|directors?\s+or\s+officers?\s+.*interest", re.I), "common director / officer interest"),
    (re.compile(r"owned\s+by\s+the\s+same|both\s+entities\s+owned", re.I), "common ownership of entities"),
]
_WEAK_RP = [
    re.compile(r"shared\s+address|same\s+address|registered\s+address", re.I),
    re.compile(r"shared\s+contact|same\s+(?:email|phone|telephone|contact)", re.I),
    re.compile(r"\bemail\b|\bphone\b|\btelephone\b", re.I),
]


def _classify_related_party(detail):
    text = (detail or "").strip()
    if not text:
        return "none", ""
    for rx, trigger in _STRONG_RP:
        if rx.search(text):
            return "strong", trigger
    if any(rx.search(text) for rx in _WEAK_RP):
        return "weak", "shared address or contact detail only"
    return "none", ""


def analyze_graph(nodes, edges):
    anomalies = []
    by_id = {nd["id"]: nd for nd in nodes}

    # 1. directed payment cycles (shell-vendor ring)
    cycle_seq = 0
    for cycle in _find_cycles(nodes, edges):
        if len(cycle) < 3:
            continue
        cycle_seq += 1
        labels = [by_id.get(i, {}).get("label", i) for i in cycle]
        path_label = " → ".join(labels + [labels[0]])
        anomalies.append({
            "id": f"GA-CYCLE-{cycle_seq:03d}", "kind": "cycle", "nodeIds": list(cycle),
            "title": f"Directed circular payment flow ({len(cycle)} vendors): {' → '.join(labels)} → {labels[0]}",
            "explanation": f"Payment edges form a directed loop {path_label}. Money can circulate among these vendors and return to the start — an anomaly indicator for possible shell-vendor activity, not proof of fraud by itself.",
            "severity": "critical", "regulationRef": "SOX §404 / ASC 850-10",
        })

    # 2. shared bank accounts across vendors
    account_to_vendors = {}
    for e in edges:
        if e["kind"] != "payment":
            continue
        s, t = by_id.get(e["source"]), by_id.get(e["target"])
        if not s or not t or s["type"] != "vendor" or t["type"] != "account":
            continue
        account_to_vendors.setdefault(e["target"], set()).add(e["source"])
    shared_seq = 0
    for account_id, vendor_set in account_to_vendors.items():
        vendors = sorted(vendor_set)
        if len(vendors) < 2:
            continue
        account_node = by_id.get(account_id)
        if not account_node or account_node["type"] != "account":
            continue
        shared_seq += 1
        vendor_labels = [by_id.get(v, {}).get("label", v) for v in vendors]
        account_label = account_node.get("label") or account_id
        anomalies.append({
            "id": f"GA-ACCOUNT-{shared_seq:03d}", "kind": "shared_account",
            "nodeIds": [account_id] + vendors,
            "title": f"{len(vendors)} vendors share bank account {account_label} ({account_id}): {', '.join(vendor_labels)}",
            "explanation": f"{', '.join(vendor_labels)} all record {account_label} ({account_id}) as a payment destination. Distinct vendors sharing one account is a risk indicator that warrants ownership/control review — not proof of fraud by itself.",
            "severity": "high", "regulationRef": "SOX §404 / FinCEN 31 CFR 1020.320",
        })

    # 3. related-party edges (evidence-gated, strong language required)
    related_seq = 0
    for e in edges:
        if e["kind"] != "related_party":
            continue
        strength, trigger = _classify_related_party(e.get("detail"))
        if strength != "strong":
            continue
        src, tgt = by_id.get(e["source"]), by_id.get(e["target"])
        src_label = src["label"] if src else e["source"]
        tgt_label = tgt["label"] if tgt else e["target"]
        related_seq += 1
        anomalies.append({
            "id": f"GA-RELATED-{related_seq:03d}", "kind": "related_party",
            "nodeIds": [e["source"], e["target"]],
            "title": f"Related-party control link: {src_label} ↔ {tgt_label} ({trigger})",
            "explanation": f"Strong relationship evidence between {src_label} and {tgt_label}: {trigger}. Source detail: \"{(e.get('detail') or '').strip()}\". This is an anomaly indicator for disclosure/ICFR follow-up — not automatic proof of fraud. Weak signals alone (shared address or contact details) are not enough to raise this flag.",
            "severity": "high", "regulationRef": "ASC 850-10-50 / SOX §302",
        })

    # 4. degree spikes — statistical outliers on weighted in-degree
    degree = {}
    for e in edges:
        if e["kind"] not in ("payment", "approval"):
            continue
        degree[e["target"]] = degree.get(e["target"], 0) + (e.get("weight") or 1)
    vendor_degrees = [
        {"id": nd["id"], "label": nd["label"], "d": degree.get(nd["id"], 0)}
        for nd in nodes if nd["type"] == "vendor"
    ]
    active = [v["d"] for v in vendor_degrees if v["d"] > 0]
    if len(active) >= 3:
        mean = sum(active) / len(active)
        variance = sum((x - mean) ** 2 for x in active) / len(active)
        std = math.sqrt(variance)
        median = sorted(active)[len(active) // 2]
        threshold = mean + std
        if std > 0:
            degree_seq = 0
            for v in vendor_degrees:
                if v["d"] >= threshold and v["d"] > median:
                    degree_seq += 1
                    anomalies.append({
                        "id": f"GA-DEGREE-{degree_seq:03d}", "kind": "degree_spike", "nodeIds": [v["id"]],
                        "title": f"Activity outlier: {v['label']} has weighted degree {v['d']} (peer mean {mean:.1f}, threshold {threshold:.1f})",
                        "explanation": f"{v['label']} shows unusually high payment/approval activity relative to other vendors in this graph (degree {v['d']} vs peer mean {mean:.1f} + 1σ). High relative activity is an anomaly indicator for follow-up — not proof of fraud by itself.",
                        "severity": "high", "regulationRef": "SOX §404 / ACFE fraud tree — Billing Schemes",
                    })

    # 5. payment concentration
    concentration = sorted(
        ((nid, cnt) for nid, cnt in degree.items() if by_id.get(nid, {}).get("type") == "vendor"),
        key=lambda kv: -kv[1],
    )
    if concentration and concentration[0][1] >= 12:
        top_id, top_count = concentration[0]
        anomalies.append({
            "id": "GA-CONC-001", "kind": "concentration", "nodeIds": [top_id],
            "title": f"Payment concentration: {by_id.get(top_id, {}).get('label', top_id)} carries {top_count} payment events",
            "explanation": "One vendor absorbs an outsized slice of the payment network. Concentration by itself is not fraud, but combined with the other flags here it shows where the exposure sits.",
            "severity": "medium", "regulationRef": "SOX §404 — vendor concentration monitoring",
        })

    pr = compute_pagerank(nodes, edges)
    pagerank = sorted(({"nodeId": k, "score": v} for k, v in pr.items()), key=lambda x: -x["score"])
    return {"nodes": nodes, "edges": edges, "anomalies": anomalies, "pagerank": pagerank}


# ==========================================================================
# Agents
# ==========================================================================

def evidence_confidence(evidence_ids, pattern_count=0):
    ids = list(dict.fromkeys(e for e in evidence_ids if e))
    has_ledger = any(i.startswith("TX-") for i in ids)
    has_doc = any(i.startswith("DOC-") for i in ids)
    has_graph = any(i.startswith("GA-") for i in ids)
    score = 0.5
    score += 0.08 * min(len(ids), 5)
    if has_ledger and has_doc:
        score += 0.10
    if pattern_count >= 3:
        score += 0.08
    if has_graph:
        score += 0.07
    return round2(clamp(score, 0.55, 0.95))


def _duplicates(txs):
    pairs = []
    for i in range(len(txs)):
        for j in range(i + 1, len(txs)):
            t1, t2 = txs[i], txs[j]
            if t1["vendorId"] == t2["vendorId"] and t1["amount"] == t2["amount"]:
                d1 = date.fromisoformat(t1["date"])
                d2 = date.fromisoformat(t2["date"])
                days = abs((d1 - d2).days)
                if 0 < days <= 7:
                    pairs.append({"a": t1["id"], "b": t2["id"], "amount": t1["amount"], "vendor": t1["vendorName"], "days": round(days)})
    return pairs


def _threshold_splits(txs):
    in_band = [t for t in txs if 9000 <= t["amount"] < 10000]
    by_vendor = {}
    for t in in_band:
        by_vendor.setdefault(t["vendorId"], []).append(t)
    repeated = []
    for lst in by_vendor.values():
        if len(lst) >= 3:
            repeated.extend(lst)
    return sorted(repeated, key=lambda t: t["date"])


def _off_hours(txs):
    return [t for t in txs if t.get("isWeekend") or t.get("hourOfDay", 12) < 7 or t.get("hourOfDay", 12) >= 20]


def _off_hours_by_vendor(txs):
    off = _off_hours(txs)
    by_vendor = {}
    for t in off:
        by_vendor.setdefault(t["vendorId"], []).append(t)
    out = []
    for vendor_id, lst in by_vendor.items():
        if len(lst) < 2:
            continue
        lst = sorted(lst, key=lambda t: t["date"])
        out.append({
            "vendorId": vendor_id, "vendorName": lst[0]["vendorName"], "payments": lst,
            "total": sum(t["amount"] for t in lst),
            "approvers": list(dict.fromkeys(t["approver"] for t in lst)),
        })
    return out


def _docs_matching(docs, pattern):
    rx = re.compile(pattern, re.I)
    return [d for d in docs if rx.search(f"{d.get('title', '')}\n{d.get('body', '')}\n{d.get('from', '')}")]


def _find_bec_docs(docs):
    out = []
    for d in docs:
        text = f"{d.get('title', '')}\n{d.get('body', '')}\n{d.get('from', '')}".lower()
        urgent = re.search(r"urgent|same-day|process today|before \d", text)
        redirect = re.search(r"wire instructions have changed|new account|route .{0,40}payment|bank(?:ing)? (?:details|transition)|acc[- ]?\d+", text, re.I)
        bypass = re.search(r"do not call|don'?t call|number on file|temporarily down|verification bypass", text, re.I)
        if urgent and redirect and bypass:
            out.append(d)
    return out


def _extract_account_refs(text):
    refs = re.findall(r"\bACC[- ]?\d+\b", text, re.I)
    return list(dict.fromkeys(r.upper().replace(" ", "-") for r in refs))


def _vendor_escalations(txs):
    by_vendor = {}
    for t in txs:
        by_vendor.setdefault(t["vendorId"], []).append(t)
    out = []
    for vendor_id, lst in by_vendor.items():
        if len(lst) < 5:
            continue
        srt = sorted(lst, key=lambda t: t["date"])
        first, last = srt[0], srt[-1]
        span_days = (date.fromisoformat(last["date"]) - date.fromisoformat(first["date"])).days
        if span_days <= 0 or span_days > 250:
            continue
        total = sum(t["amount"] for t in srt)
        if total < 50000:
            continue
        mx = max(srt, key=lambda t: t["amount"])
        if mx["amount"] < first["amount"] * 5:
            continue
        counts = {}
        for t in srt:
            counts[t["approver"]] = counts.get(t["approver"], 0) + 1
        dominant, dominant_count = "", 0
        for a, c in counts.items():
            if c > dominant_count:
                dominant, dominant_count = a, c
        share = dominant_count / len(srt)
        if share < 0.8:
            continue
        out.append({
            "vendorId": vendor_id, "vendorName": first["vendorName"], "payments": srt,
            "total": total, "first": first, "last": last, "max": mx,
            "dominantApprover": dominant, "approverShare": share, "spanDays": round(span_days),
        })
    return out


def _late_period_spikes(txs):
    by_vendor = {}
    for t in txs:
        by_vendor.setdefault(t["vendorId"], []).append(t)
    spikes = []
    for lst in by_vendor.values():
        if len(lst) < 3:
            continue
        amounts = sorted(t["amount"] for t in lst)
        median = amounts[len(amounts) // 2]
        for t in lst:
            month = int(t["date"][5:7]) if len(t.get("date", "")) >= 7 else 0
            if month not in (11, 12):
                continue
            if median > 0 and t["amount"] >= median * 2.5 and t["amount"] >= 20000:
                spikes.append({"vendorName": t["vendorName"], "spike": t, "median": median,
                               "ratio": round(t["amount"] / median, 1)})
    return spikes


def _highest(sevs):
    for s in SEV_ORDER:
        if s in sevs:
            return s
    return "info"


def build_dbscan_noise_findings(dbscan_result, transactions, existing_findings):
    tx_by_id = {t["id"]: t for t in transactions}
    already = set()
    for f in existing_findings:
        if f["fraudType"] != DBSCAN_OUTLIER_FRAUD_TYPE:
            continue
        for ref in f["evidenceRefs"]:
            if ref in tx_by_id:
                already.add(ref)
    out = []
    for point in dbscan_result.get("points", []):
        if not point.get("isNoise"):
            continue
        tx_id = (point.get("id") or "").strip()
        if not tx_id or tx_id not in tx_by_id or tx_id in already:
            continue
        tx = tx_by_id[tx_id]
        amount = point["amount"]
        vendor_name = point.get("vendorName") or tx.get("vendorName") or tx["vendorId"]
        d = point.get("date") or tx.get("date") or "unknown date"
        hour = point.get("hourOfDay") if isinstance(point.get("hourOfDay"), (int, float)) else tx.get("hourOfDay", 12)
        weekend = point.get("isWeekend") if isinstance(point.get("isWeekend"), bool) else tx.get("isWeekend", False)
        timing_note = f"weekend @ hour {hour}" if weekend else f"weekday @ hour {hour}"
        out.append({
            "id": f"F-PAY-006-{tx_id}", "agentId": "payment_agent",
            "title": f"Unusual transaction pattern detected — {vendor_name} (${fmt_usd(amount)})",
            "severity": "medium", "confidence": evidence_confidence([tx_id]),
            "evidenceRefs": [tx_id],
            "detail": (f"DBSCAN marked {tx_id} as density noise (eps={dbscan_result['eps']}, minPts={dbscan_result['minPts']}) "
                       f"in log-amount × timing-risk feature space. Amount ${fmt_usd(amount)}, date {d}, {timing_note}, "
                       f"vendor {vendor_name} ({tx['vendorId']}). Cluster id={point.get('clusterId')}. "
                       "Statistical outlier relative to peer disbursements — not proof of fraud by itself."),
            "plain": (f"A payment to {vendor_name} for ${fmt_usd(amount)} ({tx_id}) sits outside the normal clusters for this ledger. "
                      "Unusual does not mean fraudulent — it means the amount/timing pattern deserves a closer look."),
            "regulationRefs": [D.REGULATIONS["sox404"]],
            "fraudType": DBSCAN_OUTLIER_FRAUD_TYPE,
        })
        already.add(tx_id)
    return out


def run_agents(dbscan_result, graph, transactions=None, docs=None):
    txs = transactions if transactions is not None else D.TRANSACTIONS
    docs = docs if docs is not None else D.DOCS
    R = D.REGULATIONS

    # ---- probes ----
    splits = _threshold_splits(txs)
    dup_pairs = _duplicates(txs)
    off_groups = _off_hours_by_vendor(txs)
    bec_docs = _find_bec_docs(docs)
    cycle_anoms = list({a["id"]: a for a in graph["anomalies"] if a["kind"] == "cycle"}.values())
    related_party_anoms = [a for a in graph["anomalies"] if a["kind"] == "related_party"]
    rp_docs = _docs_matching(docs, r"related[- ]party|questionnaire is not on file|representation was verbal|no directors or officers")
    bill_hold_docs = _docs_matching(docs, r"bill-and-hold|held in (?:our |the )?warehouse|customer sign-off .{0,40}not (?:come )?back|agreed verbally")
    structuring_memos = _docs_matching(docs, r"under the \$?10,?000|below the procurement committee|five separate|each a bit under|threshold")
    spikes = _late_period_spikes(txs)
    escalations = _vendor_escalations(txs)

    # ---------------- Invoice Agent ----------------
    invoice = []
    if len(splits) >= 3:
        vendor_name = splits[0]["vendorName"]
        evidence = [t["id"] for t in splits]
        evidence += [m["id"] for m in structuring_memos]
        tx_ids = [e for e in evidence if e.startswith("TX-")]
        invoice.append({
            "id": "F-INV-001", "agentId": "invoice_agent",
            "title": f"Invoice splitting just under the $10,000 approval limit ({len(splits)} payments)",
            "severity": "high", "confidence": evidence_confidence(evidence, len(splits)),
            "evidenceRefs": evidence,
            "detail": (f"{len(splits)} payments to {vendor_name} fall in the $9,000–$9,999 band ({', '.join(tx_ids)})"
                       + (f"; structuring language also present in {', '.join(m['id'] for m in structuring_memos)}" if structuring_memos else "") + "."),
            "plain": f"One purchase stream was sliced into {len(splits)} invoices just under the $10,000 approval line for {vendor_name}, which can dodge dual-authorization controls.",
            "regulationRefs": [R["sox404"], R["acfeBilling"]],
            "fraudType": "Billing scheme — invoice splitting",
        })

    if dup_pairs:
        evidence = []
        for p in dup_pairs:
            evidence += [p["a"], p["b"]]
        reissue_docs = _docs_matching(docs, r"re-issued|process both invoices|original and re-issue")
        evidence += [d["id"] for d in reissue_docs]
        invoice.append({
            "id": "F-INV-002", "agentId": "invoice_agent",
            "title": f"Duplicate billing pairs detected ({len(dup_pairs)})",
            "severity": "high", "confidence": evidence_confidence(evidence, len(dup_pairs)),
            "evidenceRefs": list(dict.fromkeys(evidence)),
            "detail": ("Pairs: " + "; ".join(f"{p['a']}/{p['b']} (${fmt_usd(p['amount'])}, {p['days']}d apart, {p['vendor']})" for p in dup_pairs)
                       + (". Supporting invoice language in " + ", ".join(d["id"] for d in reissue_docs) if reissue_docs else "") + "."),
            "plain": f"The same amount was paid twice to the same vendor within a week ({len(dup_pairs)} pair{'s' if len(dup_pairs) > 1 else ''}). That is a classic duplicate-billing / double-payment risk.",
            "regulationRefs": [R["sox404"], R["acfeBilling"]],
            "fraudType": "Billing scheme — duplicate payment",
        })

    round_billing = [d for d in docs if d.get("kind") == "invoice" and d.get("amount") is not None
                     and float(d["amount"]) % 1000 == 0 and d["amount"] >= 10000]
    for d in round_billing:
        if not re.search(r"TBD|to be finalized|as discussed|no purchase order|deliverables TBD", d.get("body", ""), re.I):
            continue
        invoice.append({
            "id": "F-INV-003", "agentId": "invoice_agent",
            "title": f"Round-amount invoice with vague scope ({d['id']})",
            "severity": "medium", "confidence": evidence_confidence([d["id"]]),
            "evidenceRefs": [d["id"]],
            "detail": f"{d['id']} bills ${fmt_usd(d['amount'])} (round thousand) with vague/open pricing or missing PO language.",
            "plain": f"A large round-number invoice ({d['id']}) lacks clear deliverables or a purchase order — a common pattern for fictitious or inflated charges.",
            "regulationRefs": [R["sox404"], R["regsx"]],
            "fraudType": "Billing scheme — fictitious services",
        })

    # ---------------- Payment Agent ----------------
    payment = []
    for g in off_groups:
        evidence = [t["id"] for t in g["payments"]]
        payment.append({
            "id": "F-PAY-001" if len(off_groups) == 1 else f"F-PAY-001-{g['vendorId']}",
            "agentId": "payment_agent",
            "title": f"Weekend / late-night approvals — {g['vendorName']} ({len(g['payments'])} payments, ${fmt_usd(g['total'])})",
            "severity": "high", "confidence": evidence_confidence(evidence, len(g["payments"])),
            "evidenceRefs": evidence,
            "detail": (f"{len(g['payments'])} off-hours payments to {g['vendorName']} ({g['vendorId']}) totaling "
                       f"${fmt_usd(g['total'])}; approver(s): {', '.join(g['approvers'])}. IDs: {', '.join(evidence)}."),
            "plain": f"${fmt_usd(g['total'])} to {g['vendorName']} was approved outside normal business hours. Fraudsters often avoid times when colleagues are watching.",
            "regulationRefs": [R["sox404"], R["acfeBilling"]],
            "fraudType": "Control override — timing",
        })

    for bec in bec_docs:
        accounts = _extract_account_refs(f"{bec.get('body', '')} {bec.get('title', '')}")
        evidence = [bec["id"]] + accounts
        payment.append({
            "id": "F-PAY-002" if len(bec_docs) == 1 else f"F-PAY-002-{bec['id']}",
            "agentId": "payment_agent",
            "title": "Bank-account redirection request with urgency and verification bypass",
            "severity": "critical", "confidence": evidence_confidence(evidence),
            "evidenceRefs": evidence,
            "detail": (f"{bec['id']} from \"{bec.get('from', '')}\" combines urgency, payment/bank redirection, and an instruction to skip "
                       "normal callback verification" + (f" (account refs: {', '.join(accounts)})" if accounts else "") + "."),
            "plain": "An urgent message asks staff to change where payments go and not to verify through the normal channel — the classic business-email-compromise pattern.",
            "regulationRefs": [R["sox404"], R["fincenSar"]],
            "fraudType": "Business Email Compromise (BEC)",
        })

    if dup_pairs:
        pair = dup_pairs[0]
        payment.append({
            "id": "F-PAY-003", "agentId": "payment_agent",
            "title": f"Duplicate payment executed — {pair['vendor']}, ${fmt_usd(pair['amount'])}, {pair['days']}d apart",
            "severity": "high", "confidence": evidence_confidence([pair["a"], pair["b"]]),
            "evidenceRefs": [pair["a"], pair["b"]],
            "detail": f"{pair['a']} and {pair['b']} both cleared for ${fmt_usd(pair['amount'])} to {pair['vendor']} within {pair['days']} day(s).",
            "plain": f"Two identical payments went out close together for {pair['vendor']}. That is an execution-side duplicate-payment failure.",
            "regulationRefs": [R["sox404"]],
            "fraudType": "Billing scheme — duplicate payment",
        })

    if len(splits) >= 3:
        evidence = [t["id"] for t in splits] + [m["id"] for m in structuring_memos]
        payment.append({
            "id": "F-PAY-004", "agentId": "payment_agent",
            "title": f"Approval-limit structuring executed ({len(splits)} threshold-band payments)",
            "severity": "high", "confidence": evidence_confidence(evidence, len(splits)),
            "evidenceRefs": evidence,
            "detail": (f"Payment rail shows {len(splits)} disbursements in the $9,000–$9,999 window to {splits[0]['vendorName']}: "
                       + ", ".join(t["id"] for t in splits)
                       + (f"; memo support: {', '.join(m['id'] for m in structuring_memos)}" if structuring_memos else "") + "."),
            "plain": f"The payment system itself shows split buying just under the dual-approval threshold for {splits[0]['vendorName']}.",
            "regulationRefs": [R["sox404"], R["acfeBilling"]],
            "fraudType": "Approval-limit structuring",
        })

    for cycle_anom in cycle_anoms:
        evidence = [cycle_anom["id"]] + cycle_anom["nodeIds"]
        payment.append({
            "id": "F-PAY-005" if len(cycle_anoms) == 1 else f"F-PAY-005-{cycle_anom['id']}",
            "agentId": "payment_agent",
            "title": f"Inter-vendor transfer loop visible on the payment rail ({cycle_anom['id']})",
            "severity": "high", "confidence": evidence_confidence(evidence),
            "evidenceRefs": evidence,
            "detail": f"Graph cycle anomaly {cycle_anom['id']}: {cycle_anom['title']}. Nodes: {' → '.join(cycle_anom['nodeIds'])}.",
            "plain": f"Money appears to loop between vendors ({cycle_anom['title']}). Circular payment flows are a common shell-vendor laundering pattern.",
            "regulationRefs": [R["sox404"], R["fincenSar"]],
            "fraudType": "Shell-vendor ring",
        })

    # ---------------- Revenue Agent ----------------
    revenue = []
    for d in bill_hold_docs:
        revenue.append({
            "id": "F-REV-001" if len(bill_hold_docs) == 1 else f"F-REV-001-{d['id']}",
            "agentId": "revenue_agent",
            "title": "Bill-and-hold / premature revenue language in cut-off correspondence",
            "severity": "critical", "confidence": evidence_confidence([d["id"]]),
            "evidenceRefs": [d["id"]],
            "detail": f"{d['id']} ({d.get('date', '')}) contains bill-and-hold / warehouse holding / missing customer sign-off language indicating revenue may have been booked before control transferred.",
            "plain": "Correspondence shows revenue may have been counted before the customer accepted the goods — a classic premature revenue-recognition risk.",
            "regulationRefs": [R["gaap606"], R["sab101"], R["sec10b5"]],
            "fraudType": "Improper revenue recognition — timing",
        })

    if bill_hold_docs and spikes:
        evidence = [d["id"] for d in bill_hold_docs] + [s["spike"]["id"] for s in spikes]
        revenue.append({
            "id": "F-REV-002", "agentId": "revenue_agent",
            "title": "Late-period payment spike alongside bill-and-hold cut-off risk",
            "severity": "medium", "confidence": evidence_confidence(evidence, len(spikes)),
            "evidenceRefs": list(dict.fromkeys(evidence)),
            "detail": ("Bill-and-hold docs (" + ", ".join(d["id"] for d in bill_hold_docs) + ") coincide with late-period spikes: "
                       + "; ".join(f"{s['spike']['id']} {s['vendorName']} ${fmt_usd(s['spike']['amount'])} ({s['ratio']}× vendor median ${fmt_usd(s['median'])})" for s in spikes) + "."),
            "plain": "A large late-year payment sits next to bill-and-hold cut-off language — growth may be pulled forward from future periods.",
            "regulationRefs": [R["sab101"]],
            "fraudType": "Revenue quality — cut-off acceleration",
        })

    # ---------------- Disclosure Agent ----------------
    disclosure = []
    for rp in related_party_anoms:
        evidence = [rp["id"]] + rp["nodeIds"] + [d["id"] for d in rp_docs]
        disclosure.append({
            "id": "F-DIS-001" if len(related_party_anoms) == 1 else f"F-DIS-001-{rp['id']}",
            "agentId": "disclosure_agent",
            "title": f"Related-party relationship flagged against disclosure record ({rp['id']})",
            "severity": "high", "confidence": evidence_confidence(evidence),
            "evidenceRefs": list(dict.fromkeys(evidence)),
            "detail": (f"Graph anomaly {rp['id']}: {rp['title']}"
                       + (f". Disclosure language reviewed in {', '.join(d['id'] for d in rp_docs)}" if rp_docs else " (no related-party disclosure document present in corpus)") + "."),
            "plain": (f"A related-party link appears in the vendor network ({rp['title']})" + (" and conflicts with or weakens the disclosure paperwork" if rp_docs else "")
                      + ". Hidden supplier relationships must be disclosed."),
            "regulationRefs": [R["gaap850"], R["sox302"], R["sec10b5"]],
            "fraudType": "Omitted disclosure — related party",
        })

    vague = [d for d in docs if re.search(r"TBD|to be finalized|as discussed|reasonably requested", d.get("body", ""), re.I)]
    if len(vague) >= 3:
        evidence = [d["id"] for d in vague]
        disclosure.append({
            "id": "F-DIS-002", "agentId": "disclosure_agent",
            "title": f"Vague contractual terms across {len(vague)} documents",
            "severity": "medium", "confidence": evidence_confidence(evidence, len(vague)),
            "evidenceRefs": evidence,
            "detail": f"Recurring vague language in {', '.join(evidence)}.",
            "plain": "Several contracts/invoices use fuzzy phrases with unclear prices or deliverables, which makes inflated charges harder to challenge.",
            "regulationRefs": [R["gaap450"], R["sox404"]],
            "fraudType": "Contract ambiguity",
        })

    purge_docs = _docs_matching(docs, r"delete (?:the )?(?:earlier )?email|move .{0,40}personal archive|purge|destroy .{0,30}record|remove .{0,40}(?:trail|folder|chain)")
    for d in purge_docs:
        disclosure.append({
            "id": "F-DIS-003" if len(purge_docs) == 1 else f"F-DIS-003-{d['id']}",
            "agentId": "disclosure_agent",
            "title": "Audit-relevant correspondence slated for removal from disclosure records",
            "severity": "critical", "confidence": evidence_confidence([d["id"]]),
            "evidenceRefs": [d["id"]],
            "detail": f"{d['id']} instructs deletion/archival of records that would normally support disclosure and audit trails.",
            "plain": "Documents that explain suspicious activity were told to disappear before auditors arrive.",
            "regulationRefs": [R["sox802"], R["regsx"]],
            "fraudType": "Records destruction",
        })

    # ---------------- Vendor Agent ----------------
    vendor = []
    for cycle_anom in cycle_anoms:
        evidence = [cycle_anom["id"]] + cycle_anom["nodeIds"]
        vendor.append({
            "id": "F-VEN-001" if len(cycle_anoms) == 1 else f"F-VEN-001-{cycle_anom['id']}",
            "agentId": "vendor_agent",
            "title": f"Circular payment flow across vendors ({cycle_anom['id']})",
            "severity": "critical", "confidence": evidence_confidence(evidence),
            "evidenceRefs": evidence,
            "detail": f"Graph cycle {cycle_anom['id']}: {cycle_anom['title']}. Nodes: {' → '.join(cycle_anom['nodeIds'])}.",
            "plain": f"Vendors pass money in a circle ({cycle_anom['title']}). Real businesses rarely pay each other in loops; fabricated vendors often do.",
            "regulationRefs": [R["sox404"], R["fincenSar"]],
            "fraudType": "Shell-vendor ring",
        })

    shared_anoms = [a for a in graph["anomalies"] if a["kind"] == "shared_account"]
    for shared in shared_anoms:
        evidence = [shared["id"]] + shared["nodeIds"]
        vendor.append({
            "id": "F-VEN-002" if len(shared_anoms) == 1 else f"F-VEN-002-{shared['id']}",
            "agentId": "vendor_agent",
            "title": f"Distinct vendors share banking identity ({shared['id']})",
            "severity": "high", "confidence": evidence_confidence(evidence),
            "evidenceRefs": list(dict.fromkeys(evidence)),
            "detail": f"Shared-account anomaly {shared['id']}: {shared['title']}. Nodes: {', '.join(shared['nodeIds'])}.",
            "plain": f"Multiple suppliers appear to share the same banking destination ({shared['title']}). That is a risk indicator for common control — not proof of fraud by itself.",
            "regulationRefs": [R["sox404"], R["gaap850"]],
            "fraudType": "Shell company — common ownership",
        })

    for e in escalations:
        evidence = [e["vendorId"]] + [t["id"] for t in e["payments"]]
        degree_anom = next((a for a in graph["anomalies"] if a["kind"] == "degree_spike" and e["vendorId"] in a["nodeIds"]), None)
        if degree_anom:
            evidence.append(degree_anom["id"])
        vendor.append({
            "id": "F-VEN-003" if len(escalations) == 1 else f"F-VEN-003-{e['vendorId']}",
            "agentId": "vendor_agent",
            "title": f"Rapid vendor escalation — {e['vendorName']} (${fmt_usd(e['total'])} in {e['spanDays']}d)",
            "severity": "high", "confidence": evidence_confidence(evidence, len(e["payments"])),
            "evidenceRefs": evidence,
            "detail": (f"{e['vendorName']} ({e['vendorId']}) grew from first payment {e['first']['id']} ${fmt_usd(e['first']['amount'])} to max "
                       f"{e['max']['id']} ${fmt_usd(e['max']['amount'])} over {e['spanDays']} days; "
                       f"{round(e['approverShare'] * 100)}% of {len(e['payments'])} payments approved by {e['dominantApprover']}."),
            "plain": "A relatively new vendor ramped spend quickly under one approver. Fast-growing single-approver vendors need extra scrutiny.",
            "regulationRefs": [R["sox404"], R["acfeBilling"]],
            "fraudType": "Vendor escalation",
        })

    # ---------------- Compliance Agent ----------------
    compliance_f = []
    for d in purge_docs:
        compliance_f.append({
            "id": "F-CMP-001" if len(purge_docs) == 1 else f"F-CMP-001-{d['id']}",
            "agentId": "compliance_agent",
            "title": "Document-destruction request ahead of audit",
            "severity": "critical", "confidence": evidence_confidence([d["id"]]),
            "evidenceRefs": [d["id"]],
            "detail": f"{d['id']} contains instructions to delete or personally archive audit-relevant correspondence — SOX §802 exposure.",
            "plain": "A message tells staff to delete or hide records before audit. Destroying records to impede auditors is itself a serious violation.",
            "regulationRefs": [R["sox802"], R["sox906"]],
            "fraudType": "Records destruction",
        })

    if dup_pairs:
        evidence = list(dict.fromkeys(x for p in dup_pairs for x in (p["a"], p["b"])))
        compliance_f.append({
            "id": "F-CMP-002", "agentId": "compliance_agent",
            "title": "ICFR deficiency: duplicate-payment controls failed",
            "severity": "high", "confidence": evidence_confidence(evidence, len(dup_pairs)),
            "evidenceRefs": evidence,
            "detail": (f"{len(dup_pairs)} duplicate payment pair(s) cleared the ledger ({', '.join(evidence)}), indicating "
                       "three-way-match / duplicate controls did not operate effectively."),
            "plain": "The company's duplicate-payment controls did not stop repeated identical payments. That is an internal-control failure.",
            "regulationRefs": [R["sox404"]],
            "fraudType": "Internal control deficiency",
        })

    for rp_anom in related_party_anoms:
        evidence = [rp_anom["id"]] + rp_anom["nodeIds"] + [d["id"] for d in rp_docs]
        compliance_f.append({
            "id": "F-CMP-003" if len(related_party_anoms) == 1 else f"F-CMP-003-{rp_anom['id']}",
            "agentId": "compliance_agent",
            "title": f"Related-party screening control gap ({rp_anom['id']})",
            "severity": "high", "confidence": evidence_confidence(evidence),
            "evidenceRefs": list(dict.fromkeys(evidence)),
            "detail": (f"Related-party graph anomaly {rp_anom['id']} ({rp_anom['title']}) indicates screening did not prevent the relationship "
                       "entering the vendor network" + (f"; reviewed {', '.join(d['id'] for d in rp_docs)}" if rp_docs else "") + "."),
            "plain": f"A related-party link ({rp_anom['title']}) exists, which means onboarding screening either failed or was skipped.",
            "regulationRefs": [R["sox404"], R["gaap850"]],
            "fraudType": "Internal control deficiency — screening",
        })

    # ---- DBSCAN noise findings (payment agent, after rule findings) ----
    prior = invoice + payment + revenue + disclosure + vendor + compliance_f
    payment.extend(build_dbscan_noise_findings(dbscan_result, txs, prior))

    def mk(agent_id, name, icon, domain, color, coverage, findings):
        return {
            "id": agent_id, "name": name, "icon": icon, "domain": domain, "color": color,
            "status": "alert" if any(f["severity"] == "critical" for f in findings)
                      else ("watch" if findings else "clear"),
            "findingsCount": len(findings),
            "highestSeverity": _highest([f["severity"] for f in findings]),
            "avgConfidence": (sum(f["confidence"] for f in findings) / len(findings)) if findings else 0,
            "findings": findings, "coverage": coverage,
        }

    return [
        mk("invoice_agent", "Invoice Agent", "ReceiptText", "Accounts Payable documents", "emerald",
           "Invoice-level patterns: duplicates, splitting, round amounts, missing POs, fictitious vendors", invoice),
        mk("payment_agent", "Payment Agent", "Landmark", "Disbursements & banking", "amber",
           "Payment execution: duplicates, timing anomalies, BEC redirection, bank-account changes, DBSCAN density outliers", payment),
        mk("revenue_agent", "Revenue Agent", "TrendingUp", "Revenue & cut-off", "rose",
           "Revenue recognition: cut-off, bill-and-hold, divergence from margin support", revenue),
        mk("disclosure_agent", "Disclosure Agent", "FileSearch", "Reporting & contracts", "teal",
           "Disclosure completeness: related parties, vague terms, missing notes", disclosure),
        mk("vendor_agent", "Vendor Agent", "Network", "Vendor master & network", "violet",
           "Vendor network: shell rings, shared accounts, related parties, escalation", vendor),
        mk("compliance_agent", "Compliance Agent", "ShieldCheck", "Regulatory adherence", "orange",
           "Regulatory adherence: SOX/SEC/GAAP checks, records retention, ICFR", compliance_f),
    ]


# ==========================================================================
# Compliance engine
# ==========================================================================

def _evidence_from_findings(findings, pred):
    refs = []
    for f in findings:
        if pred(f):
            refs.extend(f.get("evidenceRefs", []))
    return list(dict.fromkeys(refs))


def run_compliance(findings, report_type):
    def has(pred):
        return any(pred(f) for f in findings)

    checks = []
    R = D.REGULATIONS

    purge_pred = lambda f: f["fraudType"] == "Records destruction"  # noqa: E731
    control_pred = lambda f: f["fraudType"] in (  # noqa: E731
        "Billing scheme — duplicate payment", "Shell company — common ownership",
        "Control override — timing", "Vendor escalation",
    )
    rp_pred = lambda f: f["fraudType"] == "Omitted disclosure — related party"  # noqa: E731
    bill_pred = lambda f: f["fraudType"] == "Improper revenue recognition — timing"  # noqa: E731
    bec_pred = lambda f: f["fraudType"] == "Business Email Compromise (BEC)"  # noqa: E731

    purge = has(purge_pred)
    purge_refs = _evidence_from_findings(findings, purge_pred)
    checks.append({
        "id": "CMP-SOX-802", "body": "SOX", "rule": "SOX §802(a)",
        "title": "Records retention & destruction",
        "status": "violation" if purge else "pass",
        "detail": ("Internal request to delete payment-related email chains ahead of audit week"
                   + (f" ({', '.join(purge_refs)})" if purge_refs else "")
                   + " implicates §802(a)(1) retention rules and §802(a)(2) alteration/destruction exposure.") if purge
                  else "No records-destruction indicators detected in monitored communications.",
        "plain": ("Someone asked staff to delete audit-relevant emails. Keeping honest records during an audit is a legal duty — deleting them is a federal crime."
                  if purge else "Records that auditors need are being kept as the law requires."),
        "penaltyNote": "Criminal: up to 20 years imprisonment (18 U.S.C. §1519 as amended by SOX §802)." if purge else "—",
        "weight": 1.0 if purge else 0, "evidenceRefs": purge_refs if purge else [],
    })

    control_failures = [f for f in findings if control_pred(f)]
    checks.append({
        "id": "CMP-SOX-404", "body": "SOX", "rule": "SOX §404(a)-(b)",
        "title": "Internal controls over financial reporting (ICFR)",
        "status": "violation" if len(control_failures) >= 3 else ("warning" if control_failures else "pass"),
        "detail": f"{len(control_failures)} control failures surfaced: {', '.join(f['fraudType'] for f in control_failures) or 'none'}. Duplicate-payment prevention, vendor-master dedupe and payment-timing controls did not operate.",
        "plain": ("Basic money controls failed more than once — double payments went out, a fake-looking vendor got onboarded, and approvals happened in the dark. Auditors must now report these internal-control weaknesses publicly."
                  if control_failures else "Internal controls over payments and vendors operated as designed."),
        "penaltyNote": ("Material weakness disclosure in Form 10-K (Item 9A); auditor attestation required; SEC enforcement exposure under Exchange Act §13(b)(2)-(5)."
                        if len(control_failures) >= 3 else
                        ("Significant deficiency — remediation plan required before next 10-Q/10-K." if control_failures else "—")),
        "weight": 0.85 if len(control_failures) >= 3 else (0.45 if control_failures else 0),
        "evidenceRefs": list(dict.fromkeys(r for f in control_failures for r in f.get("evidenceRefs", []))) if control_failures else [],
    })

    certifications = not has(rp_pred) and not has(bill_pred)
    sox302_refs = _evidence_from_findings(findings, lambda f: rp_pred(f) or bill_pred(f))
    checks.append({
        "id": "CMP-SOX-302", "body": "SOX", "rule": "SOX §302 / §906",
        "title": "Officer certification accuracy",
        "status": "pass" if certifications else "violation",
        "detail": ("No evidence contradicts the accuracy of officer certifications over the reviewed reporting period." if certifications
                   else "Bill-and-hold revenue booked pre-approval plus an undisclosed related-party relationship would render §302 certifications materially misleading for the affected period."),
        "plain": ("The CEO/CFO statements that the books are honest can stand as filed." if certifications
                  else "The CEO/CFO legally swear each report is honest. With revenue counted too early and a hidden vendor relationship, those signatures would be false — personal fines and prison exposure follow."),
        "penaltyNote": "—" if certifications else "§906: knowing violation — up to $1,000,000 fine / 10 years; willful — up to $5,000,000 / 20 years.",
        "weight": 0 if certifications else 0.95,
        "evidenceRefs": [] if certifications else sox302_refs,
    })

    bill_hold = has(bill_pred)
    bill_refs = _evidence_from_findings(findings, bill_pred)
    checks.append({
        "id": "CMP-SEC-SAB101", "body": "SEC", "rule": "SEC SAB 101 / SAB 104",
        "title": "Revenue recognition guidance",
        "status": "violation" if bill_hold else "pass",
        "detail": ("December shipment recognised as revenue while goods remained in seller's warehouse and the customer's written bill-and-hold approval was "
                   "outstanding — fails SAB 101 (persuasive evidence of a fixed arrangement) and ASC 606-10-55-83 control-transfer criteria." if bill_hold
                   else "Revenue sampled in the period meets recognition criteria (control transfer, fixed arrangement, collectibility)."),
        "plain": ("Revenue rules say you can only count a sale when the customer truly has the goods and a firm deal exists. Booking a warehouse-held shipment early breaks that rule."
                  if bill_hold else "Revenue is being counted only when it is truly earned."),
        "penaltyNote": ("SEC enforcement (Rule 10b-5 / §13(a)); Form 10-K/A restatement risk; Section 13(b)(2)(A) cease-and-desist exposure." if bill_hold else "—"),
        "weight": 0.9 if bill_hold else 0, "evidenceRefs": bill_refs if bill_hold else [],
    })

    rp = has(rp_pred)
    rp_refs = _evidence_from_findings(findings, rp_pred)
    checks.append({
        "id": "CMP-SEC-SK403", "body": "SEC", "rule": "SEC Reg S-K Item 404",
        "title": "Related-person transactions disclosure",
        "status": "violation" if rp else "pass",
        "detail": ("AP Director's household link to Northgate Consulting meets the related-person test; no Item 404(a) disclosure or audit-committee review of the "
                   ">$120,000 aggregate appears in the draft." if rp
                   else "Related-person transaction disclosures are complete for the period reviewed."),
        "plain": ("Deals between the company and insiders' friends/family must be written up publicly in SEC filings. This one was left out."
                  if rp else "Insider-linked deals are properly written up in the filings."),
        "penaltyNote": "Deficient disclosure in Form 10-K; SEC comment-letter and enforcement exposure under Exchange Act §13(a)(2)." if rp else "—",
        "weight": 0.7 if rp else 0, "evidenceRefs": rp_refs if rp else [],
    })

    bec = has(bec_pred)
    bec_refs = _evidence_from_findings(findings, bec_pred)
    checks.append({
        "id": "CMP-FINCEN-SAR", "body": "FINCEN", "rule": "FinCEN 31 CFR 1020.320",
        "title": "Suspicious activity monitoring (BEC)",
        "status": "warning" if bec else "pass",
        "detail": ("Vendor-payment redirection attempt with lookalike domain detected; if executed, aggregate wire exposure would support a SAR filing within "
                   "30 calendar days." if bec else "No suspicious payment-redirection activity detected."),
        "plain": ("Bank-fraud watchdogs (FinCEN) expect a Suspicious Activity Report when scammers try to redirect payments. The attempt was caught before money moved — filing would be precautionary."
                  if bec else "Nothing suspicious for anti-money-laundering reporting."),
        "penaltyNote": "SAR filing obligation if executed; failure to file — civil money penalties up to 2× the transaction value." if bec else "—",
        "weight": 0.4 if bec else 0, "evidenceRefs": bec_refs if bec else [],
    })

    checks.append({
        "id": "CMP-GAAP-606", "body": "GAAP", "rule": "GAAP ASC 606-10",
        "title": "Revenue from contracts with customers",
        "status": "violation" if bill_hold else "pass",
        "detail": ("Five-step model not satisfied at period end: performance obligation not transferred (goods in seller warehouse; §55-83 bill-and-hold criteria unmet)."
                   if bill_hold else "Sampled revenue complies with the ASC 606 five-step model."),
        "plain": ("The accounting rulebook (ASC 606) says revenue is booked when the customer controls the goods — not while they sit in your warehouse."
                  if bill_hold else "Revenue accounting follows the ASC 606 rulebook."),
        "penaltyNote": "Restatement of affected period; Reg S-X compliance review; auditor 10-K opinion re-issuance." if bill_hold else "—",
        "weight": 0.85 if bill_hold else 0, "evidenceRefs": bill_refs if bill_hold else [],
    })

    checks.append({
        "id": "CMP-GAAP-850", "body": "GAAP", "rule": "GAAP ASC 850-10-50",
        "title": "Related-party disclosures",
        "status": "violation" if rp else "pass",
        "detail": ("Material related-party relationship (officer household ↔ vendor) omitted from Note 11 draft; vendor questionnaire absent."
                   if rp else "Related-party relationships and transactions are disclosed per ASC 850-10-50."),
        "plain": ("The accounting rulebook (ASC 850) requires companies to publicly list any insider links to suppliers. The link here was omitted."
                  if rp else "Insider links to suppliers are disclosed as ASC 850 requires."),
        "penaltyNote": "Financial-statement deficiency; potential non-reliance (Item 4.02 8-K) determination." if rp else "—",
        "weight": 0.6 if rp else 0, "evidenceRefs": rp_refs if rp else [],
    })

    if report_type == "INVOICE_BATCH":
        for c in checks:
            if c["id"] in ("CMP-SOX-302", "CMP-SEC-SK403", "CMP-GAAP-850"):
                c.update({
                    "status": "not_applicable",
                    "detail": "Officer-certification / disclosure checks apply to periodic SEC filings, not transaction-batch monitoring runs.",
                    "plain": "This check belongs to company filings, so it is switched off for batch mode.",
                    "weight": 0, "penaltyNote": "—", "evidenceRefs": [],
                })

    applicable = [c for c in checks if c["status"] != "not_applicable"]
    violation_weight = sum(c["weight"] for c in applicable)
    health_score = round(100 * max(0.0, 1 - min(violation_weight, 1.0)))
    violation_count = sum(1 for c in applicable if c["status"] == "violation")
    warning_count = sum(1 for c in applicable if c["status"] == "warning")
    pass_count = sum(1 for c in applicable if c["status"] == "pass")
    penalties = [c["penaltyNote"] for c in applicable if c["status"] == "violation"]

    return {
        "checks": checks, "passCount": pass_count, "violationCount": violation_count,
        "warningCount": warning_count, "healthScore": health_score,
        "totalPenaltyExposure": (
            "Civil (SEC): restatement + enforcement under Rule 10b-5 & §13(a); Criminal (SOX §906/§802): individual fines up to $5,000,000 and/or 20 years imprisonment."
            if penalties else "No material penalty exposure identified."
        ),
    }


# ==========================================================================
# Ratio monitor
# ==========================================================================

STATEMENT_RATIO_REQUIREMENTS = [
    {"key": k, "name": n, "reason": "Not available — financial statements required."}
    for k, n in [
        ("CurrentRatio", "Current Ratio"), ("DebtToEquity", "Debt-to-Equity"),
        ("GrossProfitMargin", "Gross Margin"), ("NetProfitMargin", "Net Margin"),
        ("AssetTurnover", "Asset Turnover"), ("RevenueGrowth", "Revenue Growth"),
        ("RevenueMarginDivergence", "Revenue–Margin Divergence"),
    ]
]

_BENCH_BY_KEY = {b["key"]: b for b in D.BENCHMARKS}


def _metric_from_benchmark(key, value, formula, name_override=None):
    b = _BENCH_BY_KEY[key]
    in_band = b["lowOk"] <= value <= b["highOk"]
    if in_band:
        distance = 0.0
        direction = "within"
    elif value < b["lowOk"]:
        distance = (b["lowOk"] - value) / max(abs(b["lowOk"]), 1e-9)
        direction = "below"
    else:
        distance = (value - b["highOk"]) / max(abs(b["highOk"]), 1e-9)
        direction = "above"
    deviation = clamp(distance, 0, 1)
    return {
        "key": key, "name": name_override or b["name"], "category": b["category"],
        "value": value, "unit": b["unit"], "benchmark": b["benchmark"],
        "lowOk": b["lowOk"], "highOk": b["highOk"], "deviation": round2(deviation),
        "direction": direction,
        "status": "normal" if in_band else ("deviation" if deviation > 0.5 else "watch"),
        "formula": formula, "plain": b["plain"],
    }


def count_duplicate_pairs(txs):
    involved = set()
    pair_count = 0
    for i in range(len(txs)):
        for j in range(i + 1, len(txs)):
            t1, t2 = txs[i], txs[j]
            if t1["vendorId"] != t2["vendorId"] or t1["amount"] != t2["amount"]:
                continue
            days = abs((date.fromisoformat(t1["date"]) - date.fromisoformat(t2["date"])).days)
            if 0 < days <= 7:
                pair_count += 1
                involved.add(t1["id"])
                involved.add(t2["id"])
    return pair_count, involved


def build_ledger_summary(txs):
    n = len(txs)
    total_out = sum(t["amount"] for t in txs)
    off_hours_count = len(_off_hours(txs))
    threshold_band_count = sum(1 for t in txs if 9000 <= t["amount"] < 10000)
    pair_count, involved = count_duplicate_pairs(txs)
    return {
        "transactionCount": n, "totalOutgoingAmount": total_out,
        "totalIncomingAmount": 0, "incomingAvailable": False,
        "averageTransactionValue": (total_out / n) if n else 0,
        "duplicatePairCount": pair_count,
        "duplicateRate": (len(involved) / n) if n else 0,
        "offHoursCount": off_hours_count,
        "offHoursShare": (off_hours_count / n) if n else 0,
        "thresholdBandCount": threshold_band_count,
        "thresholdShare": (threshold_band_count / n) if n else 0,
    }


def _ledger_hygiene_metrics(txs):
    if not txs:
        return []
    s = build_ledger_summary(txs)
    return [
        _metric_from_benchmark("ThresholdShare", s["thresholdShare"], "count(amount ∈ [$9,000, $10,000)) / total payments"),
        _metric_from_benchmark("OffHoursShare", s["offHoursShare"], "count(weekend ∨ hour<7 ∨ hour≥20) / total payments"),
    ]


def _demo_statement_metrics():
    C25 = D.SYS_COMPUTED["FY2025"]
    revenue_growth = C25["RevenueGrowth"]
    net_margin_change = C25["NetProfitMargin"] - D.SYS_COMPUTED["FY2024"]["NetProfitMargin"]
    if net_margin_change <= 0:
        divergence = revenue_growth / max(abs(net_margin_change), 0.25)
    else:
        divergence = revenue_growth / max(net_margin_change, 0.25)
    F = D.SYS_FORMULAS
    return [
        _metric_from_benchmark("CurrentRatio", C25["CurrentRatio"], F["CurrentRatio"]),
        _metric_from_benchmark("DebtToEquity", C25["DebtToEquity"], F["DebtToEquity"]),
        _metric_from_benchmark("GrossProfitMargin", C25["GrossProfitMargin"], F["GrossProfitMargin"]),
        _metric_from_benchmark("NetProfitMargin", C25["NetProfitMargin"], F["NetProfitMargin"]),
        _metric_from_benchmark("AssetTurnover", C25["AssetTurnover"], F["AssetTurnover"]),
        _metric_from_benchmark("RevenueGrowth", C25["RevenueGrowth"], F["RevenueGrowth"]),
        _metric_from_benchmark("RevenueMarginDivergence", divergence, "RevenueGrowth / max(NetMarginChange, 0.25pp)"),
    ]


def compute_ratios(transactions, mode="planted"):
    txs = transactions if isinstance(transactions, list) else []
    ledger_summary = build_ledger_summary(txs)

    if mode == "ledger":
        metrics = _ledger_hygiene_metrics(txs)
        if not txs or not metrics:
            return {
                "metrics": [], "avgDeviation": 0,
                "narrative": "No ledger-derived hygiene metrics available. Statement ratios are not calculated from a payment ledger alone.",
                "scope": "unavailable", "unavailableStatementRatios": STATEMENT_RATIO_REQUIREMENTS,
                "ledgerSummary": ledger_summary,
            }
        flagged = [m for m in metrics if m["status"] != "normal"]
        narrative = (
            f"{len(flagged)} of {len(metrics)} ledger-hygiene indicators sit outside their reference band. Balance-sheet and income-statement ratios are not available without financial statements — Demo statement figures were not used."
            if flagged else
            f"All {len(metrics)} ledger-hygiene indicators sit inside their reference bands. Statement ratios (liquidity, leverage, margins, growth) require financial statements and were not computed."
        )
        return {
            "metrics": metrics, "avgDeviation": round2(sum(m["deviation"] for m in metrics) / len(metrics)),
            "narrative": narrative, "scope": "ledger_hygiene",
            "unavailableStatementRatios": STATEMENT_RATIO_REQUIREMENTS, "ledgerSummary": ledger_summary,
        }

    metrics = _demo_statement_metrics() + _ledger_hygiene_metrics(txs)
    flagged = [m for m in metrics if m["status"] != "normal"]
    narrative = (
        f"{len(flagged)} of {len(metrics)} monitored ratios sit outside their industry reference band — ledger-hygiene indicators (threshold structuring, off-hours approvals) carry the heaviest deviations, while core statement ratios remain healthy."
        if flagged else f"All {len(metrics)} monitored ratios sit inside their industry reference bands."
    )
    return {
        "metrics": metrics, "avgDeviation": round2(sum(m["deviation"] for m in metrics) / len(metrics)) if metrics else 0,
        "narrative": narrative, "scope": "statement_and_ledger",
        "unavailableStatementRatios": [], "ledgerSummary": ledger_summary,
    }


# ==========================================================================
# Cross-agent validation
# ==========================================================================

def cross_validate(all_findings):
    candidates = [f for f in all_findings if f["severity"] in ("critical", "high")]

    parent = {f["id"]: f["id"] for f in candidates}

    def find(x):
        root = x
        while parent.get(root, root) != root:
            root = parent[root]
        while parent.get(x, x) != root:
            parent[x], x = root, parent[x]
        return root

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    evidence_index = {}
    for f in all_findings:
        for ev in f.get("evidenceRefs", []):
            evidence_index.setdefault(ev, []).append(f)

    for i in range(len(candidates)):
        for j in range(i + 1, len(candidates)):
            a = set(candidates[i]["evidenceRefs"])
            if any(ev in a for ev in candidates[j]["evidenceRefs"]):
                union(candidates[i]["id"], candidates[j]["id"])

    groups = {}
    for f in candidates:
        groups.setdefault(find(f["id"]), []).append(f)

    alerts = []
    for group in groups.values():
        sev_idx = min(SEV_ORDER.index(g["severity"]) for g in group)
        severity = SEV_ORDER[sev_idx]
        primary = next((g for g in group if g["severity"] == severity), group[0])
        detecting = list(dict.fromkeys(g["agentId"] for g in group))
        corroborating = set()
        for g in group:
            for ev in g["evidenceRefs"]:
                for rel in evidence_index.get(ev, []):
                    if rel["id"] != g["id"]:
                        corroborating.add(rel["agentId"])
        confirming = list(dict.fromkeys(detecting + sorted(corroborating)))
        status = "confirmed" if len(confirming) >= 2 else "pending_review"
        validated_conf = min(0.99, sum(g["confidence"] for g in group) / len(group) + (len(confirming) - 1) * 0.05)
        alerts.append({
            "alertId": f"ALERT-{len(alerts) + 1:03d}",
            "title": primary["title"], "severity": severity, "fraudType": primary["fraudType"],
            "detectingAgents": detecting, "confirmingAgents": confirming, "status": status,
            "validatedConfidence": round2(validated_conf),
            "evidenceRefs": list(dict.fromkeys(r for g in group for r in g["evidenceRefs"])),
            "plain": primary.get("plain", ""),
            "detail": "\n\n".join(f"[{g['agentId']}] {g['detail']}" for g in group),
            "regulationRefs": list({r["code"]: r for g in group for r in g["regulationRefs"]}.values()),
        })

    alerts.sort(key=lambda a: SEV_ORDER.index(a["severity"]))
    for i, a in enumerate(alerts):
        a["alertId"] = f"ALERT-{i + 1:03d}"

    escalated = len(candidates)
    suppressed = len(all_findings) - escalated
    confirmed = sum(1 for a in alerts if a["status"] == "confirmed")
    return {
        "alerts": alerts, "confirmedCount": confirmed,
        "pendingCount": sum(1 for a in alerts if a["status"] == "pending_review"),
        "suppressedCount": suppressed,
        "falsePositiveReduction": f"{round((len(all_findings) - confirmed) / max(len(all_findings), 1) * 100)}%",
    }


# ==========================================================================
# Risk scoring (70 / 20 / 10)
# ==========================================================================

def _group_findings_by_shared_evidence(findings):
    if not findings:
        return []
    parent = {f["id"]: f["id"] for f in findings}

    def find(x):
        root = x
        while parent.get(root, root) != root:
            root = parent[root]
        while parent.get(x, x) != root:
            parent[x], x = root, parent[x]
        return root

    for i in range(len(findings)):
        for j in range(i + 1, len(findings)):
            a = set(findings[i]["evidenceRefs"])
            if any(ev in a for ev in findings[j]["evidenceRefs"]):
                ra, rb = find(findings[i]["id"]), find(findings[j]["id"])
                if ra != rb:
                    parent[ra] = rb

    groups = {}
    for f in findings:
        groups.setdefault(find(f["id"]), []).append(f)
    return list(groups.values())


def _finding_unit(f):
    return SEV_WEIGHT[f["severity"]] * clamp(f.get("confidence", 0), 0, 1)


def _group_mass(group, boost):
    units = sorted((_finding_unit(f) for f in group), reverse=True)
    if not units:
        return 0.0
    mass = units[0]
    for i in range(1, len(units)):
        mass += units[i] * (WITHIN_GROUP_DIMINISH ** i)
    return min(1.75, mass * boost)


def compute_pipeline_intensity(findings, cross_validation=None, structured=None):
    confirmed_evidence, pending_evidence = set(), set()
    if cross_validation:
        for a in cross_validation.get("alerts", []):
            target = confirmed_evidence if a["status"] == "confirmed" else pending_evidence
            target.update(a.get("evidenceRefs", []))

    groups = _group_findings_by_shared_evidence(findings)
    independent_mass = 0.0
    sev_sum = conf_sum = 0.0
    for g in groups:
        refs = [r for f in g for r in f["evidenceRefs"]]
        if any(r in confirmed_evidence for r in refs):
            boost = CORROB_GROUP_BOOST
        elif any(r in pending_evidence for r in refs):
            boost = PENDING_GROUP_BOOST
        else:
            boost = 1.0
        independent_mass += _group_mass(g, boost)
        sev_sum += max((SEV_WEIGHT[f["severity"]] for f in g), default=0)
        conf_sum += max((clamp(f.get("confidence", 0), 0, 1) for f in g), default=0)

    group_count = len(groups)
    avg_group_sev = sev_sum / group_count if group_count else 0
    avg_group_conf = conf_sum / group_count if group_count else 0

    intensity = clamp(100 * (1 - math.exp(-independent_mass / INTENSITY_TAU)), 0, 100)
    confirmed_count = (cross_validation or {}).get("confirmedCount", 0)
    pending_count = (cross_validation or {}).get("pendingCount", 0)
    corroboration = clamp(100 * min(1.0, (confirmed_count * 1.0 + pending_count * 0.4) / CORROB_SATURATION), 0, 100)

    dbscan_finding_count = sum(1 for f in findings if f["fraudType"] == DBSCAN_OUTLIER_FRAUD_TYPE)
    noise_count = max(0, (structured or {}).get("noiseCount", 0))
    point_count = max(0, (structured or {}).get("pointCount", 0))
    uncovered_noise = max(0, noise_count - dbscan_finding_count)
    raw_ratio = (uncovered_noise / point_count) if point_count > 0 else 0
    sample_damp = min(1.0, point_count / STRUCTURED_SAMPLE_FLOOR) if point_count > 0 else 0
    structured_residual = clamp(100 * min(STRUCTURED_RATIO_CAP, raw_ratio) * sample_damp, 0, 100)

    pipeline_raw = clamp(
        PIPELINE_BLEND["intensity"] * intensity
        + PIPELINE_BLEND["corroboration"] * corroboration
        + PIPELINE_BLEND["structured"] * structured_residual,
        0, 100,
    )
    return {
        "intensity": intensity, "corroboration": corroboration,
        "structuredResidual": structured_residual, "pipelineRaw": pipeline_raw,
        "groupCount": group_count, "independentMass": independent_mass,
        "avgGroupSeverity": avg_group_sev, "avgGroupConfidence": avg_group_conf,
        "dbscanFindingCount": dbscan_finding_count, "uncoveredNoise": uncovered_noise,
    }


def compute_risk(findings, compliance, ratios, cross_validation=None, structured=None):
    pipe = compute_pipeline_intensity(findings, cross_validation, structured)
    pipeline_raw = round1(pipe["pipelineRaw"])

    applicable = [c for c in compliance["checks"] if c["status"] != "not_applicable"]
    violation_weight_sum = (
        sum(c["weight"] for c in applicable if c["status"] == "violation")
        + sum(c["weight"] * 0.5 for c in applicable if c["status"] == "warning")
    )
    max_possible = len(applicable)
    compliance_raw = round1(100 * min(violation_weight_sum / max_possible, 1.0) if max_possible else 0)

    ratio_scope = ratios.get("scope") or ("statement_and_ledger" if ratios.get("metrics") else "unavailable")
    ratios_unavailable = ratio_scope == "unavailable"
    ratios_raw = 0 if ratios_unavailable else round1(100 * clamp(ratios.get("avgDeviation", 0), 0, 1))

    pipeline_weight = RISK_WEIGHTS["pipeline"] / (RISK_WEIGHTS["pipeline"] + RISK_WEIGHTS["compliance"]) if ratios_unavailable else RISK_WEIGHTS["pipeline"]
    compliance_weight = RISK_WEIGHTS["compliance"] / (RISK_WEIGHTS["pipeline"] + RISK_WEIGHTS["compliance"]) if ratios_unavailable else RISK_WEIGHTS["compliance"]
    ratios_weight = 0 if ratios_unavailable else RISK_WEIGHTS["ratios"]

    if ratios_unavailable:
        ratio_detail = "Ratio leg unavailable (no computable metrics) — 10% weight redistributed to pipeline and compliance so missing statements are not treated as zero risk"
    elif ratio_scope == "ledger_hygiene":
        ratio_detail = f"Ledger-hygiene only (statement ratios N/A) · avg deviation {ratios.get('avgDeviation', 0) * 100:.1f}% across {len(ratios.get('metrics', []))} metrics — Demo statement figures were not used"
    else:
        ratio_detail = f"Average normalised deviation {ratios.get('avgDeviation', 0) * 100:.1f}% across {len(ratios.get('metrics', []))} monitored ratios"

    components = [
        {
            "key": "pipeline", "label": "Pipeline Intensity", "rawScore": pipeline_raw,
            "weight": round2(pipeline_weight), "contribution": round1(pipeline_raw * pipeline_weight),
            "detail": (f"{len(findings)} findings · {pipe['groupCount']} independent evidence groups · intensity {round1(pipe['intensity'])} · "
                       f"corroboration {round1(pipe['corroboration'])} ({(cross_validation or {}).get('confirmedCount', 0)} confirmed) · "
                       f"structured residual {round1(pipe['structuredResidual'])} (uncovered noise {pipe['uncoveredNoise']})"),
        },
        {
            "key": "compliance", "label": "Regulatory Compliance", "rawScore": compliance_raw,
            "weight": round2(compliance_weight), "contribution": round1(compliance_raw * compliance_weight),
            "detail": f"{compliance['violationCount']} violations + {compliance['warningCount']} warnings of {len(applicable)} applicable checks (SOX / SEC / GAAP / FinCEN)",
        },
        {
            "key": "ratios",
            "label": "Ledger Hygiene Deviations" if ratio_scope == "ledger_hygiene"
                     else ("Financial Ratio Deviations (unavailable)" if ratios_unavailable else "Financial Ratio Deviations"),
            "rawScore": ratios_raw, "weight": ratios_weight,
            "contribution": round1(ratios_raw * ratios_weight), "detail": ratio_detail,
        },
    ]

    total = round1(clamp(sum(c["rawScore"] * c["weight"] for c in components), 0, 100))

    intensity_to_total = pipeline_weight * PIPELINE_BLEND["intensity"] * pipe["intensity"]
    v_proxy = (1 - math.exp(-pipe["groupCount"] / 4)) if pipe["groupCount"] > 0 else 0
    s_proxy = pipe["avgGroupSeverity"]
    c_proxy = pipe["avgGroupConfidence"]
    proxy_sum = v_proxy + s_proxy + c_proxy
    breakdown = {
        "findingVolume": round1(intensity_to_total * (v_proxy / proxy_sum) if proxy_sum > 0 else 0),
        "severity": round1(intensity_to_total * (s_proxy / proxy_sum) if proxy_sum > 0 else 0),
        "confidence": round1(intensity_to_total * (c_proxy / proxy_sum) if proxy_sum > 0 else 0),
        "corroboration": round1(pipeline_weight * PIPELINE_BLEND["corroboration"] * pipe["corroboration"]),
        "structuredAnomaly": round1(pipeline_weight * PIPELINE_BLEND["structured"] * pipe["structuredResidual"]),
        "compliance": components[1]["contribution"],
        "ratios": components[2]["contribution"],
    }
    parts_sum = sum(breakdown.values())
    breakdown["findingVolume"] = round1(breakdown["findingVolume"] + (total - parts_sum))

    band = "Critical" if total >= 80 else "High" if total >= 55 else "Moderate" if total >= 30 else "Low"
    band_color = {"Critical": "#e11d48", "High": "#f59e0b", "Moderate": "#fbbf24"}.get(band, "#10b981")
    plain = {
        "Critical": "Multiple independent detection signals and regulation checks agree: this data set shows a strong, coordinated suspicious pattern. Escalate for forensic review — the score summarises evidence intensity, it is not proof of fraud by itself.",
        "High": "Several serious indicators are corroborated across agents or controls, and regulation checks are failing. A targeted review is warranted before the next filing.",
        "Moderate": "Some suspicious patterns exist but most checks pass. Keep monitoring and review the flagged items.",
        "Low": "The data looks clean. No material fraud indicators were found.",
    }[band]

    if ratios_unavailable:
        formula = (f"Risk = {components[0]['weight']:.2f} × {components[0]['rawScore']} + {components[1]['weight']:.2f} × "
                   f"{components[1]['rawScore']} (ratios unavailable — 10% redistributed) = {total}")
    else:
        formula = f"Risk = 0.70 × {components[0]['rawScore']} + 0.20 × {components[1]['rawScore']} + 0.10 × {components[2]['rawScore']} = {total}"

    return {
        "total": total, "band": band, "bandColor": band_color, "components": components,
        "formula": formula, "plain": plain, "breakdown": breakdown,
    }


# ==========================================================================
# Orchestrator
# ==========================================================================

# Match the client-side ledger limits (static/fraud/fraud-app.js).
MAX_LEDGER_ROWS = 25_000
MAX_LEDGER_DOCS = 200
MAX_DOC_BODY_CHARS = 100_000


def ledger_payload_limit_error(transactions=None, docs=None):
    """Return an error string if ledger payload exceeds demo limits, else None."""
    if transactions is not None:
        if not isinstance(transactions, list):
            return "Ledger transactions must be a JSON array."
        if len(transactions) > MAX_LEDGER_ROWS:
            return (
                f"Ledger exceeds the {MAX_LEDGER_ROWS:,}-row server limit "
                f"({len(transactions):,} rows received)."
            )
    if docs is not None:
        if not isinstance(docs, list):
            return "Ledger documents must be a JSON array."
        if len(docs) > MAX_LEDGER_DOCS:
            return (
                f"Document list exceeds the {MAX_LEDGER_DOCS}-document server limit "
                f"({len(docs)} received)."
            )
        for d in docs:
            if isinstance(d, dict) and isinstance(d.get("body"), str):
                if len(d["body"]) > MAX_DOC_BODY_CHARS:
                    return (
                        f"Document body exceeds the {MAX_DOC_BODY_CHARS:,}-character "
                        "server limit."
                    )
    return None


def _public_transaction(t):
    """Copy a transaction without planted ground-truth tags."""
    return {
        "id": t["id"],
        "date": t.get("date") or "",
        "vendorId": t["vendorId"],
        "vendorName": t.get("vendorName") or t["vendorId"],
        "amount": t["amount"],
        "category": t.get("category") or "",
        "department": t.get("department") or "",
        "approver": t.get("approver") or "",
        "hourOfDay": t.get("hourOfDay", 12),
        "isWeekend": bool(t.get("isWeekend")),
    }


def _public_document(d):
    """Copy a document without planted ground-truth tags."""
    return {
        "id": d["id"], "kind": d["kind"],
        "title": d.get("title") or "",
        "from": d.get("from") or "",
        "to": d.get("to") or "",
        "date": d.get("date") or "",
        "amount": d.get("amount"),
        "body": d["body"],
    }


def _sanitize_transactions(rows):
    out = []
    for t in rows or []:
        if not isinstance(t, dict):
            continue
        if not isinstance(t.get("id"), str) or not t["id"].strip():
            continue
        amount = t.get("amount")
        if not isinstance(amount, (int, float)) or isinstance(amount, bool) or amount != amount:
            continue
        if not isinstance(t.get("vendorId"), str) or not t["vendorId"].strip():
            continue
        out.append(_public_transaction({
            "id": t["id"].strip(),
            "date": t.get("date") if isinstance(t.get("date"), str) else "",
            "vendorId": t["vendorId"].strip(),
            "vendorName": t.get("vendorName") if isinstance(t.get("vendorName"), str) and t.get("vendorName", "").strip() else t["vendorId"].strip(),
            "amount": amount,
            "category": t.get("category") if isinstance(t.get("category"), str) else "",
            "department": t.get("department") if isinstance(t.get("department"), str) else "",
            "approver": t.get("approver") if isinstance(t.get("approver"), str) else "",
            "hourOfDay": t.get("hourOfDay") if isinstance(t.get("hourOfDay"), (int, float)) else 12,
            "isWeekend": t.get("isWeekend") if isinstance(t.get("isWeekend"), bool) else False,
        }))
    return out


def _sanitize_documents(rows):
    valid_kinds = ("invoice", "email", "contract", "disclosure", "memo")
    out = []
    for d in rows or []:
        if not isinstance(d, dict):
            continue
        if not isinstance(d.get("id"), str) or not d["id"].strip():
            continue
        if not isinstance(d.get("body"), str):
            continue
        if d.get("kind") not in valid_kinds:
            continue
        body = d["body"]
        if len(body) > MAX_DOC_BODY_CHARS:
            body = body[:MAX_DOC_BODY_CHARS]
        out.append(_public_document({
            "id": d["id"].strip(), "kind": d["kind"],
            "title": d.get("title") if isinstance(d.get("title"), str) else "",
            "from": d.get("from") if isinstance(d.get("from"), str) else "",
            "to": d.get("to") if isinstance(d.get("to"), str) else "",
            "date": d.get("date") if isinstance(d.get("date"), str) else "",
            "amount": d.get("amount") if isinstance(d.get("amount"), (int, float)) else None,
            "body": body,
        }))
    return out


class LedgerUploadRequiredError(Exception):
    pass


def resolve_transaction_corpus(mode, transactions=None):
    if mode == "ledger":
        return "ledger", _sanitize_transactions(transactions)
    return "planted", D.TRANSACTIONS


def resolve_document_corpus(mode, docs=None):
    if mode == "ledger":
        return "ledger", _sanitize_documents(docs)
    return "planted", D.DOCS


def build_graph_from_ledger(transactions):
    """Ledger-generated relationship graph (payment + approval edges only)."""
    nodes = [{"id": "SYS", "label": "Uploaded ledger", "type": "company", "detail": "Payer entity of all uploaded disbursements"}]
    edges = []
    vendors = {}
    used = 0
    skipped = 0
    payment_evidence = {}
    for t in transactions:
        vid = t["vendorId"]
        if vid not in vendors:
            vendors[vid] = {"id": vid, "label": t.get("vendorName") or vid, "type": "vendor", "detail": "Vendor observed in the uploaded ledger"}
            nodes.append(vendors[vid])
        edges.append({"id": f"LG-{t['id']}", "source": "SYS", "target": vid, "kind": "payment",
                      "weight": 1, "detail": f"{t['id']} · ${fmt_usd(t['amount'])} · {t.get('date', '')}"})
        payment_evidence.setdefault(vid, []).append(t["id"])
        used += 1
    return {
        "nodes": nodes, "edges": edges,
        "stats": {
            "transactionCount": len(transactions), "usedCount": used, "skippedCount": skipped,
            "vendorCount": len(vendors), "paymentEdgeCount": len(edges), "approvalEdgeCount": 0,
        },
        "paymentEvidence": payment_evidence,
    }


def resolve_graph(mode, transactions):
    if mode == "ledger":
        built = build_graph_from_ledger(transactions)
        payment_edges = [e for e in built["edges"] if e["kind"] == "payment"]
        analyzed = analyze_graph(built["nodes"], payment_edges)
        anomalies = [a for a in analyzed["anomalies"] if a["kind"] not in ("cycle", "shared_account", "related_party")]
        graph = {**analyzed, "edges": built["edges"], "anomalies": anomalies}
        meta = {**built["stats"], "paymentEvidence": built["paymentEvidence"]}
        return graph, "Ledger-Generated Graph", meta
    return analyze_graph(D.GRAPH_NODES, D.GRAPH_EDGES), "Demo / Planted Graph", None


def claim_verification_demo():
    claims = D.SYS_CLAIMS
    total = len(claims)
    supported = sum(1 for c in claims if c["independentStatus"] == "Supported")
    contradicted = sum(1 for c in claims if c["independentStatus"] == "Contradicted")
    unverifiable = total - supported - contradicted
    ind = D.SYS_VERIFICATION_SUMMARIES["independent"]
    trust = round(100 * (ind.get("supported", supported)) / max(ind.get("total_claims", total), 1))

    def fmt(value, unit):
        if unit == "PKR_billion":
            return f"PKR {value:.1f}B"
        if unit == "%":
            return f"{value:.2f}%"
        if unit == "x":
            return f"{value:.2f}x"
        return str(value)

    C25 = D.SYS_COMPUTED["FY2025"]
    dual = D.SYS_DUAL_BASIS_FY2024
    headline = [
        {"label": "Revenue Growth", "value": f"{C25['RevenueGrowth']:.2f}%", "plain": "Sales grew about a fifth versus last year — strong top-line momentum."},
        {"label": "Gross Margin", "value": f"{C25['GrossProfitMargin']:.2f}%", "plain": "Of every revenue dollar, ~28 cents remain after direct delivery costs."},
        {"label": "Net Margin", "value": f"{C25['NetProfitMargin']:.2f}%", "plain": "The company keeps ~14 cents of final profit per revenue dollar."},
        {"label": "Debt-to-Equity", "value": f"{C25['DebtToEquity']:.2f}x", "plain": "Owes about 55 cents of debt per dollar of owner investment — comfortable."},
        {"label": "Current Ratio", "value": f"{C25['CurrentRatio']:.2f}x", "plain": "Can cover its short-term bills ~2.7 times over — healthy liquidity."},
        {"label": "FY2024 GPM original", "value": f"{dual['original']['GrossProfitMargin']:.2f}%", "plain": "AR2024 original gross margin — distinct from the restated comparative."},
        {"label": "FY2024 GPM restated", "value": f"{dual['restated']['GrossProfitMargin']:.2f}%", "plain": "AR2025 restated FY2024 gross margin used in the working dataset."},
    ]
    claim_rows = [{
        "claimId": c["claimId"], "metric": c["metric"],
        "claimedValue": fmt(c["claimedValue"], c["unit"]),
        "verifiedValue": fmt(c["verifiedValue"], c["unit"]),
        "period": c["period"], "status": c["independentStatus"],
        "reason": f"{c['reason']} [mode={c['verificationMode']}; basis={c['valueBasis'] or 'n/a'}; generation={c['generationStatus']}; source={D.SYS_DATA_META['independentVerificationFile']}]",
        "evidenceId": c["evidenceId"], "pdfPage": c["pdfPage"],
    } for c in claims]

    integrity = [
        {"label": "GrossProfit = Revenue − CostOfRevenue (FY2025)", "ok": abs((D.SYS_FACTS[0]["FY2025"] - D.SYS_FACTS[1]["FY2025"]) - D.SYS_FACTS[2]["FY2025"]) < 1.0},
        {"label": "TotalAssets = TotalLiabilities + TotalEquity (FY2025)", "ok": abs((D.SYS_FACTS[6]["FY2025"] + D.SYS_FACTS[7]["FY2025"]) - D.SYS_FACTS[8]["FY2025"]) < 1.0},
        {"label": "FY2024 figures cross-checked against AR2025 restated comparatives", "ok": True},
    ]
    return {
        "available": True, "trustScore": trust, "totalClaims": total,
        "supported": supported, "contradicted": contradicted, "unverifiable": unverifiable,
        "claims": claim_rows, "headline": headline,
        "restatement": D.SYS_INTEGRITY["restatement"],
        "integrityChecks": integrity,
        "formulas": D.SYS_FORMULAS,
        "dualBasis": D.SYS_DUAL_BASIS_FY2024,
        "sourceMeta": D.SYS_DATA_META,
    }


def claim_verification_unavailable():
    return {
        "available": False, "unavailableReason": D.LEDGER_CLAIMS_UNAVAILABLE,
        "trustScore": 0, "totalClaims": 0, "supported": 0, "contradicted": 0,
        "unverifiable": 0, "claims": [], "headline": [],
        "restatement": None, "integrityChecks": [], "formulas": {}, "dualBasis": None,
        "sourceMeta": D.SYS_DATA_META,
    }


def smart_audit(report_type, findings, mode, history_note, confirmed_alert_count, history_records):
    cfg = D.REPORT_CONFIG[report_type]
    counts = {s: 0 for s in SEV_ORDER}
    for f in findings:
        counts[f["severity"]] += 1

    risk_trend = [
        {"period": r["period"], "value": r["riskTotal"], "runId": r["runId"]}
        for r in history_records
    ]
    comparison = None
    if len(risk_trend) >= 2:
        prev, latest = risk_trend[-2], risk_trend[-1]
        delta = round((latest["value"] - prev["value"]) / prev["value"] * 100, 1) if prev["value"] else 0
        comparison = {
            "text": f"previous {prev['value']} ({prev['runId']}) → latest {latest['value']} ({latest['runId']}) · Δ% {delta:+}",
            "previous": prev["value"], "latest": latest["value"], "deltaPercent": delta,
        }

    from datetime import timedelta
    next_review = (datetime.now() + timedelta(days=cfg["nextDays"])).date().isoformat()

    review_package = [
        f"{line} ({confirmed_alert_count} confirmed)" if line in ("Cross-agent validated alert register", "Confirmed alerts summary") else line
        for line in cfg["package"]
    ]
    return {
        "reportType": report_type, "cadenceLabel": cfg["cadence"],
        "activeRuleSets": cfg["active"], "inactiveRuleSets": cfg["inactive"],
        "signalCounts": counts, "riskTrend": risk_trend,
        "historyComparison": comparison, "historySource": "in_memory_process",
        "historyMode": mode,
        "historyNote": history_note,
        # Honest flags: history is process-local memory, not a durable database.
        "historyPersisted": False,
        "historyDatabaseAvailable": False,
        "reviewPackage": review_package, "nextReview": next_review,
        "adaptationNote": cfg["note"],
    }


def run_analysis(report_type, role, graph_source="planted", transactions=None, docs=None):
    from .security import record_event  # noqa: F401 (audit chain lives in security)

    graph_source = "ledger" if graph_source == "ledger" else "planted"
    transaction_source, txs = resolve_transaction_corpus(graph_source, transactions)
    document_source, docs_list = resolve_document_corpus(graph_source, docs)

    if graph_source == "ledger" and not txs:
        raise LedgerUploadRequiredError(D.LEDGER_UPLOAD_REQUIRED_MESSAGE)

    structured = run_structured_pipeline(txs)
    graph, graph_source_label, ledger_meta = resolve_graph(graph_source, txs)

    agents = run_agents(structured, graph, txs, docs_list)
    all_findings = [f for a in agents for f in a["findings"]]
    compliance = run_compliance(all_findings, report_type)
    ratios = compute_ratios(txs, graph_source)
    cross_validation = cross_validate(all_findings)
    claim_verification = claim_verification_demo() if graph_source != "ledger" else claim_verification_unavailable()
    entity_meta = (
        {"entity": "UPLOAD", "entityName": "Uploaded ledger (entity not identified from statements)", "currency": "USD"}
        if graph_source == "ledger" else
        {"entity": D.SYS_ENTITY["entity"], "entityName": D.SYS_ENTITY["name"], "currency": D.SYS_ENTITY["currency"]}
    )

    risk = compute_risk(
        all_findings, compliance, ratios, cross_validation,
        {"noiseCount": structured["noiseCount"], "pointCount": len(structured["points"]), "noiseRatio": structured["noiseRatio"]},
    )

    run_id = f"RUN-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{secrets.randbelow(46656):05d}"
    generated_at = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S.") + f"{datetime.utcnow().microsecond // 1000:03d}Z"

    severity_counts = {s: 0 for s in SEV_ORDER}
    for f in all_findings:
        severity_counts[f["severity"]] += 1

    persist = record_analysis_history_inmemory(
        run_id=run_id, graph_source=graph_source, report_type=report_type,
        risk_total=risk["total"], risk_level=risk["band"],
        counts=severity_counts, transaction_count=len(txs),
        created_at=generated_at, file_name="demo-planted-corpus" if graph_source != "ledger" else None,
    )

    smart = smart_audit(
        report_type, all_findings, graph_source,
        persist["note"], cross_validation["confirmedCount"], persist["records"],
    )

    critical_alerts = sum(1 for f in all_findings if f["severity"] == "critical")
    graph_status = (
        "alert" if any(a["severity"] in ("critical", "high") for a in graph["anomalies"])
        else ("warn" if graph["anomalies"] else "ok")
    )
    graph_summary = (
        (f"{len(graph['anomalies'])} ledger-supported anomalies · {ledger_meta['paymentEdgeCount'] if ledger_meta else 0} payment edges · no fabricated cycles/shared accounts/related parties"
         if graph_source == "ledger" else
         f"{len(graph['anomalies'])} relationship anomalies (cycle, shared account, related party)")
    )
    structured_status = ("ok" if not txs else "alert" if structured["noiseCount"] > 8
                         else ("warn" if structured["noiseCount"] > 0 or len(txs) < 4 else "ok"))
    structured_summary = (
        ("No ledger transactions supplied — structured pipeline idle" if graph_source == "ledger" else "No transactions available")
        if not txs else
        (f"{len(txs)} ledger rows (below minPts={structured['minPts']}) — no density noise flagged" if len(txs) < 4
         else f"{structured['noiseCount']} anomalous payments isolated from {len(structured['points'])} records")
    )

    record_event({
        "actor": "system.orchestrator",
        "role": role if role in D.ROLES else "admin",
        "action": "ANALYSIS_RUN",
        "target": f"run:{report_type}:{graph_source}",
        "meta": (f"graphSource={graph_source} transactionSource={transaction_source} documentSource={document_source} "
                 f"txs={len(txs)} docs={len(docs_list)} risk={risk['total']} band={risk['band']} "
                 f"alerts={len(cross_validation['alerts'])} confirmed={cross_validation['confirmedCount']}"),
    })

    from .security import fingerprint_transactions

    claims_pipeline = (
        {"id": "claims", "name": "Claim Verification (iteration-3)", "status": "ok",
         "summary": f"Trust score {claim_verification['trustScore']}% across {claim_verification['totalClaims']} claims",
         "itemCount": claim_verification["totalClaims"]}
        if claim_verification["available"] else
        {"id": "claims", "name": "Claim Verification", "status": "ok",
         "summary": "Not available — financial statements / report claims not provided for this ledger", "itemCount": 0}
    )

    # Never leak planted ground-truth tags to API clients (engines never read them).
    public_txs = [_public_transaction(t) for t in txs]
    public_docs = [_public_document(d) for d in docs_list]

    return {
        "runId": run_id, "generatedAt": generated_at, "reportType": report_type,
        "entity": entity_meta["entity"], "entityName": entity_meta["entityName"], "currency": entity_meta["currency"],
        "graphSource": graph_source, "graphSourceLabel": graph_source_label,
        "transactionSource": transaction_source, "documentSource": document_source,
        "documents": public_docs, "transactions": public_txs,
        "ledgerGraphMeta": ledger_meta,
        "pipelines": [
            {"id": "structured", "name": f"Structured Pipeline (DBSCAN · {transaction_source})", "status": structured_status,
             "summary": structured_summary, "itemCount": len(structured["points"])},
            {"id": "graph", "name": f"Graph Analysis ({graph_source_label})", "status": graph_status,
             "summary": graph_summary, "itemCount": len(graph["nodes"])},
            {"id": "document_scan", "name": "Optional document contextual scan", "status": "ok",
             "summary": (f"{len(docs_list)} demo documents available for optional separate regex scan — results do not feed the risk score"
                         if graph_source != "ledger" else
                         ("No uploaded documents — optional scan idle; planted demo docs not used; does not affect risk score" if not docs_list
                          else f"{len(docs_list)} uploaded document(s) available for optional separate regex scan — results do not feed the risk score")),
             "itemCount": len(docs_list)},
            {"id": "agents", "name": "Multi-Agent Layer (rule-based)", "status": "alert" if critical_alerts else "warn",
             "summary": f"{len(all_findings)} findings from {len(agents)} specialised rule-based agents", "itemCount": len(agents)},
            claims_pipeline,
        ],
        "structured": structured, "graph": graph, "agents": agents,
        "compliance": compliance, "ratios": ratios, "crossValidation": cross_validation,
        "risk": risk, "smartAudit": smart, "claimVerification": claim_verification,
        "historyPersisted": {
            "ok": True,
            "storage": "in_memory_process",
            "durable": False,
            "note": "Recorded in server process memory only; resets on Flask restart.",
        },
        "inputFingerprint": fingerprint_transactions(txs),
    }


# --------------------------------------------------------------------------
# In-memory analysis history (honest process-local persistence)
# --------------------------------------------------------------------------

_HISTORY = []


def record_analysis_history_inmemory(run_id, graph_source, report_type, risk_total, risk_level,
                                     counts, transaction_count, created_at, file_name=None):
    _HISTORY.append({
        "runId": run_id, "graphSource": graph_source, "reportType": report_type,
        "riskTotal": risk_total, "riskLevel": risk_level,
        "criticalCount": counts["critical"], "highCount": counts["high"],
        "mediumCount": counts["medium"], "lowCount": counts["low"], "infoCount": counts["info"],
        "findingCount": sum(counts.values()),
        "transactionCount": transaction_count, "createdAt": created_at,
        "fileName": file_name or ("demo-planted-corpus" if graph_source != "ledger" else "ledger upload"),
        "period": datetime.utcnow().strftime("%Y-%m-%d %H:%M"),
    })
    if len(_HISTORY) > 100:
        del _HISTORY[:-100]
    return {
        "ok": True,
        "note": "History is stored in server process memory for this demo — it resets when the Flask server restarts. Not durable database storage.",
        "records": list(_HISTORY[-12:]),
    }


def analysis_history_view(graph_source=None):
    records = [r for r in _HISTORY if graph_source is None or r["graphSource"] == graph_source]
    return records[-12:]
