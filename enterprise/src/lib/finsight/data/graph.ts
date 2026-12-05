/**
 * Entity-relationship graph for the unstructured pipeline.
 * Nodes: company, employees, vendors, bank accounts.
 * Planted patterns: circular payment flow (shell-vendor ring), shared bank account
 * across "unrelated" vendors, undisclosed employee-vendor relationship.
 */

import type { GraphNode, GraphEdge } from "../types";

export const GRAPH_NODES: GraphNode[] = [
  { id: "SYS", label: "Systems Limited", type: "company", detail: "Customer entity — payer of all disbursements" },

  { id: "EMP-KLEIN", label: "E. Klein (AP Director)", type: "employee", detail: "Approves Finance payments; sole approver on Northgate" },
  { id: "EMP-MANNING", label: "J. Manning (AP Clerk)", type: "employee", detail: "Approves Marketing / Procurement payments" },
  { id: "EMP-OSEI", label: "R. Osei (Procurement)", type: "employee", detail: "Secondary approver, IT category" },
  { id: "EMP-CHEN", label: "L. Chen (Controller)", type: "employee", detail: "Approves Facilities; owns Q4 revenue cut-off" },

  { id: "V-2078", label: "Meridian Office Supply", type: "vendor", detail: "Onboarded 2019; 5 threshold-level payments Sep–Oct 2025" },
  { id: "V-3112", label: "Northgate Consulting LLC", type: "vendor", detail: "Onboarded Apr 2025; consulting; rapid amount escalation" },
  { id: "V-3045", label: "Apex Facilities Co.", type: "vendor", detail: "Facilities vendor since 2021" },
  { id: "V-2210", label: "Brightline IT Support", type: "vendor", detail: "IT vendor; clean 3-way match history" },
  { id: "V-1899", label: "Cobalt Print Services", type: "vendor", detail: "Printing vendor since 2020" },

  { id: "ACC-7781", label: "First Metro •••7781", type: "account", detail: "Bank account of record for BOTH Meridian and Northgate" },
  { id: "ACC-5520", label: "Union Bank •••5520", type: "account", detail: "Apex Facilities operating account" },
  { id: "ACC-9930", label: "Harbor Bank •••9930", type: "account", detail: "Brightline IT operating account" },
  { id: "ACC-3121", label: "City Bank •••3121", type: "account", detail: "Cobalt Print operating account" },
];

export const GRAPH_EDGES: GraphEdge[] = [
  // payments SYS -> vendor accounts
  { id: "E-P1", source: "SYS", target: "V-2078", kind: "payment", weight: 7, detail: "7 payments FY2025 (5 just under $10,000)" },
  { id: "E-P2", source: "SYS", target: "V-3112", kind: "payment", weight: 8, detail: "8 payments FY2025 incl. $48,750 outlier" },
  { id: "E-P3", source: "SYS", target: "V-3045", kind: "payment", weight: 12, detail: "12 payments FY2025 incl. 1 duplicate pair" },
  { id: "E-P4", source: "SYS", target: "V-2210", kind: "payment", weight: 10, detail: "10 payments FY2025, all 3-way matched" },
  { id: "E-P5", source: "SYS", target: "V-1899", kind: "payment", weight: 11, detail: "11 payments FY2025, routine" },

  // bank accounts of vendors
  { id: "E-A1", source: "V-2078", target: "ACC-7781", kind: "payment", weight: 1, detail: "Vendor bank account of record" },
  { id: "E-A2", source: "V-3112", target: "ACC-7781", kind: "payment", weight: 1, detail: "Vendor bank account of record" },
  { id: "E-A3", source: "V-3045", target: "ACC-5520", kind: "payment", weight: 1, detail: "Vendor bank account of record" },
  { id: "E-A4", source: "V-2210", target: "ACC-9930", kind: "payment", weight: 1, detail: "Vendor bank account of record" },
  { id: "E-A5", source: "V-1899", target: "ACC-3121", kind: "payment", weight: 1, detail: "Vendor bank account of record" },

  // approvals (employee -> vendor)
  { id: "E-AP1", source: "EMP-KLEIN", target: "V-3112", kind: "approval", weight: 8, detail: "Sole approver for every Northgate payment" },
  { id: "E-AP2", source: "EMP-MANNING", target: "V-2078", kind: "approval", weight: 7, detail: "Sole approver for all five Meridian splits" },
  { id: "E-AP3", source: "EMP-MANNING", target: "V-1899", kind: "approval", weight: 11, detail: "Routine printing approvals" },
  { id: "E-AP4", source: "EMP-OSEI", target: "V-2210", kind: "approval", weight: 5, detail: "IT approvals (secondary)" },
  { id: "E-AP5", source: "EMP-CHEN", target: "V-3045", kind: "approval", weight: 12, detail: "Facilities approvals" },

  // planted: shared bank account between "unrelated" vendors
  { id: "E-S1", source: "V-2078", target: "V-3112", kind: "shared_account", detail: "Both deposit into ACC-7781 — commonly-controlled entity indicator" },

  // planted: undisclosed related party (employee spouse at vendor)
  { id: "E-R1", source: "EMP-KLEIN", target: "V-3112", kind: "related_party", detail: "AP Director's spouse is listed as Northgate's managing member (vendor registry)" },

  // planted: circular payment flow between vendors (money returns to origin)
  { id: "E-C1", source: "V-2078", target: "V-3045", kind: "payment", weight: 1, detail: "Meridian paid Apex for 'subcontracted fulfillment'" },
  { id: "E-C2", source: "V-3045", target: "V-3112", kind: "payment", weight: 1, detail: "Apex paid Northgate for 'referral services'" },
  { id: "E-C3", source: "V-3112", target: "V-2078", kind: "payment", weight: 1, detail: "Northgate paid Meridian for 'supply sourcing'" },
];

/** Shared-bank-account pairs (also derivable from edges, precomputed for clarity). */
export const SHARED_ACCOUNTS: { account: string; vendors: string[] }[] = [
  { account: "ACC-7781", vendors: ["V-2078", "V-3112"] },
];
