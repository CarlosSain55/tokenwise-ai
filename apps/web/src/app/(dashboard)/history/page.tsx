import type { Metadata } from "next";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { PageHeader } from "@/components/layout/PageHeader";
import { HistoryTable } from "@/features/history/components/HistoryTable";

export const metadata: Metadata = { title: "History" };

export default function HistoryPage() {
  return (
    <DashboardShell active="/history">
      <PageHeader
        kicker="OPTIMIZATION LOG"
        title="History"
        description="Recent local optimization runs. Prompt text is kept only when you opt in."
      />
      <HistoryTable />
    </DashboardShell>
  );
}
