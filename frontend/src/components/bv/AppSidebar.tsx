import { Link, useRouterState } from "@tanstack/react-router";
import {
  LayoutDashboard,
  Upload,
  Network,
  ListChecks,
  PlayCircle,
  FileSpreadsheet,
  ChevronRight,
} from "lucide-react";
import { BvLogo } from "./BvLogo";
import { cn } from "@/lib/utils";

const main = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, exact: true },
  { to: "/upload", label: "Upload", icon: Upload },
  { to: "/plano-contas", label: "Plano de contas", icon: Network },
  { to: "/tratamento", label: "Tratamento de contas", icon: ListChecks },
  { to: "/simulacao", label: "Simulação", icon: PlayCircle },
];

const sheets = [
  { to: "/sheets/balancete", label: "Balancete" },
  { to: "/sheets/aa", label: "AA" },
  { to: "/sheets/lair", label: "LAIR" },
  { to: "/sheets/lead", label: "LEAD" },
  { to: "/sheets/check-pdd", label: "Check PDD" },
  { to: "/sheets/lalur", label: "LALUR" },
  { to: "/sheets/iss", label: "ISS" },
  { to: "/sheets/pc", label: "P&C" },
  { to: "/sheets/pc-pgto", label: "P&C PGTO" },
  { to: "/sheets/cessao", label: "Cessão" },
  { to: "/sheets/irpj", label: "IRPJ" },
  { to: "/sheets/csll", label: "CSLL" },
];

export function AppSidebar() {
  const path = useRouterState({ select: (s) => s.location.pathname });
  const isActive = (to: string, exact = false) =>
    exact ? path === to : path === to || path.startsWith(to + "/");

  return (
    <aside className="hidden w-64 shrink-0 flex-col border-r border-sidebar-border bg-sidebar text-sidebar-foreground lg:flex">
      <div className="flex items-center gap-3 px-5 py-5 border-b border-sidebar-border">
        <BvLogo size={36} />
        <div className="leading-tight">
          <div className="text-sm font-semibold">BV Tax Engine</div>
          <div className="text-[11px] text-sidebar-foreground/60">Motor tributário</div>
        </div>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-5">
        <div className="px-2 pb-2 text-[10px] font-semibold uppercase tracking-wider text-sidebar-foreground/50">
          Operação
        </div>
        <ul className="space-y-1">
          {main.map((item) => {
            const active = isActive(item.to, item.exact);
            return (
              <li key={item.to}>
                <Link
                  to={item.to}
                  className={cn(
                    "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                    active
                      ? "bg-sidebar-primary text-sidebar-primary-foreground shadow-[var(--shadow-card)]"
                      : "text-sidebar-foreground/80 hover:bg-sidebar-accent hover:text-sidebar-accent-foreground",
                  )}
                >
                  <item.icon className="h-4 w-4" />
                  {item.label}
                </Link>
              </li>
            );
          })}
        </ul>

        <div className="mt-6 px-2 pb-2 text-[10px] font-semibold uppercase tracking-wider text-sidebar-foreground/50">
          Sheets
        </div>
        <ul className="space-y-0.5">
          {sheets.map((s) => {
            const active = isActive(s.to);
            return (
              <li key={s.to}>
                <Link
                  to={s.to}
                  className={cn(
                    "group flex items-center justify-between rounded-lg px-3 py-2 text-sm transition-colors",
                    active
                      ? "bg-sidebar-accent text-sidebar-accent-foreground"
                      : "text-sidebar-foreground/75 hover:bg-sidebar-accent/60 hover:text-sidebar-accent-foreground",
                  )}
                >
                  <span className="flex items-center gap-2.5">
                    <FileSpreadsheet className="h-3.5 w-3.5 opacity-60" />
                    {s.label}
                  </span>
                  <ChevronRight
                    className={cn(
                      "h-3.5 w-3.5 transition-transform",
                      active ? "opacity-100" : "opacity-0 group-hover:opacity-60",
                    )}
                  />
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>

      <div className="border-t border-sidebar-border px-5 py-4">
        <div className="rounded-lg bg-sidebar-accent/60 px-3 py-2.5">
          <div className="text-[10px] font-semibold uppercase tracking-wider text-sidebar-foreground/60">
            Ambiente
          </div>
          <div className="mt-0.5 text-sm font-medium">Simulação · 2026</div>
        </div>
      </div>
    </aside>
  );
}
