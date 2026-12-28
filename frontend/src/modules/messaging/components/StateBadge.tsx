import { Badge } from "@/components/ui/badge";
import type { ChannelState } from "../api";

const LOOK: Record<ChannelState, { label: string; cls: string }> = {
  off: { label: "Not set up", cls: "bg-muted text-muted-foreground" },
  connected: { label: "Connected", cls: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-400" },
  attention: { label: "Needs attention", cls: "bg-amber-500/20 text-amber-700 dark:text-amber-400" },
  paused: { label: "Paused", cls: "bg-slate-500/15 text-slate-600 dark:text-slate-300" },
};

export function StateBadge({ state }: { state: ChannelState }) {
  const l = LOOK[state];
  return <Badge variant="outline" className={`border-transparent ${l.cls}`} data-testid={`state-${state}`}>{l.label}</Badge>;
}
