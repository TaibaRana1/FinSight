/**
 * Role-based access control matrix — browser-safe (no Node crypto).
 *
 * Roles are simulated for the FYP demo: the UI lets you pick admin/analyst/auditor.
 * Server routes should call can(claimedRole, permissionId) — that checks the matrix
 * against the claimed string, not an authenticated identity.
 */

import type { Permission, Role } from "../types";

export const PERMISSIONS: Permission[] = [
  {
    id: "run_analysis",
    label: "Run full analysis",
    roles: ["admin", "analyst"],
    note: "Simulated: auditor claim is rejected by /api/analyze (403).",
  },
  {
    id: "view_risk_score",
    label: "View overall risk score",
    roles: ["admin", "analyst", "auditor"],
    note: "Demo UI gate — not an authenticated session claim.",
  },
  {
    id: "view_alerts",
    label: "View categorized alerts & evidence",
    roles: ["admin", "analyst", "auditor"],
    note: "Demo UI gate — evidence still comes from the analysis result payload.",
  },
  {
    id: "view_penalties",
    label: "View regulatory penalty exposure",
    roles: ["admin", "auditor"],
    note: "UI hides penalty figures for the simulated analyst role.",
  },
  {
    id: "view_ledger",
    label: "View raw payment ledger",
    roles: ["admin", "analyst"],
    note: "UI hides raw ledger for the simulated auditor role.",
  },
  {
    id: "manage_ledger_uploads",
    label: "Persist / delete company ledger uploads",
    roles: ["admin", "analyst"],
    note: "Persisted ledger APIs still require the company API token — UI role alone cannot cross tenants.",
  },
  {
    id: "view_audit_trail",
    label: "View in-memory audit trail",
    roles: ["admin", "auditor"],
    note: "Simulated: /api/audit GET returns the trail only for admin/auditor claims.",
  },
  {
    id: "view_analysis_history",
    label: "View Smart Audit analysis history",
    roles: ["admin", "analyst", "auditor"],
    note: "Simulated: /api/analysis-history checks the claimed role — not authenticated identity.",
  },
  {
    id: "manage_roles",
    label: "Manage roles & encryption keys",
    roles: ["admin"],
    note: "Demonstration label only — there is no real key-management console.",
  },
];

export function permissionsFor(role: Role): Permission[] {
  return PERMISSIONS.filter((p) => p.roles.includes(role));
}

export function can(role: Role, permissionId: string): boolean {
  const p = PERMISSIONS.find((x) => x.id === permissionId);
  return !!p && p.roles.includes(role);
}

export function isRole(value: unknown): value is Role {
  return value === "admin" || value === "analyst" || value === "auditor";
}
