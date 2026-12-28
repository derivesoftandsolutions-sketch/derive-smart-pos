import { PageHeader } from "@/components/shared/PageHeader";
import { TermsForm } from "@/modules/store/components/TermsForm";

export default function Page() {
  return (
    <>
      <PageHeader title="Terms" description="Printed at the bottom of every bill." />
      <TermsForm />
    </>
  );
}
