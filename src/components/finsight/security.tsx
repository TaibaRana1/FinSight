"use client";

/**
 * Security tab — honest FYP demonstration of:
 * - AES-256-GCM demo cipher (env or process-ephemeral key; not persisted docs)
 * - Simulated RBAC (UI-selected role claims)
 * - In-memory SHA-256 audit hash chain (process-local)
 */

import { useEffect, useState } from "react";
import {
  CheckCircle2,
  Fingerprint,
  KeyRound,
  Link2,
  Lock,
  ShieldCheck,
  UserCheck,
  AlertTriangle,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { AuditEvent, EncryptionRecord, Permission, Role, SecurityResult } from "@/lib/finsight/types";
import { PlainBox, SectionTitle, StatusChip, Term } from "./shared";

interface SecurityData extends SecurityResult {
  encryptionSelfTest: boolean;
  auditTrail: AuditEvent[];
  auditTrailDenied?: boolean;
  roleModel?: string;
  encryptionStatus?: {
    mode: string;
    fingerprint: string | null;
    message: string;
  };
}

const ROLE_ORDER: Role[] = ["admin", "analyst", "auditor"];

export function SecurityTab({ role, permissions }: { role: Role; permissions: Permission[] }) {
  const [data, setData] = useState<SecurityData | null>(null);
  const [verifying, setVerifying] = useState(false);

  const load = async () => {
    setVerifying(true);
    try {
      const res = await fetch(`/api/audit?role=${role}`, { cache: "no-store" });
      const json = await res.json();
      setData(json);
    } finally {
      setVerifying(false);
    }
  };

  useEffect(() => {
    void load();
  }, [role]);

  const encMode = data?.encryptionMeta?.mode ?? data?.encryptionStatus?.mode;
  const chainStorage = data?.auditChain.storage ?? "in_memory_process";

  return (
    <div className="space-y-6">
      <Card className="fs-pop border-amber-500/30 bg-amber-500/[0.04]">
        <CardContent className="flex items-start gap-3 py-4">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-amber-500/12 text-amber-400">
            <AlertTriangle className="h-5 w-5" />
          </span>
          <div>
            <p className="text-sm font-bold">FYP security demonstration — not a production security platform</p>
            <p className="mt-1 text-[13px] leading-relaxed text-foreground/85">
              {data?.controlsNote ?? "Loading…"}
            </p>
            {data && (
              <div className="mt-2 flex flex-wrap gap-2">
                <StatusChip tone={data.encryptionSelfTest ? "ok" : "alert"}>
                  <CheckCircle2 className="h-3 w-3" /> Demo AES-256-GCM self-test{" "}
                  {data.encryptionSelfTest ? "passed" : "FAILED / unavailable"}
                </StatusChip>
                <StatusChip tone={data.auditChain.chainValid ? "ok" : "alert"}>
                  <Link2 className="h-3 w-3" /> In-memory chain{" "}
                  {data.auditChain.chainValid ? "valid" : "BROKEN"} · {data.auditChain.length} events
                </StatusChip>
                <StatusChip tone="muted">
                  <KeyRound className="h-3 w-3" /> Role model: simulated (UI-selected)
                </StatusChip>
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-4 xl:grid-cols-2">
        <div>
          <SectionTitle
            title="Demo document encryption"
            sub="AES-256-GCM sample over planted demo docs — ciphertext is not written to disk from this tab"
          />
          <PlainBox tone="amber" className="mb-3">
            {data?.encryptionMeta?.message ??
              data?.encryptionStatus?.message ??
              "Server resolves FINSIGHT_DEMO_ENCRYPTION_KEY or a process-ephemeral key."}{" "}
            Persisted ledger uploads use a separate <Term label="LEDGER_ENCRYPTION_KEY" plain="Environment secret used by the ledger persistence layer to seal uploaded transaction payloads at rest." />.
          </PlainBox>
          <Card className="fs-pop overflow-hidden">
            <CardContent className="p-0">
              <ScrollArea className="max-h-[320px]">
                <Table>
                  <TableHeader>
                    <TableRow className="hover:bg-transparent">
                      <TableHead>Doc</TableHead>
                      <TableHead>Key fingerprint</TableHead>
                      <TableHead>Ciphertext preview (Base64)</TableHead>
                      <TableHead className="text-right">Bytes</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {(data?.encryption ?? []).map((e: EncryptionRecord) => (
                      <TableRow key={e.docId}>
                        <TableCell className="font-mono text-xs font-semibold">{e.docId}</TableCell>
                        <TableCell className="font-mono text-[11px] text-teal-300">
                          {e.keyFingerprint}
                        </TableCell>
                        <TableCell className="font-mono text-[10px] text-muted-foreground">
                          {e.ciphertextPreview}…
                        </TableCell>
                        <TableCell className="text-right font-mono text-xs">
                          {e.encryptedBytes}
                        </TableCell>
                      </TableRow>
                    ))}
                    {data && data.encryption.length === 0 && (
                      <TableRow>
                        <TableCell colSpan={4} className="py-6 text-center text-sm text-muted-foreground">
                          Encryption unavailable — configure a valid {`FINSIGHT_DEMO_ENCRYPTION_KEY`}{" "}
                          (min 16 chars) or clear an invalid short key.
                        </TableCell>
                      </TableRow>
                    )}
                  </TableBody>
                </Table>
              </ScrollArea>
            </CardContent>
          </Card>
          {data && (
            <p className="mt-2 text-[11px] text-muted-foreground">
              Mode: <span className="font-mono">{encMode ?? "—"}</span>
              {data.encryption[0]
                ? ` · ${data.encryption[0].algorithm} · IV 96-bit · persistsDocuments=${String(data.encryptionMeta?.persistsDocuments ?? false)}`
                : null}
            </p>
          )}
        </div>

        <div>
          <SectionTitle
            title="Simulated role-based access"
            sub={`Active simulated role: ${role.toUpperCase()} — not authenticated identity`}
          />
          <PlainBox tone="amber" className="mb-3">
            Anyone using the UI can pick a role. APIs enforce permissions against the{" "}
            <b>claimed</b> role string in the request (for example auditor cannot call analyze). This
            demonstrates an access matrix — it is not login or SSO.
          </PlainBox>
          <Card className="fs-pop overflow-hidden">
            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow className="hover:bg-transparent">
                    <TableHead>Permission</TableHead>
                    {ROLE_ORDER.map((r) => (
                      <TableHead key={r} className="text-center capitalize">
                        {r}
                        {r === role && (
                          <span className="ml-1 rounded bg-primary/15 px-1 text-[9px] font-bold text-primary">
                            YOU
                          </span>
                        )}
                      </TableHead>
                    ))}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {(data?.rbac.permissions?.length
                    ? data.rbac.permissions
                    : permissions
                  ).map((p) => (
                    <TableRow key={p.id}>
                      <TableCell>
                        <p className="text-[13px] font-medium">{p.label}</p>
                        <p className="text-[11px] text-muted-foreground">{p.note}</p>
                      </TableCell>
                      {ROLE_ORDER.map((r) => (
                        <TableCell key={r} className="text-center">
                          {p.roles.includes(r) ? (
                            <UserCheck className="mx-auto h-4 w-4 text-emerald-400" />
                          ) : (
                            <Lock className="mx-auto h-4 w-4 text-slate-500" />
                          )}
                        </TableCell>
                      ))}
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </div>
      </div>

      <div>
        <SectionTitle
          title="In-memory audit hash chain"
          sub="SHA-256 linked events in this Node process — resets on server restart"
          right={
            <Button size="sm" variant="outline" onClick={() => void load()} disabled={verifying} className="gap-1.5">
              <Fingerprint className="h-3.5 w-3.5" /> {verifying ? "Verifying…" : "Re-verify chain"}
            </Button>
          }
        />
        <PlainBox tone="amber" className="mb-3">
          Storage: <span className="font-mono">{chainStorage}</span>.{" "}
          {data?.auditChain.note ??
            "Altering an in-memory entry without fixing hashes breaks verification. This does not stop an attacker who can rewrite process memory or both records and hashes."}
        </PlainBox>
        {data?.auditTrailDenied && (
          <PlainBox tone="amber" className="mb-3">
            Simulated role <b>{role}</b> cannot view the audit trail (permission{" "}
            <span className="font-mono">view_audit_trail</span>). Switch to admin or auditor to inspect
            events.
          </PlainBox>
        )}
        <Card className="fs-pop overflow-hidden">
          <CardContent className="p-0">
            <ScrollArea className="max-h-[340px]">
              <Table>
                <TableHeader>
                  <TableRow className="hover:bg-transparent">
                    <TableHead className="w-[86px]">Event</TableHead>
                    <TableHead>Timestamp</TableHead>
                    <TableHead>Actor</TableHead>
                    <TableHead>Action</TableHead>
                    <TableHead>Target</TableHead>
                    <TableHead className="w-[180px]">Seal (hash)</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {(data?.auditTrail ?? []).map((e) => (
                    <TableRow key={e.id}>
                      <TableCell className="font-mono text-xs text-muted-foreground">{e.id}</TableCell>
                      <TableCell className="font-mono text-[11px]">
                        {new Date(e.ts).toLocaleTimeString()}
                      </TableCell>
                      <TableCell className="text-[12px]">
                        {e.actor}{" "}
                        <Badge variant="outline" className="ml-1 text-[9px] uppercase">
                          {e.role}
                        </Badge>
                      </TableCell>
                      <TableCell className="font-mono text-[11px] font-semibold text-primary">
                        {e.action}
                      </TableCell>
                      <TableCell className="font-mono text-[11px] text-muted-foreground">
                        {e.target}
                      </TableCell>
                      <TableCell className="font-mono text-[10px] text-teal-300">
                        {e.hash.slice(0, 18)}…
                      </TableCell>
                    </TableRow>
                  ))}
                  {!data?.auditTrailDenied && !data?.auditTrail.length && (
                    <TableRow>
                      <TableCell colSpan={6} className="py-6 text-center text-sm text-muted-foreground">
                        No events yet — run an analysis to populate the in-memory trail.
                      </TableCell>
                    </TableRow>
                  )}
                </TableBody>
              </Table>
            </ScrollArea>
          </CardContent>
        </Card>
        {data && (
          <p className="mt-2 font-mono text-[11px] text-muted-foreground">
            chain head: {data.auditChain.headHash.slice(0, 34)}… · verified at{" "}
            {new Date(data.auditChain.verifiedAt).toLocaleTimeString()} ·{" "}
            {data.auditChain.chainValid ? "INTEGRITY OK (in-memory)" : "TAMPER / BREAK DETECTED"}
          </p>
        )}
        {data && (
          <PlainBox tone="teal" className="mt-3">
            <Term
              label="Hash chain"
              plain="Each audit record includes the fingerprint of the previous record. Change one in-memory row without updating seals and verification fails."
            />{" "}
            Useful for a viva demo of integrity checking — not a claim of durable, attacker-resistant logging.
          </PlainBox>
        )}
      </div>
    </div>
  );
}
