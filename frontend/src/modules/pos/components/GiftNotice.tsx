"use client";
import { AnimatePresence, motion } from "framer-motion";
import { Gift } from "lucide-react";
import { listItem } from "@/lib/motion";
import { giftSentence } from "@/lib/giftText";
import type { EarnedGift } from "@/modules/offers/api";

/** The free gifts this bill has earned, with their pictures, so the cashier hands them over. */
export function GiftNotice({ gifts }: { gifts: EarnedGift[] }) {
  return (
    <AnimatePresence initial={false}>
      {gifts.length > 0 && (
        <motion.div {...listItem} exit={{ opacity: 0, y: 6 }} className="space-y-2 rounded-lg border border-primary/30 bg-primary/5 p-3" data-testid="gift-notice">
          <p className="flex items-center gap-1.5 text-sm font-medium"><Gift className="h-4 w-4 text-primary" />Free gift{gifts.length > 1 || gifts[0].qty > 1 ? "s" : ""} for this bill</p>
          <ul className="space-y-2">
            {gifts.map((g) => (
              <li key={g.id} className="flex items-center gap-3" data-testid="gift-line">
                <span className="flex h-12 w-12 shrink-0 items-center justify-center overflow-hidden rounded-md border bg-muted">
                  {g.thumb_url /* eslint-disable-next-line @next/next/no-img-element */ ? <img src={g.thumb_url} alt={g.name} className="h-full w-full object-cover" /> : <Gift className="h-5 w-5 text-muted-foreground" />}
                </span>
                <span className="text-sm" data-testid="gift-text">{giftSentence(g)}</span>
              </li>))}
          </ul>
        </motion.div>)}
    </AnimatePresence>
  );
}
