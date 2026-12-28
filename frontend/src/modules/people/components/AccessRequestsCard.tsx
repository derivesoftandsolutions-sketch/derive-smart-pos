"use client";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, post } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAccessRequests } from "../api";

/** New people who asked to join. Nothing here can happen without the owner or an admin choosing: approve as manager or admin, or decline. */
export function AccessRequestsCard() {
  const q = useAccessRequests();
  const qc = useQueryClient();
  const decide = useMutation({
    mutationFn: (v: { id: string; action: "approve" | "decline"; role?: "manager" | "admin" }) => post(`/accounts/access-requests/${v.id}/`, { action: v.action, role: v.role }),
    onSuccess: (_, v) => { toast.success(v.action === "approve" ? "Approved. They can sign in now." : "Request declined."); void qc.invalidateQueries({ queryKey: ["access-requests"] }); void qc.invalidateQueries({ queryKey: ["users"] }); },
    onError: (e) => toast.error(e instanceof ApiError ? e.message : "Could not save."),
  });
  const rows = q.data?.requests ?? [];
  if (rows.length === 0) return null;
  return (
    <Card className="mb-6 border-amber-500/40" data-testid="access-requests">
      <CardHeader><CardTitle className="text-base">Waiting for your approval ({rows.length})</CardTitle>
        <CardDescription>These people signed up on the sign-in page and proved their email. Choose their role, or decline.</CardDescription></CardHeader>
      <CardContent className="space-y-2">
        {rows.map((u) => (
          <div key={u.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3" data-testid="access-request">
            <div className="min-w-0"><p className="font-medium">{u.display_name}</p><p className="break-all text-sm text-muted-foreground">{u.email}</p></div>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" disabled={decide.isPending} onClick={() => decide.mutate({ id: u.id, action: "approve", role: "manager" })} data-testid="approve-manager">Approve as manager</Button>
              <Button size="sm" variant="outline" disabled={decide.isPending} onClick={() => decide.mutate({ id: u.id, action: "approve", role: "admin" })} data-testid="approve-admin">Approve as admin</Button>
              <Button size="sm" variant="ghost" className="text-destructive" disabled={decide.isPending} onClick={() => decide.mutate({ id: u.id, action: "decline" })} data-testid="decline">Decline</Button>
            </div>
          </div>))}
      </CardContent>
    </Card>
  );
}
