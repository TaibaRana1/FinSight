/**
 * Regulatory Compliance Integration — real-time checks against SOX, SEC and GAAP
 * rule sets with violation penalties. Checks are driven by the evidence surfaced
 * by the dual pipelines (structured anomalies, graph anomalies, LLM cues, ratios).
 *
 * evidenceRefs are taken only from matching agent findings — never planted DOC-*
 * literals — so ledger runs without documents cannot cite demo document IDs.
 */

import type {
  AgentFinding,
  ComplianceCheck,
  ComplianceResult,
  ReportType,
} from "../types";

/** Unique evidence refs from findings that match `test` (empty when none). */
function evidenceFromFindings(
  findings: AgentFinding[],
  test: (f: AgentFinding) => boolean
): string[] {
  const refs = findings.filter(test).flatMap((f) => f.evidenceRefs ?? []);
  return [...new Set(refs)];
}

export function runCompliance(
  findings: AgentFinding[],
  reportType: ReportType
): ComplianceResult {
  const has = (test: (f: AgentFinding) => boolean) => findings.some(test);
  const checks: ComplianceCheck[] = [];

  /* ----------------------------- SOX ----------------------------- */

  const purgePred = (f: AgentFinding) => f.fraudType === "Records destruction";
  const purge = has(purgePred);
  const purgeRefs = evidenceFromFindings(findings, purgePred);
  checks.push({
    id: "CMP-SOX-802",
    body: "SOX",
    rule: "SOX §802(a)",
    title: "Records retention & destruction",
    status: purge ? "violation" : "pass",
    detail: purge
      ? `Internal request to delete payment-related email chains ahead of audit week${purgeRefs.length ? ` (${purgeRefs.join(", ")})` : ""} implicates §802(a)(1) retention rules and §802(a)(2) alteration/destruction exposure.`
      : "No records-destruction indicators detected in monitored communications.",
    plain: purge
      ? "Someone asked staff to delete audit-relevant emails. Keeping honest records during an audit is a legal duty — deleting them is a federal crime."
      : "Records that auditors need are being kept as the law requires.",
    penaltyNote: purge
      ? "Criminal: up to 20 years imprisonment (18 U.S.C. §1519 as amended by SOX §802)."
      : "—",
    weight: purge ? 1.0 : 0,
    evidenceRefs: purge ? purgeRefs : [],
  });

  const controlFailures = findings.filter((f) =>
    ["Billing scheme — duplicate payment", "Shell company — common ownership", "Control override — timing", "Vendor escalation"].includes(f.fraudType)
  );
  checks.push({
    id: "CMP-SOX-404",
    body: "SOX",
    rule: "SOX §404(a)-(b)",
    title: "Internal controls over financial reporting (ICFR)",
    status: controlFailures.length >= 3 ? "violation" : controlFailures.length ? "warning" : "pass",
    detail: `${controlFailures.length} control failures surfaced: ${controlFailures.map((f) => f.fraudType).join(", ") || "none"}. Duplicate-payment prevention, vendor-master dedupe and payment-timing controls did not operate.`,
    plain: controlFailures.length
      ? "Basic money controls failed more than once — double payments went out, a fake-looking vendor got onboarded, and approvals happened in the dark. Auditors must now report these internal-control weaknesses publicly."
      : "Internal controls over payments and vendors operated as designed.",
    penaltyNote:
      controlFailures.length >= 3
        ? "Material weakness disclosure in Form 10-K (Item 9A); auditor attestation required; SEC enforcement exposure under Exchange Act §13(b)(2)-(5)."
        : controlFailures.length
          ? "Significant deficiency — remediation plan required before next 10-Q/10-K."
          : "—",
    weight: controlFailures.length >= 3 ? 0.85 : controlFailures.length ? 0.45 : 0,
    evidenceRefs: controlFailures.length
      ? [...new Set(controlFailures.flatMap((f) => f.evidenceRefs ?? []))]
      : [],
  });

  const rpPred = (f: AgentFinding) => f.fraudType === "Omitted disclosure — related party";
  const billHoldPred = (f: AgentFinding) => f.fraudType === "Improper revenue recognition — timing";
  const certifications = !has(rpPred) && !has(billHoldPred);
  const sox302Refs = evidenceFromFindings(
    findings,
    (f) => rpPred(f) || billHoldPred(f)
  );
  checks.push({
    id: "CMP-SOX-302",
    body: "SOX",
    rule: "SOX §302 / §906",
    title: "Officer certification accuracy",
    status: certifications ? "pass" : "violation",
    detail: certifications
      ? "No evidence contradicts the accuracy of officer certifications over the reviewed reporting period."
      : "Bill-and-hold revenue booked pre-approval plus an undisclosed related-party relationship would render §302 certifications materially misleading for the affected period.",
    plain: certifications
      ? "The CEO/CFO statements that the books are honest can stand as filed."
      : "The CEO/CFO legally swear each report is honest. With revenue counted too early and a hidden vendor relationship, those signatures would be false — personal fines and prison exposure follow.",
    penaltyNote: certifications
      ? "—"
      : "§906: knowing violation — up to $1,000,000 fine / 10 years; willful — up to $5,000,000 / 20 years.",
    weight: certifications ? 0 : 0.95,
    evidenceRefs: certifications ? [] : sox302Refs,
  });

  /* ----------------------------- SEC ----------------------------- */

  const billHold = has(billHoldPred);
  const billHoldRefs = evidenceFromFindings(findings, billHoldPred);
  checks.push({
    id: "CMP-SEC-SAB101",
    body: "SEC",
    rule: "SEC SAB 101 / SAB 104",
    title: "Revenue recognition guidance",
    status: billHold ? "violation" : "pass",
    detail: billHold
      ? "December shipment recognised as revenue while goods remained in seller's warehouse and the customer's written bill-and-hold approval was outstanding — fails SAB 101 (persuasive evidence of a fixed arrangement) and ASC 606-10-55-83 control-transfer criteria."
      : "Revenue sampled in the period meets recognition criteria (control transfer, fixed arrangement, collectibility).",
    plain: billHold
      ? "Revenue rules say you can only count a sale when the customer truly has the goods and a firm deal exists. Booking a warehouse-held shipment early breaks that rule."
      : "Revenue is being counted only when it is truly earned.",
    penaltyNote: billHold
      ? "SEC enforcement (Rule 10b-5 / §13(a)); Form 10-K/A restatement risk; Section 13(b)(2)(A) cease-and-desist exposure."
      : "—",
    weight: billHold ? 0.9 : 0,
    evidenceRefs: billHold ? billHoldRefs : [],
  });

  const rp = has(rpPred);
  const rpRefs = evidenceFromFindings(findings, rpPred);
  checks.push({
    id: "CMP-SEC-SK403",
    body: "SEC",
    rule: "SEC Reg S-K Item 404",
    title: "Related-person transactions disclosure",
    status: rp ? "violation" : "pass",
    detail: rp
      ? "AP Director's household link to Northgate Consulting meets the related-person test; no Item 404(a) disclosure or audit-committee review of the >$120,000 aggregate appears in the draft."
      : "Related-person transaction disclosures are complete for the period reviewed.",
    plain: rp
      ? "Deals between the company and insiders' friends/family must be written up publicly in SEC filings. This one was left out."
      : "Insider-linked deals are properly written up in the filings.",
    penaltyNote: rp
      ? "Deficient disclosure in Form 10-K; SEC comment-letter and enforcement exposure under Exchange Act §13(a)(2)."
      : "—",
    weight: rp ? 0.7 : 0,
    evidenceRefs: rp ? rpRefs : [],
  });

  const becPred = (f: AgentFinding) => f.fraudType === "Business Email Compromise (BEC)";
  const bec = has(becPred);
  const becRefs = evidenceFromFindings(findings, becPred);
  checks.push({
    id: "CMP-FINCEN-SAR",
    body: "FINCEN",
    rule: "FinCEN 31 CFR 1020.320",
    title: "Suspicious activity monitoring (BEC)",
    status: bec ? "warning" : "pass",
    detail: bec
      ? "Vendor-payment redirection attempt with lookalike domain detected; if executed, aggregate wire exposure would support a SAR filing within 30 calendar days."
      : "No suspicious payment-redirection activity detected.",
    plain: bec
      ? "Bank-fraud watchdogs (FinCEN) expect a Suspicious Activity Report when scammers try to redirect payments. The attempt was caught before money moved — filing would be precautionary."
      : "Nothing suspicious for anti-money-laundering reporting.",
    penaltyNote: bec ? "SAR filing obligation if executed; failure to file — civil money penalties up to 2× the transaction value." : "—",
    weight: bec ? 0.4 : 0,
    evidenceRefs: bec ? becRefs : [],
  });

  /* ----------------------------- GAAP ----------------------------- */

  checks.push({
    id: "CMP-GAAP-606",
    body: "GAAP",
    rule: "GAAP ASC 606-10",
    title: "Revenue from contracts with customers",
    status: billHold ? "violation" : "pass",
    detail: billHold
      ? "Five-step model not satisfied at period end: performance obligation not transferred (goods in seller warehouse; §55-83 bill-and-hold criteria unmet)."
      : "Sampled revenue complies with the ASC 606 five-step model.",
    plain: billHold
      ? "The accounting rulebook (ASC 606) says revenue is booked when the customer controls the goods — not while they sit in your warehouse."
      : "Revenue accounting follows the ASC 606 rulebook.",
    penaltyNote: billHold ? "Restatement of affected period; Reg S-X compliance review; auditor 10-K opinion re-issuance." : "—",
    weight: billHold ? 0.85 : 0,
    evidenceRefs: billHold ? billHoldRefs : [],
  });

  checks.push({
    id: "CMP-GAAP-850",
    body: "GAAP",
    rule: "GAAP ASC 850-10-50",
    title: "Related-party disclosures",
    status: rp ? "violation" : "pass",
    detail: rp
      ? "Material related-party relationship (officer household ↔ vendor) omitted from Note 11 draft; vendor questionnaire absent."
      : "Related-party relationships and transactions are disclosed per ASC 850-10-50.",
    plain: rp
      ? "The accounting rulebook (ASC 850) requires companies to publicly list any insider links to suppliers. The link here was omitted."
      : "Insider links to suppliers are disclosed as ASC 850 requires.",
    penaltyNote: rp ? "Financial-statement deficiency; potential non-reliance (Item 4.02 8-K) determination." : "—",
    weight: rp ? 0.6 : 0,
    evidenceRefs: rp ? rpRefs : [],
  });

  /* -------- report-type adaptivity (Smart Audit Mode input) -------- */
  if (reportType === "INVOICE_BATCH") {
    for (const c of checks) {
      if (["CMP-SOX-302", "CMP-SEC-SK403", "CMP-GAAP-850"].includes(c.id)) {
        c.status = "not_applicable";
        c.detail = "Officer-certification / disclosure checks apply to periodic SEC filings, not transaction-batch monitoring runs.";
        c.plain = "This check belongs to company filings, so it is switched off for batch mode.";
        c.weight = 0;
        c.penaltyNote = "—";
        c.evidenceRefs = [];
      }
    }
  }

  const applicable = checks.filter((c) => c.status !== "not_applicable");
  const violationWeight = applicable.reduce((s, c) => s + c.weight, 0);
  const healthScore = Math.round(100 * Math.max(0, 1 - Math.min(violationWeight, 1)));
  const violationCount = applicable.filter((c) => c.status === "violation").length;
  const warningCount = applicable.filter((c) => c.status === "warning").length;
  const passCount = applicable.filter((c) => c.status === "pass").length;

  const penalties = applicable.filter((c) => c.status === "violation").map((c) => c.penaltyNote);

  return {
    checks,
    passCount,
    violationCount,
    warningCount,
    healthScore,
    totalPenaltyExposure:
      penalties.length > 0
        ? "Civil (SEC): restatement + enforcement under Rule 10b-5 & §13(a); Criminal (SOX §906/§802): individual fines up to $5,000,000 and/or 20 years imprisonment."
        : "No material penalty exposure identified.",
  };
}
