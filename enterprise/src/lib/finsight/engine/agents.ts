/**
 * Multi-Agent detection layer.
 * Six specialised agents each examine ledger / document / graph signals,
 * reference U.S. regulations, and emit findings only when supporting evidence exists.
 * Findings are then passed through cross-agent validation (see crossval.ts).
 *
 * Confidence is an explicit evidence-strength heuristic (not a statistical model):
 *   base 0.50
 *   + 0.08 × min(#distinct evidence refs, 5)
 *   + 0.10 if both ledger (TX-*) and document (DOC-*) evidence are present
 *   + 0.08 if patternCount ≥ 3 (e.g. repeated split payments)
 *   + 0.07 if a graph anomaly id (GA-*) is among the evidence
 *   clamped to [0.55, 0.95]
 */

import { DOCS } from "../data/docs";
import { TRANSACTIONS } from "../data/transactions";
import type {
  AgentFinding,
  AgentResult,
  GraphResult,
  RegulationRef,
  Severity,
  DbscanResult,
  Transaction,
  UnstructuredDoc,
} from "../types";

/** Fraud-type label for DBSCAN density-noise findings (statistical outlier, not confirmed fraud). */
export const DBSCAN_OUTLIER_FRAUD_TYPE = "Structured anomaly — density outlier";

/**
 * Explicit corpus for a run.
 * When this object is supplied, `docs` MUST be an array — use `[]` when there are
 * no documents. Silent fallback to planted DOCS is forbidden (ledger data-integrity).
 * Omitting the entire corpus argument keeps the demo convenience path (planted txs+docs).
 */
export type AgentCorpus = {
  transactions?: Transaction[];
  docs: UnstructuredDoc[];
};

/* ------------------------- shared regulation refs -------------------------- */

const R = {
  sox302: { code: "SOX §302", body: "Sarbanes-Oxley Act", description: "Officers must personally certify that financial reports do not contain material misstatements." } as RegulationRef,
  sox404: { code: "SOX §404(a)-(b)", body: "Sarbanes-Oxley Act", description: "Management and auditors must assess internal controls over financial reporting (ICFR)." } as RegulationRef,
  sox802: { code: "SOX §802", body: "Sarbanes-Oxley Act", description: "Criminal penalties (up to 20 years) for destroying or altering records to impede an official proceeding." } as RegulationRef,
  sox906: { code: "SOX §906", body: "Sarbanes-Oxley Act", description: "Corporate responsibility for reports: knowing false certification — up to $1M fine / 10 years; willful — up to $5M / 20 years." } as RegulationRef,
  sec10b5: { code: "SEC Rule 10b-5", body: "Securities and Exchange Commission", description: "Prohibits fraudulent or misleading statements in connection with buying or selling securities." } as RegulationRef,
  sab101: { code: "SEC SAB 101/104", body: "Securities and Exchange Commission", description: "Staff Accounting Bulletin revenue-recognition guidance — revenue must be realised or realizable and earned." } as RegulationRef,
  regsx: { code: "SEC Reg S-X 17 CFR 210", body: "Securities and Exchange Commission", description: "Form and content of financial statements required in SEC filings." } as RegulationRef,
  gaap606: { code: "GAAP ASC 606", body: "FASB Accounting Standards Codification", description: "Revenue from Contracts with Customers — five-step model; control must transfer before recognition." } as RegulationRef,
  gaap850: { code: "GAAP ASC 850", body: "FASB Accounting Standards Codification", description: "Related-Party Disclosures — material related-party transactions must be disclosed." } as RegulationRef,
  gaap450: { code: "GAAP ASC 450", body: "FASB Accounting Standards Codification", description: "Contingencies — losses that are probable and estimable must be accrued." } as RegulationRef,
  fincenSar: { code: "FinCEN 31 CFR 1020.320", body: "Financial Crimes Enforcement Network", description: "Suspicious Activity Reports must be filed for suspected money movement above thresholds." } as RegulationRef,
  acfeBilling: { code: "ACFE Fraud Tree — Billing Schemes", body: "Association of Certified Fraud Examiners", description: "Shell-company, invoice-splitting and duplicate-billing patterns used to divert company funds." } as RegulationRef,
} as const;

/* ------------------------ evidence-strength confidence --------------------- */

export function evidenceConfidence(opts: {
  evidenceIds: string[];
  patternCount?: number;
}): number {
  const ids = [...new Set(opts.evidenceIds.filter(Boolean))];
  const hasLedger = ids.some((id) => id.startsWith("TX-"));
  const hasDoc = ids.some((id) => id.startsWith("DOC-"));
  const hasGraph = ids.some((id) => id.startsWith("GA-"));
  const patternCount = opts.patternCount ?? 0;

  let score = 0.5;
  score += 0.08 * Math.min(ids.length, 5);
  if (hasLedger && hasDoc) score += 0.1;
  if (patternCount >= 3) score += 0.08;
  if (hasGraph) score += 0.07;

  return Math.round(Math.min(0.95, Math.max(0.55, score)) * 100) / 100;
}

