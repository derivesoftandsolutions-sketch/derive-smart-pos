"use client";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { KeyRound, MessageSquare } from "lucide-react";
import Link from "next/link";
import { toast } from "sonner";
import { ApiError, patch, post } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { User } from "@/types";
import type { Credentials } from "../api";

export function PeopleTable({ users, onReset }: { users: User[]; onReset: (c: Credentials) => void }) {
  const qc = useQueryClient();
  const fail = (e: unknown) => toast.error(e instanceof ApiError ? e.message : "Failed.");
  const toggle = useMutation({ mutationFn: (u: User) => patch(`/accounts/users/${u.id}/`, { is_active: !u.is_active }), onSuccess: () => qc.invalidateQueries({ queryKey: ["users"] }), onError: fail });
  const reset = useMutation({
    mutationFn: (u: User) => post<{ password: string }>(`/accounts/users/${u.id}/reset/`, { generate: true }).then((r) => ({ name: u.display_name, loginId: u.email, password: r.password })),
    onSuccess: (c) => { qc.invalidateQueries({ queryKey: ["users"] }); onReset(c); }, onError: fail,
  });
  return (
    <Card><CardContent className="p-0">
      <Table>
        <TableHeader><TableRow><TableHead>Name</TableHead><TableHead>Login id</TableHead><TableHead>Role</TableHead><TableHead className="text-right">Actions</TableHead><TableHead className="text-right">Active</TableHead></TableRow></TableHeader>
        <TableBody>
          {users.map((u) => (
            <TableRow key={u.id} data-testid={`person-${u.display_name}`}>
              <TableCell className="font-medium">{u.display_name} {u.is_owner && <Badge variant="secondary">Owner</Badge>}</TableCell>
              <TableCell className="font-mono text-xs sm:text-sm">{u.email}</TableCell>
              <TableCell className="capitalize">{u.role}</TableCell>
              <TableCell className="text-right">
                {!u.is_owner && <Button variant="ghost" size="sm" disabled={reset.isPending} onClick={() => reset.mutate(u)} aria-label={`New password for ${u.display_name}`}><KeyRound className="mr-1 h-4 w-4" />New password</Button>}
                <Button asChild variant="ghost" size="sm"><Link href="/admin/messages" aria-label={`Message ${u.display_name}`}><MessageSquare className="mr-1 h-4 w-4" />Message</Link></Button>
              </TableCell>
              <TableCell className="text-right"><Switch checked={u.is_active} disabled={u.is_owner} onCheckedChange={() => toggle.mutate(u)} aria-label={`Active: ${u.display_name}`} /></TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </CardContent></Card>
  );
}
