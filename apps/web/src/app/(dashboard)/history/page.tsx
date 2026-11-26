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
        description="Your past optimizations. Prompt text is kept only for runs where you opted in."
      />
      <HistoryTable />
    </DashboardShell>
  );
}
