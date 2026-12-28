"use client";
import { useState } from "react";
import { PageHeader } from "@/components/shared/PageHeader";
import { AccessRequestsCard } from "@/modules/people/components/AccessRequestsCard";
import { AddCashierCard } from "@/modules/people/components/AddCashierCard";
import { AddStaffCard } from "@/modules/people/components/AddStaffCard";
import { CredentialsDialog } from "@/modules/people/components/CredentialsDialog";
import { PeopleTable } from "@/modules/people/components/PeopleTable";
import { type Credentials, usePeople } from "@/modules/people/api";

export default function ManagePeoplePage() {
  const people = usePeople();
  const [creds, setCreds] = useState<{ c: Credentials; title: string } | null>(null);
  return (
    <>
      <PageHeader title="Manage People" description="Add cashiers (their login id is made for you), reset passwords, and switch people on or off." />
      <AccessRequestsCard />
      <AddCashierCard onMade={(c) => setCreds({ c, title: "Cashier added" })} />
      <AddStaffCard />
      <PeopleTable users={people.data?.users ?? []} onReset={(c) => setCreds({ c, title: "New password" })} />
      <CredentialsDialog creds={creds?.c ?? null} title={creds?.title ?? ""} onClose={() => setCreds(null)} />
    </>
  );
}
