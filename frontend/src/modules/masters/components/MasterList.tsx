"use client";
import { useState } from "react";
import Link from "next/link";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Pencil, Plus } from "lucide-react";
import { ApiError, patch } from "@/lib/api";
import { useAuth } from "@/store/auth.store";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { PageHeader } from "@/components/shared/PageHeader";
import { masterKey, useMasterList } from "../api";
import { MASTERS } from "../config";
import type { MasterKind, MasterRow } from "../types";

export function MasterList({ kind }: { kind: MasterKind }) {
  const cfg = MASTERS[kind];
  const qc = useQueryClient();
  const canWrite = useAuth((s) => s.can(cfg.writePermission));
  const [showHidden, setShowHidden] = useState(false);
  const list = useMasterList(kind, "all");
  const rows = (list.data ?? []).filter((r) => showHidden || r.is_active);

  const toggle = useMutation({
    mutationFn: (r: MasterRow) => patch(`/masters/${kind}/${r.id}/`, { is_active: !r.is_active }),
    onSuccess: () => qc.invalidateQueries({ queryKey: masterKey(kind) }),
    onError: (e) => toast.error(e instanceof ApiError ? e.message : "Could not change."),
  });

  return (
    <>
      <PageHeader title={cfg.title} description={cfg.description}>
        {canWrite && <Button asChild><Link href={`/admin/${cfg.route}/add`}><Plus className="mr-2 h-4 w-4" />Add {cfg.singular}</Link></Button>}
      </PageHeader>
      <div className="mb-4 flex items-center gap-2">
        <Switch id="hidden" checked={showHidden} onCheckedChange={setShowHidden} />
        <Label htmlFor="hidden" className="text-sm text-muted-foreground">Show hidden</Label>
      </div>
      <Card><CardContent className="p-0">
        <Table>
          <TableHeader>
            <TableRow>
              {cfg.columns.map((c) => <TableHead key={c.header} className={c.className}>{c.header}</TableHead>)}
              <TableHead className="w-24 text-right">Active</TableHead>
              {canWrite && <TableHead className="w-16" />}
            </TableRow>
          </TableHeader>
          <TableBody>
            {list.isLoading && <TableRow><TableCell colSpan={cfg.columns.length + 2}><Skeleton className="h-6 w-full" /></TableCell></TableRow>}
            {rows.map((r) => (
              <TableRow key={r.id} className={r.is_active ? "" : "opacity-60"}>
                {cfg.columns.map((c) => <TableCell key={c.header} className={c.className}>{c.cell(r)}</TableCell>)}
                <TableCell className="text-right"><Switch checked={r.is_active} disabled={!canWrite} onCheckedChange={() => toggle.mutate(r)} aria-label={`Active: ${cfg.columns[0].cell(r) as string}`} /></TableCell>
                {canWrite && <TableCell><Button asChild variant="ghost" size="icon" aria-label="Edit"><Link href={`/admin/${cfg.route}/edit/${r.id}`}><Pencil className="h-4 w-4" /></Link></Button></TableCell>}
              </TableRow>
            ))}
            {!list.isLoading && rows.length === 0 && <TableRow><TableCell colSpan={cfg.columns.length + 2} className="py-8 text-center text-muted-foreground">Nothing here yet.</TableCell></TableRow>}
          </TableBody>
        </Table>
      </CardContent></Card>
    </>
  );
}