/* ------------------------------ helper probes ------------------------------ */

function duplicates(transactions: Transaction[]): { a: string; b: string; amount: number; vendor: string; days: number }[] {
  const pairs: { a: string; b: string; amount: number; vendor: string; days: number }[] = [];
  for (let i = 0; i < transactions.length; i++) {
    for (let j = i + 1; j < transactions.length; j++) {
      const t1 = transactions[i];
      const t2 = transactions[j];
      if (t1.vendorId === t2.vendorId && t1.amount === t2.amount) {
        const days = Math.abs(new Date(t1.date).getTime() - new Date(t2.date).getTime()) / 86_400_000;
        if (days <= 7 && days > 0) {
          pairs.push({ a: t1.id, b: t2.id, amount: t1.amount, vendor: t1.vendorName, days: Math.round(days) });
        }
      }
    }
  }
  return pairs;
}

function thresholdSplits(transactions: Transaction[]) {
  const inBand = transactions.filter((t) => t.amount >= 9_000 && t.amount < 10_000);
  const byVendor = new Map<string, typeof inBand>();
  for (const t of inBand) {
    const list = byVendor.get(t.vendorId) ?? [];
    list.push(t);
    byVendor.set(t.vendorId, list);
  }
  const repeated: typeof inBand = [];
  for (const list of byVendor.values()) {
    if (list.length >= 3) repeated.push(...list);
  }
  return repeated.sort((a, b) => a.date.localeCompare(b.date));
}

function offHours(transactions: Transaction[]) {
  return transactions.filter((t) => t.isWeekend || t.hourOfDay < 7 || t.hourOfDay >= 20);
}

/** Vendors with ≥2 off-hours payments (any vendor — not hardcoded). */
function offHoursByVendor(transactions: Transaction[]) {
  const off = offHours(transactions);
  const byVendor = new Map<string, Transaction[]>();
  for (const t of off) {
    const list = byVendor.get(t.vendorId) ?? [];
    list.push(t);
    byVendor.set(t.vendorId, list);
  }
  return [...byVendor.entries()]
    .filter(([, list]) => list.length >= 2)
    .map(([vendorId, list]) => ({
      vendorId,
      vendorName: list[0].vendorName,
      payments: list.sort((a, b) => a.date.localeCompare(b.date)),
      total: list.reduce((s, t) => s + t.amount, 0),
      approvers: [...new Set(list.map((t) => t.approver))],
    }));
}

function docsMatching(docs: UnstructuredDoc[], re: RegExp) {
  return docs.filter((d) => re.test(`${d.title}\n${d.body}\n${d.from}`));
}

/** BEC-style: urgency + bank redirect + verification bypass in the same document. */
function findBecDocs(docs: UnstructuredDoc[]) {
  return docs.filter((d) => {
    const text = `${d.title}\n${d.body}\n${d.from}`.toLowerCase();
    const urgent = /urgent|same-day|process today|before \d/.test(text);
    const redirect = /wire instructions have changed|new account|route .{0,40}payment|bank(?:ing)? (?:details|transition)|acc[- ]?\d+/i.test(text);
    const bypass = /do not call|don'?t call|number on file|temporarily down|verification bypass/i.test(text);
    return urgent && redirect && bypass;
  });
}

function findPurgeDocs(docs: UnstructuredDoc[]) {
  return docsMatching(
    docs,
    /delete (?:the )?(?:earlier )?email|move .{0,40}personal archive|purge|destroy .{0,30}record|remove .{0,40}(?:trail|folder|chain)/i
  );
}

function findBillAndHoldDocs(docs: UnstructuredDoc[]) {
  return docsMatching(
    docs,
    /bill-and-hold|held in (?:our |the )?warehouse|customer sign-off .{0,40}not (?:come )?back|agreed verbally/i
  );
}

function findStructuringMemos(docs: UnstructuredDoc[]) {
  return docsMatching(
    docs,
    /under the \$?10,?000|below the procurement committee|five separate|each a bit under|threshold/i
  );
}

function findRelatedPartyDocs(docs: UnstructuredDoc[]) {
  return docsMatching(
    docs,
    /related[- ]party|questionnaire is not on file|representation was verbal|no directors or officers/i
  );
}

/**
 * Rapid vendor escalation: first payment within ~8 months of last,
 * ≥5 payments, ≥$50k total, ≥80% approved by a single person,
 * and max payment ≥ 5× first payment.
 */
