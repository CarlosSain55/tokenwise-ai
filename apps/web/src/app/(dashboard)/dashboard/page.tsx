import type { Metadata } from "next";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { ActivityOverview } from "@/features/history/components/ActivityOverview";

export const metadata: Metadata = { title: "Overview" };

export default function DashboardPage() {
  return (
    <DashboardShell active="/dashboard">
      <ActivityOverview />
    </DashboardShell>
  );
}
