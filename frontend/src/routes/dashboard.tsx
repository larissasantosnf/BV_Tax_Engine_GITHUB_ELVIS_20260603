import { createFileRoute, Link } from "@tanstack/react-router";
import {
  ArrowUpRight,
  ArrowRight,
  CheckCircle2,
  Clock,
  AlertTriangle,
  TrendingUp,
  TrendingDown,
  FileSpreadsheet,
  ShieldCheck,
  Upload,
  PlayCircle,
  Activity,
  Calendar,
  Users,
  Sparkles,
  Gauge,
  ShieldAlert,
  Info,
} from "lucide-react";
import { AppShell, PageBody } from "@/components/bv/AppShell";
import { dashboardStatus, sheetIndex } from "@/lib/mock-data";
import { usePeriod } from "@/lib/period-context";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/dashboard")({
  head: () => ({
    meta: [
      { title: "Dashboard — Apuração Fiscal BV" },
      { name: "description", content: "Visão executiva do fechamento fiscal" },
    ],
  }),
  component: Dashboard,
});

const PIPELINE = [
  { n: 1, label: "Balancete", note: "Insumos carregados", status: "done" as const },
  { n: 2, label: "LAIR / LEAD", note: "Validação cruzada", status: "current" as const },
  { n: 3, label: "IRPJ / CSLL", note: "Memória de cálculo", status: "todo" as const },
  { n: 4, label: "PIS / COFINS", note: "Pacote de exportação", status: "todo" as const },
];

const ALERTS = [
  {
    n: "01",
    grav: "Bloqueante",
    title: "3 contas em divergência no LEAD",
    desc: "Créditos tributários com diferença vs. balancete contábil.",
    to: "/sheets/lead",
    tone: "danger" as const,
    icon: AlertTriangle,
  },
  {
    n: "02",
    grav: "Atenção",
    title: "PTAX de fechamento pendente",
    desc: "Necessária para apuração de ANT-IRCS e ajustes em moeda.",
    to: "/upload",
    tone: "warning" as const,
    icon: Clock,
  },
  {
    n: "03",
    grav: "Informativo",
    title: "12 contas novas detectadas",
    desc: "Plano de contas teve novas entradas — revisar classificação.",
    to: "/plano-contas",
    tone: "info" as const,
    icon: Sparkles,
  },
];

const ACTIVITY = [
  { who: "D. Alves", action: "carregou balancete consolidado", time: "há 12 min", tag: "upload" },
  { who: "Sistema", action: "validou LAIR · 14 linhas conciliadas", time: "há 38 min", tag: "ok" },
  { who: "M. Tavares", action: "ajustou tratamento da conta 188255", time: "há 1 h", tag: "edit" },
  { who: "Sistema", action: "detectou divergência no LEAD", time: "há 2 h", tag: "alert" },
  { who: "R. Bueno", action: "aprovou simulação preliminar", time: "ontem · 18:42", tag: "ok" },
];

const SUMMARY = [
  { tributo: "IRPJ", base: "450.076.198,90", aliq: "25%", apurado: "112.519.049,73", trend: "up" as const },
  { tributo: "CSLL", base: "450.076.198,90", aliq: "20%", apurado: "90.015.239,78", trend: "up" as const },
  { tributo: "PIS", base: "24.274.844.282", aliq: "0,65%", apurado: "157.786.488", trend: "down" as const },
  { tributo: "COFINS", base: "24.274.844.282", aliq: "4%", apurado: "970.993.771", trend: "down" as const },
  { tributo: "ISS", base: "—", aliq: "5%", apurado: "Aguardando", trend: "flat" as const },
];

