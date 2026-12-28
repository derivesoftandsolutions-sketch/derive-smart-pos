import { Construction } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { PageHeader } from "@/components/shared/PageHeader";

export function ComingSoon({ title, note }: { title: string; note?: string }) {
  return (
    <>
      <PageHeader title={title} />
      <Card><CardContent className="flex flex-col items-center gap-2 py-16 text-center">
        <Construction className="h-8 w-8 text-muted-foreground" />
        <p className="font-medium">Coming in a later phase</p>
        <p className="max-w-md text-sm text-muted-foreground">{note ?? "This screen is on the plan and is not built yet."}</p>
      </CardContent></Card>
    </>
  );
}
