"use client";
import { Dashboard } from "@/modules/dashboard/components/Dashboard";

export default function DashboardPage() {
  return <Dashboard invoicesHref="/admin/invoice" productEditHref={(id) => `/admin/products/edit/${id}`} />;
}
