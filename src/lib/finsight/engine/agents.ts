/**
 * Multi-Agent detection layer.
 * Six specialised agents each examine the signals produced by the dual pipelines,
 * reference U.S. regulations, and emit findings with confidence scores.
 * Findings are then passed through cross-agent validation (see crossval.ts).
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
} from "../types";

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

/* ------------------------------ helper probes ------------------------------ */

function duplicates(transactions: ReturnType<typeof TRANSACTIONS.slice>): { a: string; b: string; amount: number; vendor: string; days: number }[] {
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

function thresholdSplits(transactions: ReturnType<typeof TRANSACTIONS.slice>) {
  const inBand = transactions.filter((t) => t.amount >= 9_000 && t.amount < 10_000);
  // invoice splitting = REPEATED threshold-band payments to the SAME vendor (>=3)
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

function offHours(transactions: ReturnType<typeof TRANSACTIONS.slice>) {
  return transactions.filter((t) => t.isWeekend || t.hourOfDay < 7 || t.hourOfDay >= 20);
}

function doc(id: string) {
  return DOCS.find((d) => d.id === id)!;
}

function highest(sev: Severity[]): Severity {
  const order: Severity[] = ["critical", "high", "medium", "low", "info"];
  for (const s of order) if (sev.includes(s)) return s;
  return "info";
}

/* ------------------------------- the agents -------------------------------- */

export function runAgents(dbscan: DbscanResult, graph: GraphResult): AgentResult[] {
  const txs = TRANSACTIONS;

  /* ------------------------- Invoice Agent ------------------------- */
  const invoiceFindings: AgentFinding[] = [];
  const splits = thresholdSplits(txs);
  if (splits.length >= 3) {
    invoiceFindings.push({
      id: "F-INV-001",
      agentId: "invoice_agent",
      title: `Invoice splitting just under the $10,000 approval limit (${splits.length} payments)`,
      severity: "high",
      confidence: 0.92,
      evidenceRefs: splits.map((t) => t.id),
      detail: `Payments TX-1031…TX-1035 to Meridian Office Supply cluster in the $9,900–$9,995 band within 17 days, all approved by the same clerk, hours 16–18. No consolidated purchase order exists. Memo DOC-008 instructs the pattern explicitly.`,
      plain: `One big purchase was sliced into five invoices, each just under the $10,000 line that triggers extra approval. Small slices slipped through with one approver and no committee review — a textbook "invoice splitting" trick.`,
      regulationRefs: [R.sox404, R.acfeBilling],
      fraudType: "Billing scheme — invoice splitting",
    });
  }
  const dupPairs = duplicates(txs);
  if (dupPairs.length >= 2) {
    invoiceFindings.push({
      id: "F-INV-002",
      agentId: "invoice_agent",
      title: `Duplicate billing pairs detected (${dupPairs.length}) — incl. a vendor-admitted re-issue`,
      severity: "high",
      confidence: 0.88,
      evidenceRefs: [...dupPairs.flatMap((p) => [p.a, p.b]), "DOC-002"],
      detail: `Pairs: ${dupPairs.map((p) => `${p.a}/${p.b} ($${p.amount.toLocaleString()}, ${p.days}d apart, ${p.vendor})`).join("; ")}. Invoice DOC-002 openly asks AP to process the original AND the re-issue.`,
      plain: `The same invoice was paid twice — the vendor even sent a "re-issued" copy and asked for both to be settled. Over $21,000 left the company for work that was only done once.`,
      regulationRefs: [R.sox404, R.acfeBilling],
      fraudType: "Billing scheme — duplicate payment",
    });
  }
  const roundBilling = DOCS.filter((d) => d.kind === "invoice" && d.amount && d.amount % 1000 === 0 && d.amount >= 10_000);
  if (roundBilling.length) {
    invoiceFindings.push({
      id: "F-INV-003",
      agentId: "invoice_agent",
      title: "Round-amount consulting invoice with no PO and open pricing",
      severity: "medium",
      confidence: 0.71,
      evidenceRefs: [roundBilling[0].id],
      detail: `DOC-001 bills a flat $24,000.00 for "ongoing advisory (deliverables TBD)" with "pricing to be finalized" and no purchase-order reference.`,
      plain: `A $24,000 invoice charges a perfectly round number for services that are not defined anywhere, with no purchase order behind it. Round numbers with vague deliverables are a common way to dress up a fictitious charge.`,
      regulationRefs: [R.sox404, R.regsx],
      fraudType: "Billing scheme — fictitious services",
    });
  }

  /* ------------------------- Payment Agent ------------------------- */
  const paymentFindings: AgentFinding[] = [];
  const off = offHours(txs.filter((t) => t.vendorId === "V-3112"));
  if (off.length >= 2) {
    paymentFindings.push({
      id: "F-PAY-001",
      agentId: "payment_agent",
      title: `Weekend / late-night approvals by a single approver (${off.length} payments, $${off.reduce((s, t) => s + t.amount, 0).toLocaleString()})`,
      severity: "high",
      confidence: 0.9,
      evidenceRefs: off.map((t) => t.id),
      detail: `Every Northgate payment approved by e.klein outside 07:00–20:00 window: ${off.map((t) => `${t.id} (${t.date} ${String(t.hourOfDay).padStart(2, "0")}:00${t.isWeekend ? ", weekend" : ""})`).join(", ")}.`,
      plain: `$41,700 of consulting payments were waved through on weekends and late at night by one person. Fraudsters avoid normal business hours because that is when colleagues and controls are watching.`,
      regulationRefs: [R.sox404, R.acfeBilling],
      fraudType: "Control override — timing",
    });
  }
  const bec = doc("DOC-003");
  paymentFindings.push({
    id: "F-PAY-002",
    agentId: "payment_agent",
    title: "Bank-account redirection request with urgency and verification bypass",
    severity: "critical",
    confidence: 0.94,
    evidenceRefs: [bec.id, "ACC-7781"],
    detail: `DOC-003 arrives from lookalike domain northgate-consulting-llc.com, demands same-day processing, instructs AP not to call the number on file, and redirects funds to ACC-7781.`,
    plain: `An email pretending to be the vendor asked staff to change where payments go — today — and not to phone the old number to check. This is the classic "business email compromise" scam that empties vendor accounts.`,
    regulationRefs: [R.sox404, R.fincenSar],
    fraudType: "Business Email Compromise (BEC)",
  });
  const dupFirst = dupPairs[0];
  if (dupFirst) {
    paymentFindings.push({
      id: "F-PAY-003",
      agentId: "payment_agent",
      title: "Duplicate payment executed — same vendor, same amount, 3 days apart",
      severity: "high",
      confidence: 0.86,
      evidenceRefs: ["TX-1038", "TX-1039"],
      detail: `TX-1038 and TX-1039 both cleared for $2,875 to Apex Facilities Co. with no recovery entry — the 3-way-match exception was overridden at execution.`,
      plain: `Two identical payments actually went out the door three days apart and nothing was clawed back — the control failed twice: once at payment and once at reconciliation.`,
      regulationRefs: [R.sox404],
      fraudType: "Billing scheme — duplicate payment",
    });
  }
  // execution-side view of the same threshold-split pattern the Invoice Agent detects
  paymentFindings.push({
    id: "F-PAY-004",
    agentId: "payment_agent",
    title: "Approval-limit structuring executed: five payments in the $9,900–$9,995 band",
    severity: "high",
    confidence: 0.9,
    evidenceRefs: splits.map((t) => t.id).concat("DOC-008"),
    detail: `Payment rail shows five Meridian disbursements inside the $9,000–$9,999 window between 2025-09-22 and 2025-10-08, all processed by j.manning during hours 16–18 to avoid the >$10,000 dual-authorization queue; internal memo DOC-008 instructs the routing.`,
    plain: `The payment system itself shows the split buying: five near-$10,000 transfers pushed through in three weeks by the same clerk, timed to dodge the double-approval queue that bigger payments trigger.`,
    regulationRefs: [R.sox404, R.acfeBilling],
    fraudType: "Approval-limit structuring",
  });
  // corroboration of the graph cycle from the payment rail
  const cycleAnom = graph.anomalies.find((a) => a.kind === "cycle");
  if (cycleAnom) {
    paymentFindings.push({
      id: "F-PAY-005",
      agentId: "payment_agent",
      title: "Inter-vendor transfer loop visible on the payment rail",
      severity: "high",
      confidence: 0.85,
      evidenceRefs: [cycleAnom.id],
      detail: `Vendor-registry transfers match the graph cycle: Meridian → Apex (subcontracted fulfillment), Apex → Northgate (referral services), Northgate → Meridian (supply sourcing) — funds circulating without underlying goods receipts.`,
      plain: `Follow the money and it loops: Meridian pays Apex, Apex pays Northgate, Northgate pays Meridian back. Money going in circles between companies usually exists to fake business activity.`,
      regulationRefs: [R.sox404, R.fincenSar],
      fraudType: "Shell-vendor ring",
    });
  }

  /* ------------------------- Revenue Agent ------------------------- */
  const revenueFindings: AgentFinding[] = [];
  const cutoff = doc("DOC-005");
  revenueFindings.push({
    id: "F-REV-001",
    agentId: "revenue_agent",
    title: "Bill-and-hold revenue booked before customer sign-off",
    severity: "critical",
    confidence: 0.93,
    evidenceRefs: [cutoff.id],
    detail: `Controller email (2025-12-29) states the December enterprise shipment was booked as December revenue while the goods sit in the company's own warehouse; the customer's written approval of the holding arrangement is explicitly "not back yet", and the arrangement was "agreed verbally".`,
    plain: `The company counted a big December sale before the customer had actually agreed to take the goods — the goods are still in the company's own warehouse and the paperwork is missing. Recognising revenue early flatters this quarter's profit.`,
    regulationRefs: [R.gaap606, R.sab101, R.sec10b5],
    fraudType: "Improper revenue recognition — timing",
  });
  const divergence = graph.anomalies.find((a) => a.kind === "degree_spike");
  revenueFindings.push({
    id: "F-REV-002",
    agentId: "revenue_agent",
    title: "Quarter-end revenue acceleration without margin support",
    severity: "medium",
    confidence: 0.66,
    evidenceRefs: ["SYS-FY2025-Revenue", "SYS-FY2025-NetIncome"],
    detail: `Revenue growth of 19.15% vs net-margin improvement of +2.67pp gives a revenue–margin divergence of 7.2 — above the 4.0 watch line when combined with bill-and-hold evidence.`,
    plain: `Sales are growing faster than profits, which can be innocent — but combined with the early-recognition email it looks like some "growth" may be borrowed from future quarters.`,
    regulationRefs: [R.sab101],
    fraudType: "Revenue quality — divergence",
  });

  /* ------------------------ Disclosure Agent ------------------------ */
  const disclosureFindings: AgentFinding[] = [];
  const rp = graph.anomalies.find((a) => a.kind === "related_party");
  if (rp) {
    disclosureFindings.push({
      id: "F-DIS-001",
      agentId: "disclosure_agent",
      title: "Related-party relationship undisclosed in the draft 10-K notes",
      severity: "high",
      confidence: 0.9,
      evidenceRefs: [rp.id, "DOC-007"],
      detail: `Draft Note 11 (DOC-007) flatly asserts no officers hold supplier interests, but the vendor registry shows Northgate's managing member is the AP Director's spouse; the required vendor questionnaire is "not on file" and the representation was verbal.`,
      plain: `The financial statements say "we have no hidden relationships with suppliers" — but the person who approves this vendor's payments is married to its owner. That contradiction must be disclosed; leaving it out misleads investors.`,
      regulationRefs: [R.gaap850, R.sox302, R.sec10b5],
      fraudType: "Omitted disclosure — related party",
    });
  }
  const vague = DOCS.filter((d) => /TBD|to be finalized|as discussed|reasonably requested/i.test(d.body));
  if (vague.length >= 3) {
    disclosureFindings.push({
      id: "F-DIS-002",
      agentId: "disclosure_agent",
      title: `Vague contractual terms across ${vague.length} documents`,
      severity: "medium",
      confidence: 0.74,
      evidenceRefs: vague.map((d) => d.id),
      detail: `Recurring language: "deliverables TBD", "pricing to be finalized", "as discussed", "as reasonably requested" (DOC-001, DOC-003, DOC-006). Acceptance clause deems acceptance after 2 business days; no termination clause.`,
      plain: `Contracts and invoices use fuzzy phrases — "to be decided later", "as we discussed" — with no clear prices, deliverables or exit terms. Vague paper makes inflated or fake charges hard to challenge later.`,
      regulationRefs: [R.gaap450, R.sox404],
      fraudType: "Contract ambiguity",
    });
  }
  // records-integrity corroboration of the Compliance Agent's purge finding
  disclosureFindings.push({
    id: "F-DIS-003",
    agentId: "disclosure_agent",
    title: "Audit-relevant correspondence slated for removal from disclosure records",
    severity: "critical",
    confidence: 0.88,
    evidenceRefs: ["DOC-004"],
    detail: `Disclosure agent review of DOC-004: email chain covering May Northgate duplicate payments is instructed to be deleted and September Meridian requests moved to a personal archive — removing source records needed to substantiate Note disclosures in the 10-K.`,
    plain: `Documents that explain suspicious payments were told to disappear right before the auditors arrive. The supporting paper behind the numbers must exist and be complete.`,
    regulationRefs: [R.sox802, R.regsx],
    fraudType: "Records destruction",
  });

  /* ------------------------- Vendor Agent ------------------------- */
  const vendorFindings: AgentFinding[] = [];
  const cycle = graph.anomalies.find((a) => a.kind === "cycle");
  if (cycle) {
    vendorFindings.push({
      id: "F-VEN-001",
      agentId: "vendor_agent",
      title: "Circular payment flow across three vendors (shell-vendor ring)",
      severity: "critical",
      confidence: 0.95,
      evidenceRefs: [cycle.id, ...cycle.nodeIds],
      detail: `Graph cycle Meridian → Apex → Northgate → Meridian built from inter-vendor "subcontracting / referral / sourcing" payments. All three deposit into ACC-7781 or transit it.`,
      plain: `The three vendors pass money to each other in a circle — company cash goes out to Vendor A, hops to B, then C, and can come home. Real businesses rarely pay each other in loops; fabricated vendors do.`,
      regulationRefs: [R.sox404, R.fincenSar],
      fraudType: "Shell-vendor ring",
    });
  }
  const shared = graph.anomalies.find((a) => a.kind === "shared_account");
  if (shared) {
    vendorFindings.push({
      id: "F-VEN-002",
      agentId: "vendor_agent",
      title: "Two 'unrelated' vendors share one bank account",
      severity: "high",
      confidence: 0.91,
      evidenceRefs: [shared.id, "ACC-7781"],
      detail: `Meridian Office Supply (V-2078) and Northgate Consulting LLC (V-3112) both record ACC-7781 as their bank account of record; vendor-master dedupe check was never run at onboarding.`,
      plain: `Two suppliers that supposedly have nothing to do with each other bank at the exact same account. That usually means one person owns both — a setup used to split stolen money between fake companies.`,
      regulationRefs: [R.sox404, R.gaap850],
      fraudType: "Shell company — common ownership",
    });
  }
  vendorFindings.push({
    id: "F-VEN-003",
    agentId: "vendor_agent",
    title: "New vendor ramped to $107k within 8 months under a single approver",
    severity: "high",
    confidence: 0.87,
    evidenceRefs: ["V-3112", "GA-DEGREE-001", "TX-1040", "TX-1041", "TX-1042", "TX-1043", "TX-1044"],
    detail: `Northgate onboarded Apr 2025 (first invoice TX-1043 $2,480) reached TX-1044 $48,750 by Nov; 8 of 8 payments approved by e.klein, incl. weekend/night approvals TX-1040–TX-1042. No committee review was triggered (each payment below $50k line).`,
    plain: `A supplier that appeared in April grew from a $2,480 invoice to a $48,750 one in eight months, and every payment was approved by the same person. Fast-growing vendors need extra scrutiny, not less.`,
    regulationRefs: [R.sox404, R.acfeBilling],
    fraudType: "Vendor escalation",
  });

  /* ------------------------ Compliance Agent ------------------------ */
  const complianceFindings: AgentFinding[] = [];
  complianceFindings.push({
    id: "F-CMP-001",
    agentId: "compliance_agent",
    title: "Document-destruction request ahead of audit week",
    severity: "critical",
    confidence: 0.96,
    evidenceRefs: ["DOC-004"],
    detail: `AP Director email instructs a clerk to "delete the earlier email chain about the May Northgate payments" and move records to a personal archive before the 10-K binder is compiled — squarely within SOX §802(a)(2) document-alteration exposure and §802(a)(1) record-retention rules.`,
    plain: `A manager told a clerk to delete emails about the suspicious payments before the audit. Destroying records to hide problems from auditors is itself a crime, separate from whatever the payments were.`,
    regulationRefs: [R.sox802, R.sox906],
    fraudType: "Records destruction",
  });
  complianceFindings.push({
    id: "F-CMP-002",
    agentId: "compliance_agent",
    title: "ICFR deficiency: vendor-master and duplicate-payment controls failed",
    severity: "high",
    confidence: 0.84,
    evidenceRefs: ["TX-1036", "TX-1037", "TX-1039"],
    detail: `Three-way match and vendor dedupe controls allowed duplicate payments to clear (TX-1036/1037/1039) and deficiencies aggregate to a significant-deficiency-level finding for SOX §404 purposes.`,
    plain: `The company's own safety checks (catching double payments, checking vendors are who they say) did not work. Auditors will treat this as a broken internal-control system that must be reported.`,
    regulationRefs: [R.sox404],
    fraudType: "Internal control deficiency",
  });
  // related-party screening failure corroborates the Disclosure Agent's finding
  const rpAnom = graph.anomalies.find((a) => a.kind === "related_party");
  if (rpAnom) {
    complianceFindings.push({
      id: "F-CMP-003",
      agentId: "compliance_agent",
      title: "Related-party screening not performed at vendor onboarding",
      severity: "high",
      confidence: 0.82,
      evidenceRefs: [rpAnom.id, "DOC-007"],
      detail: `SOX §404 control CC-7.2 (officer-interest vendor screening) did not operate: Northgate onboarded without a completed questionnaire, and the household link surfaced only via registry cross-match (GA-RP-001).`,
      plain: `The company skipped the check that asks 'is this vendor connected to our own staff?' before onboarding. That missing check is exactly how hidden relationships slip into the books.`,
      regulationRefs: [R.sox404, R.gaap850],
      fraudType: "Internal control deficiency — screening",
    });
  }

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
      : 0.5,
    findings,
    coverage,
  });

  return [
    mk("invoice_agent", "Invoice Agent", "ReceiptText", "Accounts Payable documents", "emerald", "Invoice-level patterns: duplicates, splitting, round amounts, missing POs, fictitious vendors", invoiceFindings),
    mk("payment_agent", "Payment Agent", "Landmark", "Disbursements & banking", "amber", "Payment execution: duplicates, timing anomalies, BEC redirection, bank-account changes", paymentFindings),
    mk("revenue_agent", "Revenue Agent", "TrendingUp", "Revenue & cut-off", "rose", "Revenue recognition: cut-off, bill-and-hold, divergence from margin support", revenueFindings),
    mk("disclosure_agent", "Disclosure Agent", "FileSearch", "Reporting & contracts", "teal", "Disclosure completeness: related parties, vague terms, missing notes", disclosureFindings),
    mk("vendor_agent", "Vendor Agent", "Network", "Vendor master & network", "violet", "Vendor network: shell rings, shared accounts, related parties, escalation", vendorFindings),
    mk("compliance_agent", "Compliance Agent", "ShieldCheck", "Regulatory adherence", "orange", "Regulatory adherence: SOX/SEC/GAAP checks, records retention, ICFR", complianceFindings),
  ];
}
