import type { Metadata } from "next";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { ContextWorkspace } from "@/features/context/components/ContextWorkspace";

export const metadata: Metadata = { title: "Context Selection" };

export default function ContextPage() {
  return (
    <DashboardShell active="/context">
      <ContextWorkspace />
    </DashboardShell>
  );
}
