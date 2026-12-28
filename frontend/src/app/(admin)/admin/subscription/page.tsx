"use client";
import { PageHeader } from "@/components/shared/PageHeader";
import { SubscriptionView } from "@/modules/licence/components/SubscriptionView";

export default function Page() {
  return (
    <>
      <PageHeader title="Subscription" description="Your plan, when it ends, and messages from Derive." />
      <SubscriptionView />
    </>
  );
}
