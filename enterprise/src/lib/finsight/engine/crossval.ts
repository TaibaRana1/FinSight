/**
 * Cross-Agent Validation — a high-risk signal only becomes a CONFIRMED alert when
 * at least two independent agents point at the same underlying evidence. Signals
 * corroborated by a single agent are held as "pending review" (manual corroboration),
 * and low/medium findings never escalate at all. This is the false-positive filter.
 */

import type {
  AgentFinding,
  AgentId,
  CrossValidationResult,
  Severity,
  ValidatedAlert,
} from "../types";

const SEV_ORDER: Severity[] = ["critical", "high", "medium", "low", "info"];

export function crossValidate(allFindings: AgentFinding[]): CrossValidationResult {
  const candidates = allFindings.filter(
    (f) => f.severity === "critical" || f.severity === "high"
  );

  /* ---- union-find over candidates that share at least one evidence token ---- */
  const parent = new Map<string, string>();
  const find = (x: string): string => {
    const p = parent.get(x) ?? x;
    if (p === x) return x;
    const root = find(p);
    parent.set(x, root);
    return root;
  };
  const union = (a: string, b: string) => {
    const ra = find(a);
    const rb = find(b);
    if (ra !== rb) parent.set(ra, rb);
  };
  candidates.forEach((f) => parent.set(f.id, f.id));

  const evidenceIndex = new Map<string, AgentFinding[]>();
  for (const f of allFindings) {
    for (const ev of f.evidenceRefs) {
      const list = evidenceIndex.get(ev) ?? [];
      list.push(f);
      evidenceIndex.set(ev, list);
    }
  }

  for (let i = 0; i < candidates.length; i++) {
    for (let j = i + 1; j < candidates.length; j++) {
      const a = new Set(candidates[i].evidenceRefs);
      if (candidates[j].evidenceRefs.some((ev) => a.has(ev))) {
        union(candidates[i].id, candidates[j].id);
      }
    }
  }

  const groups = new Map<string, AgentFinding[]>();
  for (const f of candidates) {
    const root = find(f.id);
    const list = groups.get(root) ?? [];
    list.push(f);
    groups.set(root, list);
  }

  /* ---- build alerts ---- */
  const alerts: ValidatedAlert[] = [];
  for (const group of groups.values()) {
    const sevIdx = Math.min(...group.map((g) => SEV_ORDER.indexOf(g.severity)));
    const severity = SEV_ORDER[sevIdx];
    const primary = group.find((g) => g.severity === severity) ?? group[0];

    const detecting = new Set<AgentId>(group.map((g) => g.agentId));
    const corroborating = new Set<AgentId>();
    for (const g of group) {
      for (const ev of g.evidenceRefs) {
        for (const rel of evidenceIndex.get(ev) ?? []) {
          if (rel.id !== g.id) corroborating.add(rel.agentId);
        }
      }
    }
    const confirmingAgents = [...new Set<AgentId>([...detecting, ...corroborating])];
    const status = confirmingAgents.length >= 2 ? "confirmed" : "pending_review";
    const validatedConfidence = Math.min(
      0.99,
      group.reduce((s, g) => s + g.confidence, 0) / group.length +
        (confirmingAgents.length - 1) * 0.05
    );

    alerts.push({
      alertId: `ALERT-${String(alerts.length + 1).padStart(3, "0")}`,
      title: primary.title,
      severity,
      fraudType: primary.fraudType,
      detectingAgents: [...detecting],
      confirmingAgents,
      status,
      validatedConfidence,
      evidenceRefs: [...new Set(group.flatMap((g) => g.evidenceRefs))],
      plain: primary.plain,
      detail: group.map((g) => `[${g.agentId}] ${g.detail}`).join("\n\n"),
      regulationRefs: [
        ...new Map(group.flatMap((g) => g.regulationRefs).map((r) => [r.code, r])).values(),
      ],
    } as ValidatedAlert & { detail: string });
  }

  alerts.sort(
    (a, b) => SEV_ORDER.indexOf(a.severity) - SEV_ORDER.indexOf(b.severity)
  );
  alerts.forEach((a, i) => {
    a.alertId = `ALERT-${String(i + 1).padStart(3, "0")}`;
  });

  const escalated = candidates.length;
  const suppressed = allFindings.length - escalated;

  return {
    alerts,
    confirmedCount: alerts.filter((a) => a.status === "confirmed").length,
    pendingCount: alerts.filter((a) => a.status === "pending_review").length,
    suppressedCount: suppressed,
    falsePositiveReduction: `${Math.round(
      ((allFindings.length - alerts.filter((a) => a.status === "confirmed").length) /
        Math.max(allFindings.length, 1)) *
        100
    )}%`,
  };
}