function vendorEscalations(transactions: Transaction[]) {
  const byVendor = new Map<string, Transaction[]>();
  for (const t of transactions) {
    const list = byVendor.get(t.vendorId) ?? [];
    list.push(t);
    byVendor.set(t.vendorId, list);
  }

  const out: {
    vendorId: string;
    vendorName: string;
    payments: Transaction[];
    total: number;
    first: Transaction;
    last: Transaction;
    max: Transaction;
    dominantApprover: string;
    approverShare: number;
    spanDays: number;
  }[] = [];

  for (const [vendorId, list] of byVendor) {
    if (list.length < 5) continue;
    const sorted = [...list].sort((a, b) => a.date.localeCompare(b.date));
    const first = sorted[0];
    const last = sorted[sorted.length - 1];
    const spanDays =
      (new Date(last.date).getTime() - new Date(first.date).getTime()) / 86_400_000;
    if (spanDays <= 0 || spanDays > 250) continue;

    const total = sorted.reduce((s, t) => s + t.amount, 0);
    if (total < 50_000) continue;

    const max = sorted.reduce((m, t) => (t.amount > m.amount ? t : m), sorted[0]);
    if (max.amount < first.amount * 5) continue;

    const approverCounts = new Map<string, number>();
    for (const t of sorted) approverCounts.set(t.approver, (approverCounts.get(t.approver) ?? 0) + 1);
    let dominantApprover = "";
    let dominantCount = 0;
    for (const [a, c] of approverCounts) {
      if (c > dominantCount) {
        dominantApprover = a;
        dominantCount = c;
      }
    }
    const approverShare = dominantCount / sorted.length;
    if (approverShare < 0.8) continue;

    out.push({
      vendorId,
      vendorName: first.vendorName,
      payments: sorted,
      total,
      first,
      last,
      max,
      dominantApprover,
      approverShare,
      spanDays: Math.round(spanDays),
    });
  }
  return out;
}

/** Large late-period payment vs that vendor's own median (cut-off acceleration proxy). */
function latePeriodSpikes(transactions: Transaction[]) {
  const byVendor = new Map<string, Transaction[]>();
  for (const t of transactions) {
    const list = byVendor.get(t.vendorId) ?? [];
    list.push(t);
    byVendor.set(t.vendorId, list);
  }
  const spikes: { vendorName: string; spike: Transaction; median: number; ratio: number }[] = [];
  for (const list of byVendor.values()) {
    if (list.length < 3) continue;
    const amounts = [...list.map((t) => t.amount)].sort((a, b) => a - b);
    const median = amounts[Math.floor(amounts.length / 2)];
    for (const t of list) {
      const month = Number(t.date.slice(5, 7));
      if (month !== 11 && month !== 12) continue;
      // 2.5× that vendor's own median in Nov/Dec flags cut-off acceleration
      if (median > 0 && t.amount >= median * 2.5 && t.amount >= 20_000) {
        spikes.push({
          vendorName: t.vendorName,
          spike: t,
          median,
          ratio: Math.round((t.amount / median) * 10) / 10,
        });
      }
    }
  }
  return spikes;
}

function highest(sev: Severity[]): Severity {
  const order: Severity[] = ["critical", "high", "medium", "low", "info"];
  for (const s of order) if (sev.includes(s)) return s;
  return "info";
}

/**
 * Build payment-agent findings from DBSCAN noise points.
 * - Only `isNoise === true` points become findings (cluster members do not).
 * - Only points whose id exists in the active transaction corpus (ledger isolation).
 * - Wording treats noise as statistically unusual, not confirmed fraud.
 * - Dedupes against existing findings that already flag the same TX for this fraud type.
 * - Does not suppress other legitimate findings that share the same TX evidence.
 */
export function buildDbscanNoiseFindings(
  dbscan: DbscanResult,
  transactions: Transaction[],
  existingFindings: AgentFinding[] = []
): AgentFinding[] {
  const txById = new Map(transactions.map((t) => [t.id, t]));
  const alreadyCovered = new Set<string>();
  for (const f of existingFindings) {
    if (f.fraudType !== DBSCAN_OUTLIER_FRAUD_TYPE) continue;
    for (const ref of f.evidenceRefs) {
      if (txById.has(ref)) alreadyCovered.add(ref);
    }
  }

  const points = Array.isArray(dbscan?.points) ? dbscan.points : [];
  const out: AgentFinding[] = [];

  for (const point of points) {
    if (!point || !point.isNoise) continue;
    if (typeof point.id !== "string" || !point.id.trim()) continue;
    const txId = point.id.trim();
    if (!txById.has(txId)) continue; // never invent findings for txs outside the active corpus
    if (alreadyCovered.has(txId)) continue; // same TX + same density-outlier issue already filed

    const tx = txById.get(txId)!;
    const amount = Number.isFinite(point.amount) ? point.amount : tx.amount;
    const vendorName = point.vendorName || tx.vendorName || tx.vendorId;
    const date = point.date || tx.date || "unknown date";
    const hourOfDay =
      typeof point.hourOfDay === "number" && Number.isFinite(point.hourOfDay)
        ? point.hourOfDay
        : tx.hourOfDay;
    const isWeekend = typeof point.isWeekend === "boolean" ? point.isWeekend : tx.isWeekend;
    const evidence = [txId];
    const timingNote = isWeekend
      ? `weekend @ hour ${hourOfDay}`
      : `weekday @ hour ${hourOfDay}`;

    out.push({
      id: `F-PAY-006-${txId}`,
      agentId: "payment_agent",
      title: `Unusual transaction pattern detected — ${vendorName} ($${amount.toLocaleString()})`,
      severity: "medium",
      confidence: evidenceConfidence({ evidenceIds: evidence }),
      evidenceRefs: evidence,
      detail: `DBSCAN marked ${txId} as density noise (eps=${dbscan.eps}, minPts=${dbscan.minPts}) in log-amount × timing-risk feature space. Amount $${amount.toLocaleString()}, date ${date}, ${timingNote}, vendor ${vendorName} (${tx.vendorId}). Cluster id=${point.clusterId}. Statistical outlier relative to peer disbursements — not proof of fraud by itself.`,
      plain: `A payment to ${vendorName} for $${amount.toLocaleString()} (${txId}) sits outside the normal clusters for this ledger. Unusual does not mean fraudulent — it means the amount/timing pattern deserves a closer look.`,
      regulationRefs: [R.sox404],
      fraudType: DBSCAN_OUTLIER_FRAUD_TYPE,
    });
    alreadyCovered.add(txId);
  }

  return out;
}

