"use client";
import { PageHeader } from "@/components/shared/PageHeader";
import { BoardView } from "@/modules/oilmill/components/BoardView";

export default function Page() {
  return (
    <>
      <PageHeader title="Board Price" description="Today's rate of each bulk oil, with its history." />
      <BoardView />
    </>
  );
}
