"use client";
import { useId, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { ChevronDown } from "lucide-react";
import { accordionPanel } from "@/lib/motion";
import { cn } from "@/lib/utils";

interface Props {
  title: string;
  icon?: React.ReactNode;
  summary?: React.ReactNode;           // short text shown on the closed bar, e.g. the chosen customer
  open?: boolean;                      // controlled; leave out to let it open and close by itself
  onOpenChange?: (open: boolean) => void;
  defaultOpen?: boolean;
  className?: string;
  testId?: string;
  children: React.ReactNode;
}

/** One section that folds away to save room: a bar with an icon, a title and a short summary; tap it to show the body. */
export function AccordionItem({ title, icon, summary, open, onOpenChange, defaultOpen = false, className, testId, children }: Props) {
  const [inner, setInner] = useState(defaultOpen);
  const isOpen = open ?? inner;
  const id = useId();
  const toggle = () => { const next = !isOpen; if (open === undefined) setInner(next); onOpenChange?.(next); };
  return (
    <div className={cn("overflow-hidden rounded-xl border bg-card", className)} data-testid={testId} data-state={isOpen ? "open" : "closed"}>
      <button type="button" onClick={toggle} aria-expanded={isOpen} aria-controls={id} className="flex w-full items-center gap-3 px-3 py-2.5 text-left transition-colors hover:bg-accent/60">
        {icon && <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-500/10 text-indigo-600 dark:text-indigo-400">{icon}</span>}
        <span className="min-w-0 flex-1"><span className="block text-sm font-medium">{title}</span>{summary && <span className="block truncate text-xs text-muted-foreground">{summary}</span>}</span>
        <ChevronDown className={cn("h-4 w-4 shrink-0 text-muted-foreground transition-transform", isOpen && "rotate-180")} />
      </button>
      <AnimatePresence initial={false}>
        {isOpen && (
          <motion.div id={id} key="body" {...accordionPanel} className="overflow-hidden">
            <div className="border-t p-3">{children}</div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
