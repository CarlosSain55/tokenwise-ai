import type { Metadata } from "next";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { PageHeader } from "@/components/layout/PageHeader";
import { HistoryTable } from "@/features/history/components/HistoryTable";
import { requireAdminPage } from "@/lib/admin";

export const metadata: Metadata = { title: "History" };

export default async function HistoryPage() {
  await requireAdminPage();
  return (
    <DashboardShell active="/history">
      <PageHeader
        kicker="OPTIMIZATION LOG"
        title="History"
        description="Your past optimizations. Prompt text is kept only for runs where you opted in."
      />
      <HistoryTable />
    </DashboardShell>
  );
}