function Dashboard() {
  const s = dashboardStatus;
  const period = usePeriod();
  const progresso = 38;

  return (
    <AppShell>
      <PageBody>
        {/* HEADER */}
        <section className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.18em] text-slate-400">
              <Calendar className="h-3 w-3" />
              Apuração · {period.label}
              <span className="mx-1 h-1 w-1 rounded-full bg-slate-300" />
              <span className="text-blue-600">Em andamento</span>
            </div>
            <h1 className="mt-2 font-display text-[26px] font-bold tracking-tight text-slate-900">
              Sistema de Apuração Tributária{" "}
              <span className="font-extrabold text-[#1D4ED8]">Automatizada</span>.
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-slate-500">
              Apuração consolidada, validações automáticas e exportação fiscal em um único
              workspace. Fechamento {period.fechamento}.
            </p>
          </div>

          <div className="flex items-center gap-3">
            <Link
              to="/upload"
              className="inline-flex items-center gap-1.5 rounded-md border border-[#1D4ED8] px-4 py-2 text-xs font-semibold text-[#1D4ED8] transition-colors hover:bg-[#DBEAFE]"
            >
              <Upload className="h-3.5 w-3.5" />
              Carregar insumos
            </Link>
            <Link
              to="/simulacao"
              className="inline-flex items-center gap-1.5 rounded-md bg-[#1D4ED8] px-4 py-2 text-xs font-semibold text-white shadow-sm transition-colors hover:bg-[#1E40AF]"
            >
              <PlayCircle className="h-3.5 w-3.5" />
              Nova apuração
            </Link>
          </div>
        </section>

        {/* KPI ROW */}
        <section className="mt-6 grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">
          <KpiCard
            label="Sheets monitoradas"
            value="19"
            chip="+2 mês"
            chipTone="info"
            footer={<MiniBars values={[2, 4, 6, 5, 7, 6]} highlight={[2, 3]} />}
          />
          <KpiCard
            label="Etapas concluídas"
            value="1 / 4"
            icon={<CheckCircle2 className="h-4 w-4 text-blue-600" />}
            footer={
              <div className="text-xs text-slate-400">Próxima: LAIR / LEAD</div>
            }
          />
          <KpiCard
            label="Pendências críticas"
            value={String(s.pendencias)}
            chip="-3 vs. mar"
            chipTone="success"
            footer={
              <div className="flex items-center gap-1 text-xs text-slate-400">
                <span className="h-1.5 w-1.5 rounded-full bg-rose-500" />
                <span>{s.pendencias} sheets em NOK</span>
              </div>
            }
          />
          <KpiCard
            label="Conformidade BV"
            value="100%"
            footer={
              <div className="flex gap-0.5">
                {Array.from({ length: 12 }).map((_, i) => (
                  <div
                    key={i}
                    className={cn(
                      "h-3 w-1 rounded-full",
                      i < 11 ? "bg-blue-500" : "bg-slate-200",
                    )}
                  />
                ))}
              </div>
            }
            chip="AA+"
            chipTone="success"
          />
        </section>

        {/* PIPELINE + ALERTS */}
        <section className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Pipeline */}
          <div className="overflow-hidden rounded-lg border border-slate-200 bg-white shadow-[0_2px_10px_rgba(0,0,0,0.03)] lg:col-span-8">
            <header className="flex items-center justify-between border-b border-slate-100 bg-slate-50/50 p-5">
              <h3 className="flex items-center gap-2 text-sm font-bold text-slate-800">
                <Activity className="h-4 w-4 text-[#1D4ED8]" />
                Apuração consolidada
              </h3>
              <div className="flex items-center gap-3">
                <span className="font-mono text-[10px] uppercase tracking-widest text-slate-400">
                  Pipeline · {progresso}%
                </span>
                <div className="h-1.5 w-32 overflow-hidden rounded-full bg-slate-100">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-[#1D4ED8] to-[#3B82F6]"
                    style={{ width: `${progresso}%` }}
                  />
                </div>
              </div>
            </header>

            <div className="p-6">
              <div className="mb-6 flex items-start justify-between">
                {PIPELINE.map((step, idx) => (
                  <div key={step.n} className="flex flex-1 items-start">
                    <div className="relative z-10 flex flex-col items-center gap-2">
                      <div
                        className={cn(
                          "flex h-9 w-9 items-center justify-center rounded-full text-xs font-bold transition-all",
                          step.status === "done" &&
                            "bg-blue-500 text-white ring-4 ring-blue-50",
                          step.status === "current" &&
                            "bg-[#1D4ED8] text-white ring-4 ring-[#DBEAFE] shadow-[0_0_0_8px_rgba(0,71,187,0.06)]",
                          step.status === "todo" && "bg-slate-100 text-slate-400",
                        )}
                      >
                        {step.status === "done" ? (
                          <CheckCircle2 className="h-4 w-4" />
                        ) : (
                          step.n
                        )}
                      </div>
                      <div className="text-center">
                        <div className="whitespace-nowrap text-[11px] font-bold text-slate-700">
                          {step.label}
                        </div>
                        <div className="mt-0.5 whitespace-nowrap text-[10px] text-slate-400">
                          {step.note}
                        </div>
                      </div>
                    </div>
                    {idx < PIPELINE.length - 1 && (
                      <div
                        className={cn(
                          "mx-2 mt-[18px] h-0.5 flex-1",
                          step.status === "done" ? "bg-blue-200" : "bg-slate-100",
                        )}
                      />
                    )}
                  </div>
                ))}
              </div>

              <div className="grid grid-cols-1 gap-3 rounded-md border border-dashed border-slate-200 bg-slate-50 p-4 sm:grid-cols-3">
                <Stat label="Linhas conciliadas" value="2.066" delta="+412" />
                <Stat label="Contas tratadas" value="78 / 90" delta="86%" />
                <Stat label="Tempo médio etapa" value="2h 14m" delta="-18%" tone="success" />
              </div>

              {/* Progresso por tributo */}
              <div className="mt-5 rounded-md border border-slate-200 bg-white p-4">
                <div className="mb-3 flex items-center justify-between">
                  <h4 className="text-[11px] font-bold uppercase tracking-widest text-slate-500">
                    Progresso por tributo
                  </h4>
                  <span className="font-mono text-[10px] uppercase tracking-widest text-slate-400">
                    Abr · 2026
                  </span>
                </div>
                <ul className="space-y-2.5">
                  {[
                    { t: "PIS / COFINS", p: 92, status: "ok" as const, note: "Pronto p/ exportação" },
                    { t: "IRPJ", p: 68, status: "current" as const, note: "Memória de cálculo" },
                    { t: "CSLL", p: 64, status: "current" as const, note: "Memória de cálculo" },
                    { t: "ISS", p: 41, status: "warn" as const, note: "3 contas em divergência" },
                    { t: "IOF", p: 12, status: "todo" as const, note: "Aguardando insumos" },
                  ].map((row) => {
                    const tone =
                      row.status === "ok"
                        ? "bg-blue-500"
                        : row.status === "warn"
                          ? "bg-amber-500"
                          : row.status === "current"
                            ? "bg-[#1D4ED8]"
                            : "bg-slate-300";
                    const dot =
                      row.status === "ok"
                        ? "bg-blue-500"
                        : row.status === "warn"
                          ? "bg-amber-500"
                          : row.status === "current"
                            ? "bg-[#1D4ED8]"
                            : "bg-slate-300";
                    return (
                      <li key={row.t} className="grid grid-cols-12 items-center gap-3 text-xs">
                        <div className="col-span-3 flex items-center gap-2">
                          <span className={cn("h-1.5 w-1.5 rounded-full", dot)} />
                          <span className="font-bold text-slate-800">{row.t}</span>
                        </div>
                        <div className="col-span-6 flex items-center gap-3">
                          <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-100">
                            <div
                              className={cn("h-full rounded-full transition-all", tone)}
                              style={{ width: `${row.p}%` }}
                            />
                          </div>
                          <span className="w-9 text-right font-mono text-[11px] font-bold tabular-nums text-slate-700">
                            {row.p}%
                          </span>
                        </div>
                        <div className="col-span-3 truncate text-right text-[10.5px] text-slate-500">
                          {row.note}
                        </div>
                      </li>
                    );
                  })}
                </ul>
              </div>
            </div>
          </div>

          {/* Painel de saúde do sistema */}
          <div className="flex flex-col gap-5 lg:col-span-4">
            {/* Score card */}
            <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-[0_2px_10px_rgba(0,0,0,0.03)]">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">
                    Saúde do Sistema
                  </p>
                  <div className="mt-2 flex items-baseline gap-2">
                    <span className="text-[40px] font-bold leading-none tracking-tighter text-slate-900">
                      87
                    </span>
                    <span className="text-sm font-medium text-slate-400">/ 100</span>
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    2 itens requerem atenção
                  </p>
                </div>
                <div className="relative flex h-20 w-20 items-center justify-center">
                  <svg className="h-full w-full -rotate-90" viewBox="0 0 36 36">
                    <path
                      className="text-slate-100"
                      d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="3"
                    />
                    <path
                      className="text-blue-500"
                      d="M18 2.0845 a 15.9155 15.9155 0 1 1 0 31.831 a 15.9155 15.9155 0 1 1 1 -31.831"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="3"
                      strokeDasharray="87, 100"
                      strokeLinecap="round"
                    />
                  </svg>
                  <Gauge className="absolute h-6 w-6 text-slate-300" />
                </div>
              </div>
              <div className="mt-4 grid grid-cols-3 gap-2">
                <div className="rounded-lg bg-blue-50 p-2 text-center">
                  <p className="text-lg font-bold text-blue-700">14</p>
                  <p className="text-[9px] font-bold uppercase tracking-wider text-blue-600/70">OK</p>
                </div>
                <div className="rounded-lg bg-amber-50 p-2 text-center">
                  <p className="text-lg font-bold text-amber-700">2</p>
                  <p className="text-[9px] font-bold uppercase tracking-wider text-amber-600/70">Atenção</p>
                </div>
                <div className="rounded-lg bg-rose-50 p-2 text-center">
                  <p className="text-lg font-bold text-rose-700">1</p>
                  <p className="text-[9px] font-bold uppercase tracking-wider text-rose-600/70">Crítico</p>
                </div>
              </div>
            </div>

            {/* Alertas refinados */}
            <div className="flex-1 rounded-xl border border-slate-200 bg-white p-5 shadow-[0_2px_10px_rgba(0,0,0,0.03)]">
              <header className="mb-4 flex items-baseline justify-between">
                <h3 className="flex items-center gap-2 text-sm font-bold text-slate-800">
                  <ShieldAlert className="h-4 w-4 text-rose-500" />
                  Riscos identificados
                </h3>
                <span className="font-mono text-[10px] uppercase tracking-widest text-slate-400">
                  {ALERTS.length} itens
                </span>
              </header>
              <div className="space-y-3">
                {ALERTS.map((a) => {
                  const Icon = a.icon;
                  return (
                    <Link
                      key={a.n}
                      to={a.to}
                      className="group flex items-start gap-3 rounded-lg border border-slate-100 p-3 transition-all hover:border-slate-200 hover:bg-slate-50/50 hover:shadow-sm"
                    >
                      <span
                        className={cn(
                          "flex h-8 w-8 shrink-0 items-center justify-center rounded-lg",
                          a.tone === "danger" && "bg-rose-50 text-rose-600",
                          a.tone === "warning" && "bg-amber-50 text-amber-600",
                          a.tone === "info" && "bg-[#DBEAFE] text-[#1D4ED8]",
                        )}
                      >
                        <Icon className="h-4 w-4" />
                      </span>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2">
                          <span className="text-[12.5px] font-semibold tracking-tight text-slate-800">
                            {a.title}
                          </span>
                        </div>
                        <p className="mt-0.5 text-[11px] leading-snug text-slate-500">
                          {a.desc}
                        </p>
                        <div className="mt-1.5 flex items-center gap-2">
                          <span
                            className={cn(
                              "rounded-full px-2 py-0.5 font-mono text-[9px] font-bold uppercase tracking-wider",
                              a.tone === "danger" && "bg-rose-50 text-rose-600",
                              a.tone === "warning" && "bg-amber-50 text-amber-600",
                              a.tone === "info" && "bg-[#DBEAFE] text-[#1D4ED8]",
                            )}
                          >
                            {a.grav}
                          </span>
                          <span className="text-[10px] text-slate-400 opacity-0 transition-opacity group-hover:opacity-100">
                            Ver detalhes →
                          </span>
                        </div>
                      </div>
                    </Link>
                  );
                })}
              </div>
            </div>
          </div>
        </section>

        {/* SHEETS TABLE + SIDE STACK */}
        <section className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Sheets table */}
          <div className="overflow-hidden rounded-lg border border-slate-200 bg-white shadow-[0_2px_10px_rgba(0,0,0,0.03)] lg:col-span-8">
            <header className="flex items-center justify-between border-b border-slate-100 bg-slate-50/50 p-5">
              <h3 className="flex items-center gap-2 text-sm font-bold text-slate-800">
                <FileSpreadsheet className="h-4 w-4 text-[#1D4ED8]" />
                Sheets fiscais · status atual
              </h3>
              <Link
                to="/simulacao"
                className="inline-flex items-center gap-1 text-[11px] font-semibold uppercase tracking-wider text-[#1D4ED8] hover:underline"
              >
                Ver simulação
                <ArrowRight className="h-3 w-3" />
              </Link>
            </header>
            <table className="w-full text-left">
              <thead>
                <tr className="border-b border-slate-100 text-[10px] font-bold uppercase tracking-widest text-slate-400">
                  <th className="px-5 py-3">Sheet</th>
                  <th className="px-5 py-3">Descrição</th>
                  <th className="px-5 py-3 text-right tabular">Linhas</th>
                  <th className="px-5 py-3 text-right tabular">NOK</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-50">
                {sheetIndex.map((sh) => (
                  <tr key={sh.key} className="text-[12.5px] text-slate-700 transition-colors hover:bg-slate-50/50">
                    <td className="px-5 py-3 font-bold tracking-tight text-slate-900">
                      {sh.title}
                    </td>
                    <td className="px-5 py-3 text-slate-500">{sh.subtitle}</td>
                    <td className="px-5 py-3 text-right font-mono tabular text-slate-700">
                      {sh.linhas.toLocaleString("pt-BR")}
                    </td>
                    <td
                      className={cn(
                        "px-5 py-3 text-right font-mono tabular",
                        sh.nok ? "font-bold text-rose-600" : "text-slate-300",
                      )}
                    >
                      {sh.nok ?? "—"}
                    </td>
                    <td className="px-5 py-3">
                      <StatusPill status={sh.status} />
                    </td>
                    <td className="px-5 py-3 text-right">
                      <Link
                        to={sh.to}
                        className="inline-flex h-7 w-7 items-center justify-center rounded-md text-slate-400 transition-colors hover:bg-[#DBEAFE] hover:text-[#1D4ED8]"
                      >
                        <ArrowUpRight className="h-3.5 w-3.5" />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Side stack */}
          <div className="space-y-6 lg:col-span-4">
            {/* Activity */}
            <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-[0_2px_10px_rgba(0,0,0,0.03)]">
              <header className="mb-4 flex items-baseline justify-between">
                <h3 className="flex items-center gap-2 text-sm font-bold text-slate-800">
                  <Users className="h-4 w-4 text-[#1D4ED8]" />
                  Atividade recente
                </h3>
                <span className="font-mono text-[10px] uppercase tracking-widest text-slate-400">
                  Live
                </span>
              </header>
              <ul className="space-y-3">
                {ACTIVITY.map((it, i) => (
                  <li key={i} className="flex gap-3 text-[12px]">
                    <div className="relative mt-1">
                      <span
                        className={cn(
                          "block h-2 w-2 rounded-full",
                          it.tag === "ok" && "bg-blue-500",
                          it.tag === "alert" && "bg-rose-500",
                          it.tag === "edit" && "bg-amber-500",
                          it.tag === "upload" && "bg-[#1D4ED8]",
                        )}
                      />
                      {i < ACTIVITY.length - 1 && (
                        <span className="absolute left-1/2 top-3 h-6 w-px -translate-x-1/2 bg-slate-200" />
                      )}
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="leading-snug text-slate-700">
                        <span className="font-semibold text-slate-900">{it.who}</span>{" "}
                        <span className="text-slate-500">{it.action}</span>
                      </div>
                      <div className="mt-0.5 font-mono text-[10px] uppercase tracking-wider text-slate-400">
                        {it.time}
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
            </div>

            {/* Saúde das sheets */}
            <div className="rounded-lg border border-border bg-surface p-5 shadow-[var(--shadow-card)]">
              <header className="mb-4 flex items-baseline justify-between">
                <h3 className="flex items-center gap-2 text-sm font-bold text-foreground">
                  <Gauge className="h-4 w-4 text-primary-deep" />
                  Saúde da apuração
                </h3>
                <span className="font-mono text-[10px] uppercase tracking-widest text-muted-foreground">
                  Conciliação por sheet
                </span>
              </header>
              <ul className="space-y-2.5">
                {[
                  { sheet: "Check PDD", to: "/sheets/check-pdd", pct: 100, ok: 412, nok: 0, tone: "ok" as const },
                  { sheet: "LAIR", to: "/sheets/lair", pct: 96, ok: 84, nok: 3, tone: "warn" as const },
                  { sheet: "LEAD", to: "/sheets/lead", pct: 88, ok: 51, nok: 7, tone: "alert" as const },
                  { sheet: "LALUR", to: "/sheets/lalur", pct: 72, ok: 1782, nok: 30, tone: "alert" as const },
                  { sheet: "ISS", to: "/sheets/iss", pct: 100, ok: 138, nok: 0, tone: "ok" as const },
                ].map((v) => (
                  <Link
                    key={v.sheet}
                    to={v.to}
                    className="group flex items-center gap-3 rounded-md border border-border/60 px-3 py-2 transition-colors hover:border-border hover:bg-muted/40"
                  >
                    <div className="flex min-w-0 flex-1 flex-col gap-1.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate text-xs font-bold text-foreground">{v.sheet}</span>
                        <span className="font-mono text-[10px] tabular-nums text-muted-foreground">
                          {v.ok}<span className="opacity-60"> ok</span>
                          {v.nok > 0 && (
                            <span className={cn(
                              "ml-1.5",
                              v.tone === "alert" && "text-destructive",
                              v.tone === "warn" && "text-warning-foreground",
                            )}>
                              · {v.nok} nok
                            </span>
                          )}
                        </span>
                      </div>
                      <div className="h-1 w-full overflow-hidden rounded-full bg-muted">
                        <div
                          className={cn(
                            "h-full rounded-full transition-all",
                            v.tone === "ok" && "bg-success",
                            v.tone === "warn" && "bg-warning",
                            v.tone === "alert" && "bg-destructive",
                          )}
                          style={{ width: `${v.pct}%` }}
                        />
                      </div>
                    </div>
                    <span className="font-mono text-[11px] font-semibold tabular-nums text-foreground">
                      {v.pct}%
                    </span>
                    <ArrowRight className="h-3 w-3 flex-none text-ink-5 transition-transform group-hover:translate-x-0.5 group-hover:text-foreground" />
                  </Link>
                ))}
              </ul>
            </div>

          </div>
        </section>

        {/* SUMMARY BY TRIBUTO */}
        <section className="mt-6 overflow-hidden rounded-lg border border-slate-200 bg-white shadow-[0_2px_10px_rgba(0,0,0,0.03)]">
          <header className="flex items-center justify-between border-b border-slate-100 bg-slate-50/50 p-5">
            <h3 className="flex items-center gap-2 text-sm font-bold text-slate-800">
              <TrendingUp className="h-4 w-4 text-[#1D4ED8]" />
              Resumo por tributo · estimativa
            </h3>
            <span className="font-mono text-[10px] uppercase tracking-widest text-slate-400">
              R$ · BRL
            </span>
          </header>
          <table className="w-full text-left">
            <thead>
              <tr className="border-b border-slate-100 text-[10px] font-bold uppercase tracking-widest text-slate-400">
                <th className="px-5 py-3">Tributo</th>
                <th className="px-5 py-3 text-right tabular">Base de cálculo</th>
                <th className="px-5 py-3 text-right">Alíquota</th>
                <th className="px-5 py-3 text-right tabular">Apurado (R$)</th>
                <th className="px-5 py-3 text-right">vs. mês ant.</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-50">
              {SUMMARY.map((r) => (
                <tr key={r.tributo} className="text-[12.5px] text-slate-700 transition-colors hover:bg-slate-50/50">
                  <td className="px-5 py-3 font-bold text-slate-900">{r.tributo}</td>
                  <td className="px-5 py-3 text-right font-mono tabular text-slate-600">
                    {r.base}
                  </td>
                  <td className="px-5 py-3 text-right text-slate-600">{r.aliq}</td>
                  <td className="px-5 py-3 text-right font-mono tabular font-semibold text-slate-900">
                    {r.apurado}
                  </td>
                  <td className="px-5 py-3 text-right">
                    {r.trend === "up" && (
                      <span className="inline-flex items-center gap-1 font-mono text-[11px] text-blue-600">
                        <TrendingUp className="h-3 w-3" /> +6,9%
                      </span>
                    )}
                    {r.trend === "down" && (
                      <span className="inline-flex items-center gap-1 font-mono text-[11px] text-rose-600">
                        <TrendingDown className="h-3 w-3" /> -2,1%
                      </span>
                    )}
                    {r.trend === "flat" && (
                      <span className="font-mono text-[11px] text-slate-400">—</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <p className="mt-6 font-mono text-[10px] uppercase tracking-widest text-slate-400">
          Período {period.short} · Fechamento {period.fechamento} · Export bloqueado até validação completa
        </p>
      </PageBody>
    </AppShell>
  );
}

/* ============== components ============== */

function KpiCard({
  label,
  value,
  chip,
  chipTone = "info",
  icon,
  footer,
}: {
  label: string;
  value: string;
  chip?: string;
  chipTone?: "info" | "success" | "danger";
  icon?: React.ReactNode;
  footer?: React.ReactNode;
}) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-[0_2px_4px_rgba(0,0,0,0.02)]">
      <div className="mb-2 flex items-center justify-between">
        <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">
          {label}
        </p>
        {chip && (
          <span
            className={cn(
              "rounded px-1.5 py-0.5 text-[10px] font-bold",
              chipTone === "info" && "bg-[#DBEAFE] text-blue-600",
              chipTone === "success" && "bg-blue-50 text-blue-600",
              chipTone === "danger" && "bg-rose-50 text-rose-600",
            )}
          >
            {chip}
          </span>
        )}
        {icon}
      </div>
      <div className="flex items-end justify-between gap-3">
        <span className="text-[34px] font-bold leading-none tracking-tighter text-slate-900 tabular">
          {value}
        </span>
        <div className="pb-1">{footer}</div>
      </div>
    </div>
  );
}

function MiniBars({ values, highlight = [] }: { values: number[]; highlight?: number[] }) {
  const max = Math.max(...values);
  return (
    <div className="flex h-8 w-24 items-end gap-1 rounded-sm bg-slate-50 p-1">
      {values.map((v, i) => (
        <div
          key={i}
          className={cn(
            "flex-1 rounded-[1px]",
            highlight.includes(i) ? "bg-[#1D4ED8]" : "bg-slate-200",
          )}
          style={{ height: `${(v / max) * 100}%` }}
        />
      ))}
    </div>
  );
}

function Stat({
  label,
  value,
  delta,
  tone = "info",
}: {
  label: string;
  value: string;
  delta?: string;
  tone?: "info" | "success";
}) {
  return (
    <div>
      <div className="font-mono text-[10px] uppercase tracking-widest text-slate-400">
        {label}
      </div>
      <div className="mt-1 flex items-baseline gap-2">
        <span className="text-[18px] font-bold tracking-tight text-slate-900 tabular">
          {value}
        </span>
        {delta && (
          <span
            className={cn(
              "font-mono text-[10px] font-semibold",
              tone === "success" ? "text-blue-600" : "text-[#1D4ED8]",
            )}
          >
            {delta}
          </span>
        )}
      </div>
    </div>
  );
}

function StatusPill({ status }: { status: "ok" | "alert" | "pending" }) {
  if (status === "ok")
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-blue-50 px-2 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider text-blue-700">
        <span className="h-1.5 w-1.5 rounded-full bg-blue-500" />
        Conciliado
      </span>
    );
  if (status === "alert")
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider text-rose-700">
        <span className="h-1.5 w-1.5 rounded-full bg-rose-500" />
        Divergente
      </span>
    );
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider text-slate-500">
      <span className="h-1.5 w-1.5 rounded-full bg-slate-400" />
      Pendente
    </span>
  );
}
