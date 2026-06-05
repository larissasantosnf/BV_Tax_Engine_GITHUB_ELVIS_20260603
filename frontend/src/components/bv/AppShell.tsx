import { Link, useRouterState } from "@tanstack/react-router";
import { cn } from "@/lib/utils";
import { usePeriod } from "@/lib/period-context";
import bvLogo from "@/assets/banco-bv-logo.png";
import { PeriodPicker } from "@/components/bv/PeriodPicker";
import {
  LayoutDashboard,
  Upload,
  ListChecks,
  BookOpen,
  ShieldCheck,
  PlayCircle,
  ChevronDown,
  ChevronsLeft,
  HelpCircle,
  Bell,
  Search,
  Command,
  FileSpreadsheet,
  Sparkles,
  ScanSearch,
  Mail,
} from "lucide-react";
import { useState } from "react";

type NavItem = {
  to: string;
  label: string;
  icon?: React.ComponentType<{ className?: string }>;
  exact?: boolean;
  dot?: "ok" | "alert" | "pending";
};

const SECTIONS: Array<{
  title: string;
  items: NavItem[];
  collapsible?: boolean;
  key?: string;
}> = [
  {
    title: "Visão geral",
    items: [{ to: "/dashboard", label: "Dashboard", icon: LayoutDashboard, exact: true }],
  },
  {
    title: "Preparação",
    items: [
      { to: "/upload", label: "Insumos principais", icon: Upload },
      { to: "/tratamento", label: "Tratamento de contas", icon: ListChecks },
      { to: "/plano-contas", label: "Plano de contas", icon: BookOpen },
      { to: "/sheets/lead", label: "Validação Easy Way", icon: ShieldCheck },
      { to: "/easyway", label: "Easy Way PDF", icon: ScanSearch },
      { to: "/email", label: "E-mails Fiscais", icon: Mail }, 
    ],
  },
  {
    title: "Reanálise",
    items: [{ to: "/simulacao", label: "Simulação final", icon: PlayCircle }],
  },
  {
    title: "Apuração",
    key: "apuracao",
    collapsible: true,
    items: [
      { to: "/sheets/balancete", label: "Balancete", dot: "ok", icon: FileSpreadsheet },
      { to: "/sheets/aa", label: "AA", dot: "ok", icon: FileSpreadsheet },
      { to: "/sheets/lair", label: "LAIR", dot: "ok", icon: FileSpreadsheet },
      { to: "/sheets/lead", label: "Lead", dot: "ok", icon: FileSpreadsheet },
      { to: "/sheets/check-pdd", label: "Check PDD", dot: "ok", icon: FileSpreadsheet },
      { to: "/sheets/iss", label: "ISS", dot: "ok", icon: FileSpreadsheet },
    ],
  },
  {
    title: "P&C / Cessão",
    key: "pc-cessao",
    collapsible: true,
    items: [
      { to: "/sheets/pc", label: "P&C", dot: "ok", icon: FileSpreadsheet },
      { to: "/sheets/pc-pgto", label: "P&C PGTO", dot: "ok", icon: FileSpreadsheet },
      { to: "/sheets/cessao", label: "Cessão", dot: "ok", icon: FileSpreadsheet },
    ],
  },
  {
    title: "LALUR & Ajustes",
    key: "lalur-ajustes",
    collapsible: true,
    items: [
      { to: "/sheets/lalur", label: "LALUR", dot: "alert", icon: FileSpreadsheet },
      { to: "/sheets/ct", label: "CT", dot: "ok", icon: FileSpreadsheet },
      { to: "/sheets/ofd", label: "OFD", dot: "ok", icon: FileSpreadsheet },
      { to: "/sheets/goodwill", label: "Goodwill", dot: "ok", icon: FileSpreadsheet },
      { to: "/sheets/est-ircs", label: "EST-IRCS", dot: "ok", icon: FileSpreadsheet },
      { to: "/sheets/cont", label: "CONT", dot: "ok", icon: FileSpreadsheet },
      { to: "/sheets/vc1-vc2", label: "VC1/VC2", dot: "ok", icon: FileSpreadsheet },
      { to: "/sheets/prev", label: "PREV", dot: "ok", icon: FileSpreadsheet },
      { to: "/sheets/ant-ircs", label: "ANT-IRCS", dot: "ok", icon: FileSpreadsheet },
      { to: "/sheets/doa", label: "DOA", dot: "ok", icon: FileSpreadsheet },
    ],
  },
  {
    title: "Resultado",
    key: "resultado",
    collapsible: true,
    items: [
      { to: "/sheets/irpj", label: "IRPJ", dot: "pending", icon: FileSpreadsheet },
      { to: "/sheets/csll", label: "CSLL", dot: "pending", icon: FileSpreadsheet },
    ],
  },
];

