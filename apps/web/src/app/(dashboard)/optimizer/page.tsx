import type { Metadata } from "next";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { OptimizerWorkspace } from "@/features/optimizer/components/OptimizerWorkspace";

export const metadata: Metadata = { title: "Prompt Optimizer" };

export default function OptimizerPage() {
  return (
    <DashboardShell active="/optimizer">
      <OptimizerWorkspace />
    </DashboardShell>
  );
}
