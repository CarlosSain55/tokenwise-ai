import Link from "next/link";
import { ApiStatus } from "./ApiStatus";
import { ThemeToggle } from "./ThemeToggle";
import { UserMenu } from "./UserMenu";
import {
  ArrowUpRight,
  ChartNoAxesCombined,
  Layers3,
  ChevronRight,
  Clock3,
  LayoutDashboard,
  Sparkles,
} from "lucide-react";
import { Logo } from "@/components/brand/Logo";
import { isAdminRequest } from "@/lib/admin";

const navigation = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard, admin: true },
  { href: "/optimizer", label: "Prompt Optimizer", icon: Sparkles },
  { href: "/context", label: "Context Selection", icon: Layers3 },
  { href: "/history", label: "History", icon: Clock3, admin: true },
];

export async function DashboardShell({
  children,
  active,
}: {
  children: React.ReactNode;
  active: string;
}) {
  // Overview and History are admin-only (ADMIN_EMAILS); hide them from everyone else.
  const admin = await isAdminRequest();
  const visible = navigation.filter((item) => !("admin" in item) || admin);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="sidebar-logo">
          <Logo href="/" />
        </div>
        <div className="sidebar-caption">WORKSPACE</div>
        <nav className="sidebar-menu" aria-label="Workspace navigation">
          {visible.map(({ href, label, icon: Icon }) => (
            <Link
              href={href}
              key={href}
              aria-current={active === href ? "page" : undefined}
              className={`sidebar-link ${active === href ? "selected" : ""}`}
            >
              <Icon size={18} strokeWidth={1.8} /> <span>{label}</span>
              {active === href && (
                <ChevronRight size={14} className="sidebar-chevron" />
              )}
            </Link>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-help">
            <ChartNoAxesCombined size={17} /> Quality before compression.
          </div>
          <Link href="/" className="sidebar-back">
            Back to website <ArrowUpRight size={14} />
          </Link>
        </div>
      </aside>
      <div className="workspace-main">
        <header className="workspace-topbar">
          <ApiStatus />
          <div className="topbar-actions">
            <ThemeToggle />
            <UserMenu />
          </div>
        </header>
        <main className="workspace-content">{children}</main>
      </div>
    </div>
  );
}
