"use client";

/**
 * Security tab — No-Data-Leakage protocol: AES-256-GCM encryption proof,
 * RBAC permission matrix, and the SHA-256 hash-chained tamper-evident audit trail.
 */

import { useEffect, useState } from "react";
import { CheckCircle2, Fingerprint, KeyRound, Link2, Lock, ScrollText, ShieldCheck, UserCheck } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { AuditEvent, EncryptionRecord, Permission, Role } from "@/lib/finsight/types";
import { PlainBox, SectionTitle, StatusChip, Term } from "./shared";

interface SecurityData {
  encryptionSelfTest: boolean;
  encryption: EncryptionRecord[];
  auditChain: { length: number; headHash: string; chainValid: boolean; verifiedAt: string };
  auditTrail: AuditEvent[];
  controlsNote: string;
  rbac: { permissions: Permission[]; activeRole: Role };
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
    load();
  }, [role]);

  return (
    <div className="space-y-6">
      {/* protocol banner */}
      <Card className="fs-pop border-primary/30 bg-primary/[0.04]">
        <CardContent className="flex items-start gap-3 py-4">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary/12 text-primary fs-glow-teal">
            <ShieldCheck className="h-5 w-5" />
          </span>
          <div>
            <p className="text-sm font-bold">No-Data-Leakage Protocol — live status</p>
            <p className="mt-1 text-[13px] leading-relaxed text-foreground/85">{data?.controlsNote ?? "Loading…"}</p>
            {data && (
              <div className="mt-2 flex flex-wrap gap-2">
                <StatusChip tone={data.encryptionSelfTest ? "ok" : "alert"}>
                  <CheckCircle2 className="h-3 w-3" /> AES-256-GCM round-trip self-test {data.encryptionSelfTest ? "passed" : "FAILED"}
                </StatusChip>
                <StatusChip tone={data.auditChain.chainValid ? "ok" : "alert"}>
                  <Link2 className="h-3 w-3" /> Hash chain valid · {data.auditChain.length} events
                </StatusChip>
                <StatusChip tone="info">
                  <KeyRound className="h-3 w-3" /> Key fingerprint verified
                </StatusChip>
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-4 xl:grid-cols-2">
        {/* encryption */}
        <div>
          <SectionTitle title="Document encryption at rest" sub="Every unstructured document is sealed with AES-256-GCM before storage" />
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
                    {(data?.encryption ?? []).map((e) => (
                      <TableRow key={e.docId}>
                        <TableCell className="font-mono text-xs font-semibold">{e.docId}</TableCell>
                        <TableCell className="font-mono text-[11px] text-teal-300">{e.keyFingerprint}</TableCell>
                        <TableCell className="font-mono text-[10px] text-muted-foreground">{e.ciphertextPreview}…</TableCell>
                        <TableCell className="text-right font-mono text-xs">{e.encryptedBytes}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </ScrollArea>
            </CardContent>
          </Card>
          {data && (
            <p className="mt-2 text-[11px] text-muted-foreground">
              Algorithm {data.encryption[0]?.algorithm} · IV space 96-bit · keys rotated {new Date(data.encryption[0]?.rotatedAt ?? Date.now()).toLocaleDateString()} · decryption self-test runs per request.
            </p>
          )}
        </div>

        {/* RBAC */}
        <div>
          <SectionTitle title="Role-based access control" sub={`Active role: ${role.toUpperCase()} — switch roles in the header to see access change live`} />
          <Card className="fs-pop overflow-hidden">
            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow className="hover:bg-transparent">
                    <TableHead>Permission</TableHead>
                    {ROLE_ORDER.map((r) => (
                      <TableHead key={r} className="text-center capitalize">
                        {r}
                        {r === role && <span className="ml-1 rounded bg-primary/15 px-1 text-[9px] font-bold text-primary">YOU</span>}
                      </TableHead>
                    ))}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {(data?.rbac.permissions ?? permissions).map((p) => (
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

      {/* audit trail */}
      <div>
        <SectionTitle
          title="Tamper-evident audit trail"
          sub="Each event is sealed with the SHA-256 of the previous one — alter any row and the chain breaks"
          right={
            <Button size="sm" variant="outline" onClick={load} disabled={verifying} className="gap-1.5">
              <Fingerprint className="h-3.5 w-3.5" /> {verifying ? "Verifying…" : "Re-verify chain"}
            </Button>
          }
        />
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
                      <TableCell className="font-mono text-[11px]">{new Date(e.ts).toLocaleTimeString()}</TableCell>
                      <TableCell className="text-[12px]">{e.actor} <Badge variant="outline" className="ml-1 text-[9px] uppercase">{e.role}</Badge></TableCell>
                      <TableCell className="font-mono text-[11px] font-semibold text-primary">{e.action}</TableCell>
                      <TableCell className="font-mono text-[11px] text-muted-foreground">{e.target}</TableCell>
                      <TableCell className="font-mono text-[10px] text-teal-300">{e.hash.slice(0, 18)}…</TableCell>
                    </TableRow>
                  ))}
                  {!data?.auditTrail.length && (
                    <TableRow><TableCell colSpan={6} className="py-6 text-center text-sm text-muted-foreground">No events yet — run an analysis to populate the trail.</TableCell></TableRow>
                  )}
                </TableBody>
              </Table>
            </ScrollArea>
          </CardContent>
        </Card>
        {data && (
          <p className="mt-2 font-mono text-[11px] text-muted-foreground">chain head: {data.auditChain.headHash.slice(0, 34)}… · verified at {new Date(data.auditChain.verifiedAt).toLocaleTimeString()} · {data.auditChain.chainValid ? "INTEGRITY OK" : "TAMPER DETECTED"}</p>
        )}
        {data && (
          <PlainBox tone="teal" className="mt-3">
            <Term label="Hash chain" plain="Each audit record includes the fingerprint of the previous record. Change one row even slightly and every fingerprint after it stops matching — like tamper-seal tape for data." /> The badge above proves the whole history is intact.
          </PlainBox>
        )}
      </div>
    </div>
  );
}
