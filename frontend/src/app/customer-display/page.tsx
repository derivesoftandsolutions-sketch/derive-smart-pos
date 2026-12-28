import { CustomerDisplay } from "@/modules/customer-display/components/CustomerDisplay";

export const metadata = { title: "Customer screen" };

/** A window for the screen that faces the customer. It only shows what the billing screen of the same browser sends it. */
export default function CustomerDisplayPage() {
  return <CustomerDisplay />;
}
