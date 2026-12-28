"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { PageHeader } from "@/components/shared/PageHeader";
import { useMasterItem, useSaveMaster } from "../api";
import { MASTERS } from "../config";
import type { MasterKind } from "../types";

type Values = Record<string, string | boolean>;

export function MasterForm({ kind, id }: { kind: MasterKind; id?: string }) {
  const cfg = MASTERS[kind];
  const router = useRouter();
  const editing = !!id;
  const item = useMasterItem(kind, id);
  const save = useSaveMaster(kind, id);
  const blank: Values = Object.fromEntries(cfg.fields.map((f) => [f.name, f.initial ?? (f.type === "switch" ? false : "")]));
  const [values, setValues] = useState<Values>(blank);

  useEffect(() => { if (item.data) setValues(cfg.toForm(item.data)); }, [item.data, cfg]);

  const set = (name: string, v: string | boolean) => setValues((cur) => ({ ...cur, [name]: v }));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    // when editing, the locked fields are not sent
    const body = Object.fromEntries(cfg.fields.filter((f) => !(editing && f.lockedOnEdit)).map((f) => [f.name, f.type === "select" && f.name === "decimals" ? Number(values[f.name]) : values[f.name]]));
    try {
      await save.mutateAsync(body);
    } catch {
      return; // the error toast was already shown by the save hook; stay on the form
    }
    toast.success(editing ? `${cfg.title} saved` : `${cfg.title} added`);
    router.push(`/admin/${cfg.route}`);
  }

  return (
    <>
      <PageHeader title={editing ? `Edit ${cfg.singular}` : `Add ${cfg.singular}`} />
      <Card className="max-w-xl"><CardContent className="pt-6">
        {editing && item.isError ? <p className="text-sm text-destructive">This {cfg.singular} was not found.</p> : (
          <form onSubmit={submit} className="space-y-4">
            {cfg.fields.map((f) => (
              <div key={f.name} className="space-y-2">
                {f.type === "switch" ? (
                  <div className="flex items-center gap-2"><Switch id={f.name} checked={!!values[f.name]} onCheckedChange={(v) => set(f.name, v)} /><Label htmlFor={f.name}>{f.label}</Label></div>
                ) : (
                  <>
                    <Label htmlFor={f.name}>{f.label}</Label>
                    {f.type === "select" ? (
                      <Select value={String(values[f.name])} onValueChange={(v) => set(f.name, v)}>
                        <SelectTrigger id={f.name}><SelectValue /></SelectTrigger>
                        <SelectContent>{f.options?.map((o) => <SelectItem key={o.value} value={o.value}>{o.label}</SelectItem>)}</SelectContent>
                      </Select>
                    ) : (
                      <Input id={f.name} value={String(values[f.name])} placeholder={f.placeholder} required={f.required} disabled={editing && f.lockedOnEdit} onChange={(e) => set(f.name, e.target.value)} />
                    )}
                  </>
                )}
                {f.help && <p className="text-xs text-muted-foreground">{f.help}</p>}
              </div>
            ))}
            <div className="flex gap-2">
              <LoadingButton type="submit" isLoading={save.isPending}>Save</LoadingButton>
              <Button type="button" variant="outline" onClick={() => router.push(`/admin/${cfg.route}`)}>Cancel</Button>
            </div>
          </form>
        )}
      </CardContent></Card>
    </>
  );
}