function extractAccountRefs(text: string): string[] {
  const refs: string[] = [];
  const re = /\bACC[- ]?\d+\b/gi;
  let m: RegExpExecArray | null;
  while ((m = re.exec(text))) refs.push(m[0].toUpperCase().replace(" ", "-"));
  return [...new Set(refs)];
}

/* ------------------------------- the agents -------------------------------- */

export function runAgents(
  dbscan: DbscanResult,
  graph: GraphResult,
  corpus?: AgentCorpus
): AgentResult[] {
  // Explicit document source:
  // - No corpus arg → demo unit-test convenience (planted TRANSACTIONS + DOCS).
  // - Corpus provided → docs must be an explicit array; never `?? DOCS`.
  let txs: Transaction[];
  let docs: UnstructuredDoc[];
  if (corpus === undefined) {
    txs = TRANSACTIONS;
    docs = DOCS;
  } else {
    if (!Array.isArray(corpus.docs)) {
      throw new Error(
        "runAgents: corpus.docs must be an explicit UnstructuredDoc[] (pass [] when no documents)."
      );
    }
    txs = corpus.transactions ?? TRANSACTIONS;
    docs = corpus.docs;
  }

  /* ------------------------- Invoice Agent ------------------------- */
  const invoiceFindings: AgentFinding[] = [];
  const splits = thresholdSplits(txs);
  if (splits.length >= 3) {
    const vendorName = splits[0].vendorName;
    const evidence = splits.map((t) => t.id);
    const memos = findStructuringMemos(docs);
    for (const m of memos) evidence.push(m.id);
    invoiceFindings.push({
      id: "F-INV-001",
      agentId: "invoice_agent",
      title: `Invoice splitting just under the $10,000 approval limit (${splits.length} payments)`,
      severity: "high",
      confidence: evidenceConfidence({ evidenceIds: evidence, patternCount: splits.length }),
      evidenceRefs: evidence,
      detail: `${splits.length} payments to ${vendorName} fall in the $9,000–$9,999 band (${evidence.filter((e) => e.startsWith("TX-")).join(", ")})${memos.length ? `; structuring language also present in ${memos.map((m) => m.id).join(", ")}` : ""}.`,
      plain: `One purchase stream was sliced into ${splits.length} invoices just under the $10,000 approval line for ${vendorName}, which can dodge dual-authorization controls.`,
      regulationRefs: [R.sox404, R.acfeBilling],
      fraudType: "Billing scheme — invoice splitting",
    });
  }

  const dupPairs = duplicates(txs);
  if (dupPairs.length >= 1) {
    const evidence = [...dupPairs.flatMap((p) => [p.a, p.b])];
    const reissueDocs = docsMatching(docs, /re-issued|process both invoices|original and re-issue/i);
    for (const d of reissueDocs) evidence.push(d.id);
    invoiceFindings.push({
      id: "F-INV-002",
      agentId: "invoice_agent",
      title: `Duplicate billing pairs detected (${dupPairs.length})`,
      severity: "high",
      confidence: evidenceConfidence({ evidenceIds: evidence, patternCount: dupPairs.length }),
      evidenceRefs: [...new Set(evidence)],
      detail: `Pairs: ${dupPairs.map((p) => `${p.a}/${p.b} ($${p.amount.toLocaleString()}, ${p.days}d apart, ${p.vendor})`).join("; ")}${reissueDocs.length ? `. Supporting invoice language in ${reissueDocs.map((d) => d.id).join(", ")}` : ""}.`,
      plain: `The same amount was paid twice to the same vendor within a week (${dupPairs.length} pair${dupPairs.length > 1 ? "s" : ""}). That is a classic duplicate-billing / double-payment risk.`,
      regulationRefs: [R.sox404, R.acfeBilling],
      fraudType: "Billing scheme — duplicate payment",
    });
  }

  const roundBilling = docs.filter(
    (d) => d.kind === "invoice" && d.amount != null && d.amount % 1000 === 0 && d.amount >= 10_000
  );
  const vagueRound = roundBilling.filter((d) =>
    /TBD|to be finalized|as discussed|no purchase order|deliverables TBD/i.test(d.body)
  );
  for (const d of vagueRound) {
    const evidence = [d.id];
    invoiceFindings.push({
      id: "F-INV-003",
      agentId: "invoice_agent",
      title: `Round-amount invoice with vague scope (${d.id})`,
      severity: "medium",
      confidence: evidenceConfidence({ evidenceIds: evidence }),
      evidenceRefs: evidence,
      detail: `${d.id} bills $${d.amount!.toLocaleString()} (round thousand) with vague/open pricing or missing PO language.`,
      plain: `A large round-number invoice (${d.id}) lacks clear deliverables or a purchase order — a common pattern for fictitious or inflated charges.`,
      regulationRefs: [R.sox404, R.regsx],
      fraudType: "Billing scheme — fictitious services",
    });
  }

  /* ------------------------- Payment Agent ------------------------- */
  const paymentFindings: AgentFinding[] = [];
  const offGroups = offHoursByVendor(txs);
  for (const g of offGroups) {
    const evidence = g.payments.map((t) => t.id);
    paymentFindings.push({
      id: offGroups.length === 1 ? "F-PAY-001" : `F-PAY-001-${g.vendorId}`,
      agentId: "payment_agent",
      title: `Weekend / late-night approvals — ${g.vendorName} (${g.payments.length} payments, $${g.total.toLocaleString()})`,
      severity: "high",
      confidence: evidenceConfidence({ evidenceIds: evidence, patternCount: g.payments.length }),
      evidenceRefs: evidence,
      detail: `${g.payments.length} off-hours payments to ${g.vendorName} (${g.vendorId}) totaling $${g.total.toLocaleString()}; approver(s): ${g.approvers.join(", ")}. IDs: ${evidence.join(", ")}.`,
      plain: `$${g.total.toLocaleString()} to ${g.vendorName} was approved outside normal business hours. Fraudsters often avoid times when colleagues are watching.`,
      regulationRefs: [R.sox404, R.acfeBilling],
      fraudType: "Control override — timing",
    });
  }

  const becDocs = findBecDocs(docs);
  for (const bec of becDocs) {
    const accounts = extractAccountRefs(`${bec.body} ${bec.title}`);
    const evidence = [bec.id, ...accounts];
    paymentFindings.push({
      id: becDocs.length === 1 ? "F-PAY-002" : `F-PAY-002-${bec.id}`,
      agentId: "payment_agent",
      title: "Bank-account redirection request with urgency and verification bypass",
      severity: "critical",
      confidence: evidenceConfidence({ evidenceIds: evidence }),
      evidenceRefs: evidence,
      detail: `${bec.id} from "${bec.from}" combines urgency, payment/bank redirection, and an instruction to skip normal callback verification${accounts.length ? ` (account refs: ${accounts.join(", ")})` : ""}.`,
      plain: `An urgent message asks staff to change where payments go and not to verify through the normal channel — the classic business-email-compromise pattern.`,
      regulationRefs: [R.sox404, R.fincenSar],
      fraudType: "Business Email Compromise (BEC)",
    });
  }

  if (dupPairs.length >= 1) {
    const pair = dupPairs[0];
    const evidence = [pair.a, pair.b];
    paymentFindings.push({
      id: "F-PAY-003",
      agentId: "payment_agent",
      title: `Duplicate payment executed — ${pair.vendor}, $${pair.amount.toLocaleString()}, ${pair.days}d apart`,
      severity: "high",
      confidence: evidenceConfidence({ evidenceIds: evidence }),
      evidenceRefs: evidence,
      detail: `${pair.a} and ${pair.b} both cleared for $${pair.amount.toLocaleString()} to ${pair.vendor} within ${pair.days} day(s).`,
      plain: `Two identical payments went out close together for ${pair.vendor}. That is an execution-side duplicate-payment failure.`,
      regulationRefs: [R.sox404],
      fraudType: "Billing scheme — duplicate payment",
    });
  }

  if (splits.length >= 3) {
    const evidence = splits.map((t) => t.id);
    const memos = findStructuringMemos(docs);
    for (const m of memos) evidence.push(m.id);
    paymentFindings.push({
      id: "F-PAY-004",
      agentId: "payment_agent",
      title: `Approval-limit structuring executed (${splits.length} threshold-band payments)`,
      severity: "high",
      confidence: evidenceConfidence({ evidenceIds: evidence, patternCount: splits.length }),
      evidenceRefs: evidence,
      detail: `Payment rail shows ${splits.length} disbursements in the $9,000–$9,999 window to ${splits[0].vendorName}: ${splits.map((t) => t.id).join(", ")}${memos.length ? `; memo support: ${memos.map((m) => m.id).join(", ")}` : ""}.`,
      plain: `The payment system itself shows split buying just under the dual-approval threshold for ${splits[0].vendorName}.`,
      regulationRefs: [R.sox404, R.acfeBilling],
      fraudType: "Approval-limit structuring",
    });
  }

  const cycleAnoms = [
    ...new Map(
      graph.anomalies.filter((a) => a.kind === "cycle").map((a) => [a.id, a])
    ).values(),
  ];
  for (const cycleAnom of cycleAnoms) {
    const evidence = [cycleAnom.id, ...cycleAnom.nodeIds];
    paymentFindings.push({
      id: cycleAnoms.length === 1 ? "F-PAY-005" : `F-PAY-005-${cycleAnom.id}`,
      agentId: "payment_agent",
      title: `Inter-vendor transfer loop visible on the payment rail (${cycleAnom.id})`,
      severity: "high",
      confidence: evidenceConfidence({ evidenceIds: evidence }),
      evidenceRefs: evidence,
      detail: `Graph cycle anomaly ${cycleAnom.id}: ${cycleAnom.title}. Nodes: ${cycleAnom.nodeIds.join(" → ")}.`,
      plain: `Money appears to loop between vendors (${cycleAnom.title}). Circular payment flows are a common shell-vendor laundering pattern.`,
      regulationRefs: [R.sox404, R.fincenSar],
      fraudType: "Shell-vendor ring",
    });
  }

  /* -------------------------- Revenue Agent ------------------------- */
  const revenueFindings: AgentFinding[] = [];
  const billHoldDocs = findBillAndHoldDocs(docs);
  for (const d of billHoldDocs) {
    const evidence = [d.id];
    revenueFindings.push({
      id: billHoldDocs.length === 1 ? "F-REV-001" : `F-REV-001-${d.id}`,
      agentId: "revenue_agent",
      title: "Bill-and-hold / premature revenue language in cut-off correspondence",
      severity: "critical",
      confidence: evidenceConfidence({ evidenceIds: evidence }),
      evidenceRefs: evidence,
      detail: `${d.id} (${d.date}) contains bill-and-hold / warehouse holding / missing customer sign-off language indicating revenue may have been booked before control transferred.`,
      plain: `Correspondence shows revenue may have been counted before the customer accepted the goods — a classic premature revenue-recognition risk.`,
      regulationRefs: [R.gaap606, R.sab101, R.sec10b5],
      fraudType: "Improper revenue recognition — timing",
    });
  }

  // Only when bill-and-hold evidence exists AND ledger shows a late-period spike.
  const spikes = latePeriodSpikes(txs);
  if (billHoldDocs.length > 0 && spikes.length > 0) {
    const evidence = [
      ...billHoldDocs.map((d) => d.id),
      ...spikes.map((s) => s.spike.id),
    ];
    revenueFindings.push({
      id: "F-REV-002",
      agentId: "revenue_agent",
      title: "Late-period payment spike alongside bill-and-hold cut-off risk",
      severity: "medium",
      confidence: evidenceConfidence({ evidenceIds: evidence, patternCount: spikes.length }),
      evidenceRefs: [...new Set(evidence)],
      detail: `Bill-and-hold docs (${billHoldDocs.map((d) => d.id).join(", ")}) coincide with late-period spikes: ${spikes
        .map((s) => `${s.spike.id} ${s.vendorName} $${s.spike.amount.toLocaleString()} (${s.ratio}× vendor median $${s.median.toLocaleString()})`)
        .join("; ")}.`,
      plain: `A large late-year payment sits next to bill-and-hold cut-off language — growth may be pulled forward from future periods.`,
      regulationRefs: [R.sab101],
      fraudType: "Revenue quality — cut-off acceleration",
    });
  }

  /* ------------------------ Disclosure Agent ------------------------ */
  const disclosureFindings: AgentFinding[] = [];
  const relatedPartyAnoms = graph.anomalies.filter((a) => a.kind === "related_party");
  const rpDocs = findRelatedPartyDocs(docs);
  for (const rp of relatedPartyAnoms) {
    const evidence = [rp.id, ...rp.nodeIds];
    for (const d of rpDocs) evidence.push(d.id);
    disclosureFindings.push({
      id: relatedPartyAnoms.length === 1 ? "F-DIS-001" : `F-DIS-001-${rp.id}`,
      agentId: "disclosure_agent",
      title: `Related-party relationship flagged against disclosure record (${rp.id})`,
      severity: "high",
      confidence: evidenceConfidence({ evidenceIds: evidence }),
      evidenceRefs: [...new Set(evidence)],
      detail: `Graph anomaly ${rp.id}: ${rp.title}${rpDocs.length ? `. Disclosure language reviewed in ${rpDocs.map((d) => d.id).join(", ")}` : " (no related-party disclosure document present in corpus)"}.`,
      plain: `A related-party link appears in the vendor network (${rp.title})${rpDocs.length ? " and conflicts with or weakens the disclosure paperwork" : ""}. Hidden supplier relationships must be disclosed.`,
      regulationRefs: [R.gaap850, R.sox302, R.sec10b5],
      fraudType: "Omitted disclosure — related party",
    });
  }

  const vague = docs.filter((d) =>
    /TBD|to be finalized|as discussed|reasonably requested/i.test(d.body)
  );
  if (vague.length >= 3) {
    const evidence = vague.map((d) => d.id);
    disclosureFindings.push({
      id: "F-DIS-002",
      agentId: "disclosure_agent",
      title: `Vague contractual terms across ${vague.length} documents`,
      severity: "medium",
      confidence: evidenceConfidence({ evidenceIds: evidence, patternCount: vague.length }),
      evidenceRefs: evidence,
      detail: `Recurring vague language in ${evidence.join(", ")}.`,
      plain: `Several contracts/invoices use fuzzy phrases with unclear prices or deliverables, which makes inflated charges harder to challenge.`,
      regulationRefs: [R.gaap450, R.sox404],
      fraudType: "Contract ambiguity",
    });
  }

  const purgeDocs = findPurgeDocs(docs);
  for (const d of purgeDocs) {
    const evidence = [d.id];
    disclosureFindings.push({
      id: purgeDocs.length === 1 ? "F-DIS-003" : `F-DIS-003-${d.id}`,
      agentId: "disclosure_agent",
      title: "Audit-relevant correspondence slated for removal from disclosure records",
      severity: "critical",
      confidence: evidenceConfidence({ evidenceIds: evidence }),
      evidenceRefs: evidence,
      detail: `${d.id} instructs deletion/archival of records that would normally support disclosure and audit trails.`,
      plain: `Documents that explain suspicious activity were told to disappear before auditors arrive.`,
      regulationRefs: [R.sox802, R.regsx],
      fraudType: "Records destruction",
    });
  }

  /* -------------------------- Vendor Agent ------------------------- */
  const vendorFindings: AgentFinding[] = [];
  for (const cycle of cycleAnoms) {
    const evidence = [cycle.id, ...cycle.nodeIds];
    vendorFindings.push({
      id: cycleAnoms.length === 1 ? "F-VEN-001" : `F-VEN-001-${cycle.id}`,
      agentId: "vendor_agent",
      title: `Circular payment flow across vendors (${cycle.id})`,
      severity: "critical",
      confidence: evidenceConfidence({ evidenceIds: evidence }),
      evidenceRefs: evidence,
      detail: `Graph cycle ${cycle.id}: ${cycle.title}. Nodes: ${cycle.nodeIds.join(" → ")}.`,
      plain: `Vendors pass money in a circle (${cycle.title}). Real businesses rarely pay each other in loops; fabricated vendors often do.`,
      regulationRefs: [R.sox404, R.fincenSar],
      fraudType: "Shell-vendor ring",
    });
  }

  const sharedAnoms = graph.anomalies.filter((a) => a.kind === "shared_account");
  for (const shared of sharedAnoms) {
    const evidence = [shared.id, ...shared.nodeIds];
    vendorFindings.push({
      id: sharedAnoms.length === 1 ? "F-VEN-002" : `F-VEN-002-${shared.id}`,
      agentId: "vendor_agent",
      title: `Distinct vendors share banking identity (${shared.id})`,
      severity: "high",
      confidence: evidenceConfidence({ evidenceIds: evidence }),
      evidenceRefs: [...new Set(evidence)],
      detail: `Shared-account anomaly ${shared.id}: ${shared.title}. Nodes: ${shared.nodeIds.join(", ")}.`,
      plain: `Multiple suppliers appear to share the same banking destination (${shared.title}). That is a risk indicator for common control — not proof of fraud by itself.`,
      regulationRefs: [R.sox404, R.gaap850],
      fraudType: "Shell company — common ownership",
    });
  }

  const escalations = vendorEscalations(txs);
  for (const e of escalations) {
    const evidence = [e.vendorId, ...e.payments.map((t) => t.id)];
    const degree = graph.anomalies.find(
      (a) => a.kind === "degree_spike" && a.nodeIds.includes(e.vendorId)
    );
    if (degree) evidence.push(degree.id);
    vendorFindings.push({
      id: escalations.length === 1 ? "F-VEN-003" : `F-VEN-003-${e.vendorId}`,
      agentId: "vendor_agent",
      title: `Rapid vendor escalation — ${e.vendorName} ($${e.total.toLocaleString()} in ${e.spanDays}d)`,
      severity: "high",
      confidence: evidenceConfidence({
        evidenceIds: evidence,
        patternCount: e.payments.length,
      }),
      evidenceRefs: evidence,
      detail: `${e.vendorName} (${e.vendorId}) grew from first payment ${e.first.id} $${e.first.amount.toLocaleString()} to max ${e.max.id} $${e.max.amount.toLocaleString()} over ${e.spanDays} days; ${Math.round(e.approverShare * 100)}% of ${e.payments.length} payments approved by ${e.dominantApprover}.`,
      plain: `A relatively new vendor ramped spend quickly under one approver. Fast-growing single-approver vendors need extra scrutiny.`,
      regulationRefs: [R.sox404, R.acfeBilling],
      fraudType: "Vendor escalation",
    });
  }

  /* ------------------------ Compliance Agent ------------------------ */
  const complianceFindings: AgentFinding[] = [];
  for (const d of purgeDocs) {
    const evidence = [d.id];
    complianceFindings.push({
      id: purgeDocs.length === 1 ? "F-CMP-001" : `F-CMP-001-${d.id}`,
      agentId: "compliance_agent",
      title: "Document-destruction request ahead of audit",
      severity: "critical",
      confidence: evidenceConfidence({ evidenceIds: evidence }),
      evidenceRefs: evidence,
      detail: `${d.id} contains instructions to delete or personally archive audit-relevant correspondence — SOX §802 exposure.`,
      plain: `A message tells staff to delete or hide records before audit. Destroying records to impede auditors is itself a serious violation.`,
      regulationRefs: [R.sox802, R.sox906],
      fraudType: "Records destruction",
    });
  }

  if (dupPairs.length >= 1) {
    const evidence = [...new Set(dupPairs.flatMap((p) => [p.a, p.b]))];
    complianceFindings.push({
      id: "F-CMP-002",
      agentId: "compliance_agent",
      title: "ICFR deficiency: duplicate-payment controls failed",
      severity: "high",
      confidence: evidenceConfidence({ evidenceIds: evidence, patternCount: dupPairs.length }),
      evidenceRefs: evidence,
      detail: `${dupPairs.length} duplicate payment pair(s) cleared the ledger (${evidence.join(", ")}), indicating three-way-match / duplicate controls did not operate effectively.`,
      plain: `The company's duplicate-payment controls did not stop repeated identical payments. That is an internal-control failure.`,
      regulationRefs: [R.sox404],
      fraudType: "Internal control deficiency",
    });
  }

  for (const rpAnom of relatedPartyAnoms) {
    const evidence = [rpAnom.id, ...rpAnom.nodeIds];
    for (const d of rpDocs) evidence.push(d.id);
    complianceFindings.push({
      id: relatedPartyAnoms.length === 1 ? "F-CMP-003" : `F-CMP-003-${rpAnom.id}`,
      agentId: "compliance_agent",
      title: `Related-party screening control gap (${rpAnom.id})`,
      severity: "high",
      confidence: evidenceConfidence({ evidenceIds: evidence }),
      evidenceRefs: [...new Set(evidence)],
      detail: `Related-party graph anomaly ${rpAnom.id} (${rpAnom.title}) indicates screening did not prevent the relationship entering the vendor network${rpDocs.length ? `; reviewed ${rpDocs.map((d) => d.id).join(", ")}` : ""}.`,
      plain: `A related-party link (${rpAnom.title}) exists, which means onboarding screening either failed or was skipped.`,
      regulationRefs: [R.sox404, R.gaap850],
      fraudType: "Internal control deficiency — screening",
    });
  }

  /* ---- DBSCAN structured outliers → payment agent (after rule findings) ---- */
  // Dedup only against the same fraud type for the same TX. Other agents' findings
  // that cite the same TX remain (separate legitimate signals for cross-validation).
  const priorForDedupe = [
    ...invoiceFindings,
    ...paymentFindings,
    ...revenueFindings,
    ...disclosureFindings,
    ...vendorFindings,
    ...complianceFindings,
  ];
  paymentFindings.push(...buildDbscanNoiseFindings(dbscan, txs, priorForDedupe));

  /* ------------------------------ assemble ------------------------------ */

  const mk = (
    id: AgentResult["id"],
    name: string,
    icon: string,
    domain: string,
    color: string,
    coverage: string,
    findings: AgentFinding[]
  ): AgentResult => ({
    id,
    name,
    icon,
    domain,
    color,
    status: findings.some((f) => f.severity === "critical")
      ? "alert"
      : findings.length
        ? "watch"
        : "clear",
    findingsCount: findings.length,
    highestSeverity: highest(findings.map((f) => f.severity)),
    avgConfidence: findings.length
      ? findings.reduce((s, f) => s + f.confidence, 0) / findings.length
      : 0,
    findings,
    coverage,
  });

  return [
    mk("invoice_agent", "Invoice Agent", "ReceiptText", "Accounts Payable documents", "emerald", "Invoice-level patterns: duplicates, splitting, round amounts, missing POs, fictitious vendors", invoiceFindings),
    mk("payment_agent", "Payment Agent", "Landmark", "Disbursements & banking", "amber", "Payment execution: duplicates, timing anomalies, BEC redirection, bank-account changes, DBSCAN density outliers", paymentFindings),
    mk("revenue_agent", "Revenue Agent", "TrendingUp", "Revenue & cut-off", "rose", "Revenue recognition: cut-off, bill-and-hold, divergence from margin support", revenueFindings),
    mk("disclosure_agent", "Disclosure Agent", "FileSearch", "Reporting & contracts", "teal", "Disclosure completeness: related parties, vague terms, missing notes", disclosureFindings),
    mk("vendor_agent", "Vendor Agent", "Network", "Vendor master & network", "violet", "Vendor network: shell rings, shared accounts, related parties, escalation", vendorFindings),
    mk("compliance_agent", "Compliance Agent", "ShieldCheck", "Regulatory adherence", "orange", "Regulatory adherence: SOX/SEC/GAAP checks, records retention, ICFR", complianceFindings),
  ];
}
