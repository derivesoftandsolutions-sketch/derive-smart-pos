"use client";
import { PageHeader } from "@/components/shared/PageHeader";
import { MeetingsView } from "@/modules/meetings/components/MeetingsView";

export default function Page() {
  return (
    <>
      <PageHeader title="Meetings" description="Talk to your managers face to face. Each one joins with a code that is theirs alone." />
      <MeetingsView />
    </>
  );
}
