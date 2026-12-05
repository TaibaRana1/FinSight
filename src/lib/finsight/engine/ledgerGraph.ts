/**
 * Ledger → graph transformation.
 *
 * Builds a relationship graph ONLY from evidence present on ledger transactions.
 * Current Transaction schema is a company disbursement ledger (payer → vendor),
 * so this module creates:
 *   - company node
 *   - vendor nodes
 *   - employee/approver nodes
 *   - directed payment edges: company → vendor
 *   - directed approval edges: employee → vendor
 *
 * It does NOT invent:
 *   - vendor → vendor payment edges (no counterparty vendor on transactions)
 *   - shared bank-account edges (no account field on transactions)
 *   - related-party edges (no ownership/family fields on transactions)
 *
 * Those relationships remain available only when supplied by an enrichment graph
 * (e.g. the planted demo graph). analyzeGraph() is unchanged and can run on
 * either ledger-built or planted graphs.
 */

import type { GraphEdge, GraphNode, Transaction } from "../types";

export type LedgerGraphOptions = {
  companyId?: string;
  companyLabel?: string;
};

export type LedgerGraphBuildResult = {
  nodes: GraphNode[];
  edges: GraphEdge[];
  /** Distinguishes ledger-derived graphs from planted enrichment graphs. */
  source: "ledger";
  stats: {
    transactionCount: number;
    usedCount: number;
    skippedCount: number;
    vendorCount: number;
    paymentEdgeCount: number;
    approvalEdgeCount: number;
  };
  /** Transaction ids aggregated into each company→vendor payment edge. */
  paymentEvidence: Record<string, string[]>;
};

function isUsableTransaction(t: Transaction | null | undefined): t is Transaction {
  if (!t) return false;
  if (typeof t.id !== "string" || !t.id.trim()) return false;
  if (typeof t.vendorId !== "string" || !t.vendorId.trim()) return false;
  if (typeof t.amount !== "number" || !Number.isFinite(t.amount)) return false;
  return true;
}

function employeeNodeId(approver: string): string {
  return `EMP-${approver.trim().toLowerCase().replace(/[^a-z0-9._-]+/g, "-")}`;
}

/**
 * Transform ledger disbursements into GraphNode[] / GraphEdge[] compatible with
 * analyzeGraph(). Safe on empty or partial input — never fabricates V2V / account / RP links.
 */
export function buildGraphFromLedger(
  transactions: Transaction[],
  options: LedgerGraphOptions = {}
): LedgerGraphBuildResult {
  const companyId = options.companyId ?? "SYS";
  const companyLabel = options.companyLabel ?? "Reporting entity (ledger payer)";

  const rows = Array.isArray(transactions) ? transactions : [];
  const used: Transaction[] = [];
  let skippedCount = 0;
  for (const t of rows) {
    if (isUsableTransaction(t)) used.push(t);
    else skippedCount += 1;
  }

  const nodesById = new Map<string, GraphNode>();
  nodesById.set(companyId, {
    id: companyId,
    label: companyLabel,
    type: "company",
    detail: "Payer entity for ledger disbursements",
  });

  type PayAgg = {
    vendorId: string;
    vendorName: string;
    txIds: string[];
    totalAmount: number;
    firstDate: string;
    lastDate: string;
  };
  const payments = new Map<string, PayAgg>();

  type ApprAgg = { approver: string; vendorId: string; vendorName: string; count: number; txIds: string[] };
  const approvals = new Map<string, ApprAgg>();

  for (const t of used) {
    const vendorId = t.vendorId.trim();
    const vendorName = (t.vendorName || vendorId).trim();

    if (!nodesById.has(vendorId)) {
      nodesById.set(vendorId, {
        id: vendorId,
        label: vendorName,
        type: "vendor",
        detail: "Vendor observed in ledger disbursements",
      });
    } else {
      // Prefer a non-empty human label if a later row has a better name
      const existing = nodesById.get(vendorId)!;
      if ((!existing.label || existing.label === vendorId) && vendorName) {
        existing.label = vendorName;
      }
    }

    const payKey = `${companyId}>${vendorId}`;
    const pay = payments.get(payKey) ?? {
      vendorId,
      vendorName,
      txIds: [],
      totalAmount: 0,
      firstDate: t.date || "",
      lastDate: t.date || "",
    };
    pay.txIds.push(t.id);
    pay.totalAmount += t.amount;
    if (t.date && (!pay.firstDate || t.date < pay.firstDate)) pay.firstDate = t.date;
    if (t.date && (!pay.lastDate || t.date > pay.lastDate)) pay.lastDate = t.date;
    pay.vendorName = vendorName || pay.vendorName;
    payments.set(payKey, pay);

    const approver = typeof t.approver === "string" ? t.approver.trim() : "";
    if (approver) {
      const empId = employeeNodeId(approver);
      if (!nodesById.has(empId)) {
        nodesById.set(empId, {
          id: empId,
          label: approver,
          type: "employee",
          detail: "Approver observed on ledger disbursements",
        });
      }
      const apprKey = `${empId}>${vendorId}`;
      const appr = approvals.get(apprKey) ?? {
        approver,
        vendorId,
        vendorName,
        count: 0,
        txIds: [],
      };
      appr.count += 1;
      appr.txIds.push(t.id);
      appr.vendorName = vendorName || appr.vendorName;
      approvals.set(apprKey, appr);
    }
  }

  const edges: GraphEdge[] = [];
  const paymentEvidence: Record<string, string[]> = {};
  let payIdx = 0;
  for (const agg of payments.values()) {
    payIdx += 1;
    const edgeId = `LG-PAY-${String(payIdx).padStart(3, "0")}`;
    paymentEvidence[edgeId] = [...agg.txIds];
    edges.push({
      id: edgeId,
      source: companyId,
      target: agg.vendorId,
      kind: "payment",
      weight: agg.txIds.length,
      detail: `${agg.txIds.length} ledger payment(s) to ${agg.vendorName} totaling $${agg.totalAmount.toLocaleString()}; period ${agg.firstDate || "?"} → ${agg.lastDate || "?"}; txs: ${agg.txIds.join(", ")}`,
    });
  }

  let apprIdx = 0;
  for (const agg of approvals.values()) {
    apprIdx += 1;
    const empId = employeeNodeId(agg.approver);
    edges.push({
      id: `LG-APR-${String(apprIdx).padStart(3, "0")}`,
      source: empId,
      target: agg.vendorId,
      kind: "approval",
      weight: agg.count,
      detail: `${agg.count} ledger approval(s) by ${agg.approver} for ${agg.vendorName}; txs: ${agg.txIds.join(", ")}`,
    });
  }

  return {
    nodes: [...nodesById.values()],
    edges,
    source: "ledger",
    stats: {
      transactionCount: rows.length,
      usedCount: used.length,
      skippedCount,
      vendorCount: [...nodesById.values()].filter((n) => n.type === "vendor").length,
      paymentEdgeCount: payIdx,
      approvalEdgeCount: apprIdx,
    },
    paymentEvidence,
  };
}
