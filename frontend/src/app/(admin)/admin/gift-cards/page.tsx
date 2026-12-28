"use client";
import { PageHeader } from "@/components/shared/PageHeader";
import { GiftCardsView } from "@/modules/giftcards/components/GiftCardsView";

export default function Page() {
  return (
    <>
      <PageHeader title="Gift cards" description="Cards you sell, what is left on each, and a place to correct or cancel one." />
      <GiftCardsView />
    </>
  );
}
