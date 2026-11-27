import type { Metadata } from "next";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { ActivityOverview } from "@/features/history/components/ActivityOverview";
import { requireAdminPage } from "@/lib/admin";

export const metadata: Metadata = { title: "Overview" };

export default async function DashboardPage() {
  await requireAdminPage();
  return (
    <DashboardShell active="/dashboard">
      <ActivityOverview />
    </DashboardShell>
  );
}
