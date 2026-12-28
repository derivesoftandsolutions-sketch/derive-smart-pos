"use client";
import { Gift, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { rupees } from "@/lib/utils";

/** In the Customer box on the billing screen: the customer's points, a box to use some, and what this bill will earn. */
export function LoyaltyBox({ balance, valuePaise, minPoints, maxPoints, text, onText, willEarn }: {
  balance: number; valuePaise: number; minPoints: number; maxPoints: number; text: string; onText: (t: string) => void; willEarn: number;
}) {
  const asked = Number(text) || 0;
  return (
    <div className="mt-3 space-y-2 rounded-lg bg-amber-500/10 p-3 text-sm ring-1 ring-amber-500/20" data-testid="loyalty-box">
      <p className="flex items-center gap-2 font-medium"><Gift className="h-4 w-4 text-amber-600" />{balance} points<span className="font-normal text-muted-foreground"> · worth {rupees(balance * valuePaise)}</span></p>
      {maxPoints > 0 ? (
        <div className="flex items-center gap-2">
          <Input inputMode="numeric" className="h-9 bg-background" placeholder={`Points to use (up to ${maxPoints})`} aria-label="Points to use" value={text} onChange={(e) => onText(e.target.value.replace(/\D/g, ""))} />
          <Button type="button" variant="outline" size="sm" className="h-9 shrink-0" onClick={() => onText(String(maxPoints))}>Use {maxPoints}</Button>
        </div>
      ) : <p className="text-xs text-muted-foreground">{balance < minPoints ? `Needs at least ${minPoints} points to use.` : "No points can be used on this bill."}</p>}
      {asked > maxPoints && maxPoints > 0 && <p className="text-xs font-medium text-destructive" data-testid="points-over">At most {maxPoints} points can be used on this bill.</p>}
      {willEarn > 0 && <p className="flex items-center gap-1.5 text-xs text-muted-foreground"><Sparkles className="h-3.5 w-3.5 text-amber-600" />This bill earns {willEarn} point{willEarn === 1 ? "" : "s"}.</p>}
    </div>
  );
}