const ROUTE_TITLES: Record<string, { crumb: string; section: string }> = {
  "/dashboard": { crumb: "Dashboard", section: "Visão geral" },
  "/upload": { crumb: "Insumos principais", section: "Preparação" },
  "/tratamento": { crumb: "Tratamento de contas", section: "Preparação" },
  "/plano-contas": { crumb: "Plano de contas", section: "Preparação" },
  "/simulacao": { crumb: "Simulação final", section: "Reanálise" },
  "/easyway": { crumb: "Easy Way PDF", section: "Preparação" },
  "/email": { crumb: "E-mails Fiscais", section: "Preparação" },
  "/sheets/check-pdd": { crumb: "Check PDD", section: "Apuração" },
  "/sheets/balancete": { crumb: "Balancete", section: "Apuração" },
  "/sheets/aa": { crumb: "AA", section: "Apuração" },
  "/sheets/lair": { crumb: "LAIR", section: "Apuração" },
  "/sheets/lead": { crumb: "Lead", section: "Apuração" },
  "/sheets/iss": { crumb: "ISS", section: "Apuração" },
  "/sheets/pc": { crumb: "P&C", section: "P&C / Cessão" },
  "/sheets/pc-pgto": { crumb: "P&C PGTO", section: "P&C / Cessão" },
  "/sheets/cessao": { crumb: "Cessão", section: "P&C / Cessão" },
  "/sheets/lalur": { crumb: "LALUR", section: "LALUR & Ajustes" },
  "/sheets/ct": { crumb: "CT", section: "LALUR & Ajustes" },
  "/sheets/ofd": { crumb: "OFD", section: "LALUR & Ajustes" },
  "/sheets/goodwill": { crumb: "Goodwill", section: "LALUR & Ajustes" },
  "/sheets/est-ircs": { crumb: "EST-IRCS", section: "LALUR & Ajustes" },
  "/sheets/cont": { crumb: "CONT", section: "LALUR & Ajustes" },
  "/sheets/vc1-vc2": { crumb: "VC1/VC2", section: "LALUR & Ajustes" },
  "/sheets/prev": { crumb: "PREV", section: "LALUR & Ajustes" },
  "/sheets/ant-ircs": { crumb: "ANT-IRCS", section: "LALUR & Ajustes" },
  "/sheets/doa": { crumb: "DOA", section: "LALUR & Ajustes" },
  "/sheets/irpj": { crumb: "IRPJ", section: "Resultado" },
  "/sheets/csll": { crumb: "CSLL", section: "Resultado" },
};

