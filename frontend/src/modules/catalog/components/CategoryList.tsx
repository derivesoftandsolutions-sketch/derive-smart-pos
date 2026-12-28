"use client";
import { useState } from "react";
import { toast } from "sonner";
import { Pencil } from "lucide-react";
import { useAuth } from "@/store/auth.store";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { PageHeader } from "@/components/shared/PageHeader";
import type { Category } from "@/types";
import { useCategories, useSaveCategory } from "../api";

export function CategoryList() {
  const canEdit = useAuth((s) => s.can("catalog.edit"));
  const list = useCategories("all");
  const save = useSaveCategory();
  const [name, setName] = useState("");
  const [editing, setEditing] = useState<Category | null>(null);
  const [newName, setNewName] = useState("");

  async function add(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;
    try { await save.mutateAsync({ body: { name } }); } catch { return; }
    toast.success("Category added");
    setName("");
  }

  async function rename(e: React.FormEvent) {
    e.preventDefault();
    if (!editing) return;
    try { await save.mutateAsync({ id: editing.id, body: { name: newName } }); } catch { return; }
    toast.success("Category renamed");
    setEditing(null);
  }

  return (
    <>
      <PageHeader title="Category" description="Groups for your products. Hiding a category keeps its history." />
      {canEdit && (
        <form className="mb-4 flex max-w-md gap-2" onSubmit={add}>
          <Input placeholder="New category name" value={name} onChange={(e) => setName(e.target.value)} />
          <LoadingButton isLoading={save.isPending} loadingText="Adding...">Add</LoadingButton>
        </form>
      )}
      <Card><CardContent className="p-0">
        <Table>
          <TableHeader><TableRow><TableHead>Name</TableHead><TableHead className="w-28 text-right">Products</TableHead><TableHead className="w-24 text-right">Active</TableHead>{canEdit && <TableHead className="w-12" />}</TableRow></TableHeader>
          <TableBody>
            {list.isLoading && <TableRow><TableCell colSpan={4}><Skeleton className="h-6 w-full" /></TableCell></TableRow>}
            {list.data?.map((c) => (
              <TableRow key={c.id} className={c.is_active ? "" : "opacity-60"}>
                <TableCell>{c.name}</TableCell><TableCell className="text-right">{c.product_count}</TableCell>
                <TableCell className="text-right"><Switch checked={c.is_active} disabled={!canEdit} onCheckedChange={() => save.mutate({ id: c.id, body: { is_active: !c.is_active } })} aria-label={`Active: ${c.name}`} /></TableCell>
                {canEdit && <TableCell><Button variant="ghost" size="icon" aria-label={`Rename ${c.name}`} onClick={() => { setEditing(c); setNewName(c.name); }}><Pencil className="h-4 w-4" /></Button></TableCell>}
              </TableRow>
            ))}
            {list.data?.length === 0 && <TableRow><TableCell colSpan={4} className="py-8 text-center text-muted-foreground">No categories yet.</TableCell></TableRow>}
          </TableBody>
        </Table>
      </CardContent></Card>

      <Dialog open={!!editing} onOpenChange={(o) => !o && setEditing(null)}>
        <DialogContent>
          <DialogHeader><DialogTitle>Rename category</DialogTitle><DialogDescription>Products keep their category when you rename it.</DialogDescription></DialogHeader>
          <form className="flex gap-2" onSubmit={rename}>
            <Input aria-label="Category name" value={newName} onChange={(e) => setNewName(e.target.value)} />
            <LoadingButton isLoading={save.isPending} loadingText="Saving...">Save</LoadingButton>
          </form>
        </DialogContent>
      </Dialog>
    </>
  );
}