export function AppShell({ children }: { children: React.ReactNode }) {
  const path = useRouterState({ select: (s) => s.location.pathname });
  const isActive = (to: string, exact = false) =>
    exact ? path === to : path === to || path.startsWith(to + "/");
  const [open, setOpen] = useState<Record<string, boolean>>({ sheets: true });
  const [collapsed, setCollapsed] = useState(false);
  const meta = ROUTE_TITLES[path] ?? { crumb: "—", section: "Visão geral" };
  const period = usePeriod();
  const inlineSheets = new Set<string>();
  const isSheetRoute = path.startsWith("/sheets/") && !inlineSheets.has(path);

  if (isSheetRoute) {
    return (
      <div
        role="dialog"
        aria-modal="true"
        className="bv-sheet-modal fixed inset-0 z-[80] h-dvh w-dvw overflow-auto bg-background text-foreground"
      >
        {children}
      </div>
    );
  }


  return (
    <div className="flex min-h-screen w-full bg-background text-foreground">
      {/* SIDEBAR — BV navy, modern CRM */}
      <aside
        className={cn(
          "sticky top-0 z-30 hidden h-screen shrink-0 flex-col border-r border-white/5 bg-[linear-gradient(180deg,#1B3470_0%,#122555_35%,#0A1638_65%,#040A20_100%)] text-white/85 transition-[width] duration-200 lg:flex",
          collapsed ? "w-[76px]" : "w-[284px]",
        )}
      >
        {/* Brand */}
        <div className="flex items-center gap-3 px-5 py-5">
          <Link to="/dashboard" className="flex items-center gap-3">
            <div className="relative flex h-10 w-10 shrink-0 items-center justify-center rounded-[12px] bg-white/95 ring-1 ring-white/30 shadow-[0_8px_20px_-6px_rgba(10,20,40,0.55)]">
              <img
                src={bvLogo}
                alt="Banco BV"
                className="h-7 w-7 object-contain"
              />
            </div>
            {!collapsed && (
              <div className="min-w-0 leading-tight">
                <div className="font-display text-[15px] font-semibold tracking-tight text-white">
                  Banco BV
                </div>
                <div className="mt-0.5 font-mono text-[9.5px] uppercase tracking-[0.22em] text-[#60A5FA]">
                  Tax Engine
                </div>
              </div>
            )}
          </Link>
          {!collapsed && (
            <button
              onClick={() => setCollapsed(true)}
              className="ml-auto flex h-7 w-7 items-center justify-center rounded-md text-white/40 transition-colors hover:bg-white/5 hover:text-white"
            >
              <ChevronsLeft className="h-3.5 w-3.5" />
            </button>
          )}
        </div>

        {/* Period card */}
        {!collapsed && (
          <div className="mx-4 mb-4 rounded-xl border border-white/[0.07] bg-white/[0.03] p-3.5">
            <div className="flex items-center justify-between">
              <span className="font-mono text-[9.5px] uppercase tracking-[0.2em] text-[#60A5FA]">
                Exercício
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#1D4ED8]/15 px-2 py-0.5 font-mono text-[9px] uppercase tracking-wider text-[#60A5FA]">
                <span className="h-1 w-1 rounded-full bg-[#60A5FA]" />
                Aberto
              </span>
            </div>
            <div className="mt-2 font-display text-[16px] font-semibold tracking-tight text-white">
              {period.label}
            </div>
            <div className="mt-0.5 text-[11px] text-white/55">
              Fechamento {period.fechamento.slice(0, 5)}
            </div>
          </div>
        )}

        {/* Nav */}
        <nav className="bv-sidebar-scroll flex-1 overflow-y-auto px-3 pb-4">
          {SECTIONS.map((section) => {
            const collapsible = section.collapsible;
            const isOpen = section.key ? (open[section.key] ?? true) : true;
            return (
              <div key={section.title} className="mb-4">
                {!collapsed && (
                  <button
                    type="button"
                    onClick={() =>
                      collapsible && section.key
                        ? setOpen((s) => ({ ...s, [section.key!]: !s[section.key!] }))
                        : undefined
                    }
                    className={cn(
                      "flex w-full items-center justify-between px-3 pb-1.5 font-mono text-[9.5px] uppercase tracking-[0.2em]",
                      collapsible
                        ? "cursor-pointer text-white hover:text-white/80"
                        : "cursor-default text-white",
                    )}
                  >
                    <span>{section.title}</span>
                    {collapsible && (
                      <ChevronDown
                        className={cn(
                          "h-3 w-3 transition-transform",
                          isOpen ? "rotate-0" : "-rotate-90",
                        )}
                      />
                    )}
                  </button>
                )}
                {isOpen && (
                  <ul className="space-y-0.5">
                    {section.items.map((it) => {
                      const Icon = it.icon;
                      const active = isActive(it.to, it.exact);
                      return (
                        <li key={`${section.title}-${it.label}-${it.to}`}>
                          <Link
                            to={it.to}
                            title={collapsed ? it.label : undefined}
                            className={cn(
                              "group relative flex items-center gap-3 rounded-lg px-3 py-2 text-[12.5px] font-medium transition-all duration-200 hover:translate-x-0.5",
                              active
                                ? "bg-white/[0.06] text-white bv-rail-active"
                                : "text-white hover:bg-white/[0.04]",
                              collapsed && "justify-center px-0 hover:translate-x-0",
                            )}
                          >

                            {Icon && (
                              <Icon
                                className={cn(
                                  "h-4 w-4 shrink-0",
                                  active ? "text-[#60A5FA]" : "text-white",
                                )}
                              />
                            )}
                            {!collapsed && <span className="truncate">{it.label}</span>}
                            {!collapsed && it.dot && (
                              <span
                                className={cn(
                                  "ml-auto h-1.5 w-1.5 rounded-full",
                                  it.dot === "ok" && "bg-[#34D399]",
                                  it.dot === "alert" && "bg-[#F59E0B]",
                                  it.dot === "pending" && "bg-white/20",
                                )}
                              />
                            )}
                          </Link>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
            );
          })}
        </nav>

        {/* Expand toggle (collapsed only) */}
        {collapsed && (
          <button
            onClick={() => setCollapsed(false)}
            className="mx-auto mb-4 flex h-9 w-9 items-center justify-center rounded-lg text-white/50 transition-colors hover:bg-white/5 hover:text-white"
          >
            <ChevronsLeft className="h-4 w-4 rotate-180" />
          </button>
        )}
      </aside>

      {/* MAIN COLUMN */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Topbar */}
        <header className="sticky top-0 z-20 flex h-16 items-center gap-4 border-b border-border bg-background/85 px-6 backdrop-blur lg:px-8">
          <div className="flex min-w-0 items-center gap-2 text-[13px]">
            <span className="font-mono text-[10px] uppercase tracking-[0.18em] text-muted-foreground">
              {meta.section}
            </span>
            <span className="text-ink-5">/</span>
            <span className="font-semibold text-foreground">{meta.crumb}</span>
          </div>

          <div className="ml-auto flex w-full max-w-[380px] items-center gap-2 rounded-lg border border-border bg-surface px-3 py-2 text-[12.5px] text-muted-foreground transition-all focus-within:border-primary focus-within:shadow-[0_0_0_4px_rgba(26,86,255,0.10)]">
            <Search className="h-3.5 w-3.5" />
            <input
              placeholder="Buscar conta, sheet, documento"
              className="w-full bg-transparent outline-none placeholder:text-ink-5"
            />
            <span className="hidden items-center gap-1 rounded border border-border bg-secondary px-1.5 py-0.5 font-mono text-[9.5px] text-ink-4 sm:inline-flex">
              <Command className="h-2.5 w-2.5" />K
            </span>
          </div>

          <PeriodPicker variant="topbar" />

          <button className="hidden items-center gap-1.5 rounded-lg border border-border bg-surface px-2.5 py-2 text-[12px] font-medium text-foreground transition-colors hover:border-primary hover:text-primary md:inline-flex">
            <Sparkles className="h-3.5 w-3.5 text-primary" />
            Assistente
          </button>

          <button className="flex h-9 w-9 items-center justify-center rounded-lg text-ink-3 transition-colors hover:bg-secondary hover:text-foreground">
            <HelpCircle className="h-4 w-4" />
          </button>
          <button className="relative flex h-9 w-9 items-center justify-center rounded-lg text-ink-3 transition-colors hover:bg-secondary hover:text-foreground">
            <Bell className="h-4 w-4" />
            <span className="absolute top-2 right-2 h-1.5 w-1.5 rounded-full bg-destructive ring-2 ring-background" />
          </button>
          <div className="h-7 w-px bg-border" />
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-[#1D4ED8] to-[#0B1B3B] font-display text-[11px] font-bold text-white">
              DA
            </div>
          </div>
        </header>

        <main className="flex min-w-0 flex-1 flex-col">{children}</main>
      </div>
    </div>
  );
}

export function PageBody({ children }: { children: React.ReactNode }) {
  const path = useRouterState({ select: (s) => s.location.pathname });
  return (
    <div key={path} className="bv-page-enter w-full px-6 pb-16 pt-8 lg:px-10">
      {children}
    </div>
  );
}


export function SectionCard({
  title,
  icon,
  description,
  actions,
  children,
  noPadding = false,
}: {
  title?: string;
  icon?: React.ReactNode;
  description?: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
  noPadding?: boolean;
}) {
  return (
    <section className="grid-shell">
      {(title || actions) && (
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-5 py-4">
          <div className="flex items-center gap-3">
            {icon && (
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary-soft text-primary-deep">
                {icon}
              </div>
            )}
            <div>
              {title && (
                <h2 className="font-display text-[14px] font-semibold tracking-tight text-foreground">
                  {title}
                </h2>
              )}
              {description && (
                <p className="mt-0.5 text-xs text-muted-foreground">{description}</p>
              )}
            </div>
          </div>
          {actions && <div className="flex items-center gap-2">{actions}</div>}
        </header>
      )}
      <div className={noPadding ? "" : "p-5"}>{children}</div>
    </section>
  );
}
