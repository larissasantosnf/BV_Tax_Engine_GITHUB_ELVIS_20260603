import { createFileRoute, Link } from "@tanstack/react-router";
import { useEffect, useMemo, useState } from "react";
import {
  PlayCircle,
  RefreshCw,
  Lock,
  ArrowRight,
  CheckCircle2,
  AlertTriangle,
  AlertCircle,
  ListChecks,
  Cog,
} from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { StatusChip } from "@/components/bv/Badges";
import {
  api,
  readDetection,
  type Detection,
  type SimulationResult,
  type SimulationSheet,
  type Treatment,
  type UiSummary,
} from "@/lib/flask-api";
import { useSession } from "@/lib/session-context";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/simulacao")({
  head: () => ({ meta: [{ title: "Simulação — BV Tax Engine" }] }),
  component: Simulacao,
});

interface Readiness {
  base: boolean;
  balancete: boolean;
  crossed: boolean;
  treated: boolean;
  ok: boolean;
  pendingLeft: number;
}

const SHEET_ROUTE_MAP: Record<string, string> = {
  "01": "/sheets/balancete",
  "02": "/sheets/balancete",
  Balancete: "/sheets/balancete",
  AA: "/sheets/aa",
  LAIR: "/sheets/lair",
  Lead: "/sheets/lead",
  LEAD: "/sheets/lead",
  "Check PDD": "/sheets/check-pdd",
  CheckPDD: "/sheets/check-pdd",
  ISS: "/sheets/iss",
  LALUR: "/sheets/lalur",
  "P&C": "/sheets/pc",
  PC: "/sheets/pc",
  "P&C PGTO": "/sheets/pc-pgto",
  PCPGTO: "/sheets/pc-pgto",
  "P&C-PGTO": "/sheets/pc-pgto",
  Cessão: "/sheets/cessao",
  Cessao: "/sheets/cessao",
  CT: "/sheets/ct",
  OFD: "/sheets/ofd",
  Goodwill: "/sheets/goodwill",
  "EST-IRCS": "/sheets/est-ircs",
  CONT: "/sheets/cont",
  VC1: "/sheets/vc1-vc2",
  VC2: "/sheets/vc1-vc2",
  PREV: "/sheets/prev",
  "ANT-IRCS": "/sheets/ant-ircs",
  IRPJ: "/sheets/irpj",
  CSLL: "/sheets/csll",
};

function routeForSheet(name: string, key?: string): string {
  return (
    SHEET_ROUTE_MAP[name] ??
    (key ? SHEET_ROUTE_MAP[key] : undefined) ??
    `/sheets/${(key ?? name).toString().toLowerCase()}`
  );
}

function titleForSheet(name: string, key?: string, title?: string): string {
  if (name === "01" || name === "02" || key === "01" || key === "02") {
    return `Balancete (${name || key})`;
  }
  return title ?? name;
}

function computeReadiness(
  summary: UiSummary | null,
  detection: Detection | null,
  treatments: Treatment[],
): Readiness {
  const base = !!summary?.uploads?.base;
  const balancete = !!summary?.uploads?.balancete;
  const st = summary?.status;
  const crossed =
    st === "crossed" || st === "treated" || st === "simulated" || !!detection;
  const total = detection?.pending_accounts?.length ?? 0;
  const handledAccounts = new Set(treatments.filter((t) => t.destination).map((t) => t.account));
  const pendingLeft = (detection?.pending_accounts ?? []).filter(
    (p) => !handledAccounts.has(p.account),
  ).length;
  const treated = crossed && pendingLeft === 0;
  return {
    base,
    balancete,
    crossed,
    treated,
    pendingLeft,
    ok: base && balancete && crossed && treated,
  };
}

function Simulacao() {
  const { ensureSession } = useSession();
  const [summary, setSummary] = useState<UiSummary | null>(null);
  const [detection, setDetection] = useState<Detection | null>(null);
  const [treatments, setTreatments] = useState<Treatment[]>([]);
  const [result, setResult] = useState<SimulationResult | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [finishedAt, setFinishedAt] = useState<string | null>(null);

  const loadAll = async () => {
    const sid = await ensureSession();
    const [s, t] = await Promise.all([api.uiSummary(sid), api.treatments(sid)]);
    setSummary(s);
    setTreatments((t as { treatments?: Treatment[] })?.treatments ?? []);
    setDetection(readDetection());
  };

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        await loadAll();
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : String(e));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const readiness = useMemo(
    () => computeReadiness(summary, detection, treatments),
    [summary, detection, treatments],
  );

  const handleRun = async () => {
    if (!readiness.ok) return;
    setError(null);
    setRunning(true);
    try {
      const sid = await ensureSession();
      const sim = await api.simulate(sid);
      setResult(sim);
      setFinishedAt(sim.finished_at ?? new Date().toISOString());
      // refresca progresso/status global
      try {
        const s = await api.uiSummary(sid);
        setSummary(s);
      } catch {
        /* noop */
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setRunning(false);
    }
  };

  const normalizeSheets = (
    src: SimulationSheet[] | Record<string, SimulationSheet> | undefined,
  ): SimulationSheet[] => {
    if (!src) return [];
    const entries = Array.isArray(src)
      ? src.map((s, i) => [s.key ?? s.name ?? String(i), s] as const)
      : Object.entries(src);
    return entries.map(([key, raw]) => {
      const v = raw as Record<string, unknown>;
      const sheetName =
        (v.sheet_name as string) ?? (v.name as string) ?? (v.title as string) ?? key;
      const rowsAfter = v.rows_after as number | undefined;
      const rowsBefore = v.rows_before as number | undefined;
      const rows = (v.rows as number | undefined) ?? rowsAfter ?? rowsBefore ?? 0;
      const rawStatus = String(v.status ?? "").toUpperCase();
      let status: string = (v.status as string) ?? "pending";
      if (rawStatus === "SIMULATED" || rawStatus === "OK") status = "ok";
      else if (rawStatus === "PARTIAL" || rawStatus === "ALERT" || rawStatus === "NOK")
        status = "alert";
      else if (rawStatus === "NOT_ACTIVE" || rawStatus === "INACTIVE")
        status = "inactive";
      else if (rawStatus === "PENDING" || rawStatus === "") status = "pending";
      const route = routeForSheet(sheetName, key);
      return {
        ...(v as SimulationSheet),
        key,
        name: sheetName,
        title: titleForSheet(sheetName, key, v.title as string | undefined),
        rows,
        status,
        to: route,
      };
    });
  };
  // Prefere ui-summary.sheets após o refresh (estado consolidado do backend);
  // cai para o retorno imediato de simulate() enquanto o refresh não veio.
  const summarySheets = normalizeSheets(
    summary?.sheets as SimulationSheet[] | Record<string, SimulationSheet> | undefined,
  );
  const resultSheets = normalizeSheets(result?.sheets);
  const sheets: SimulationSheet[] = (summarySheets.length > 0 ? summarySheets : resultSheets)
    .filter((s) => s.status !== "inactive");
  const alerts = (result?.alerts ?? summary?.alerts ?? []) as {
    tone?: string;
    title?: string;
    detail?: string;
    label?: string;
    sheet?: string;
  }[];
  const pendencies = result?.pendencies ?? [];
  const divergences = result?.divergences ?? [];
  const manualInputs =
    result?.manual_inputs ??
    (summary?.manual_inputs as { label: string; value?: string | number; sheet?: string }[] | undefined) ??
    [];
  const engines = result?.engines ?? [];

  const requirements: { label: string; ok: boolean; hint?: string }[] = [
    { label: "Apuração anterior carregada", ok: readiness.base, hint: "/upload" },
    { label: "Balancete carregado", ok: readiness.balancete, hint: "/upload" },
    { label: "Cruzamento concluído", ok: readiness.crossed, hint: "/upload" },
    {
      label: "Tratamento de contas finalizado",
      ok: readiness.treated,
      hint: readiness.pendingLeft > 0 ? `${readiness.pendingLeft} pendente(s)` : undefined,
    },
  ];

  return (
    <AppShell>
      <CorporateHeader
        subtitle="Execução da simulação tributária — apuração end-to-end"
        periodo={summary?.period?.label ?? "—"}
        fechamento={summary?.period?.fechamento ?? "—"}
        actions={
          <button
            onClick={handleRun}
            disabled={running || !readiness.ok}
            className="inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary-deep disabled:opacity-50"
            title={
              !readiness.ok
                ? "Complete uploads, cruzamento e tratamento antes de simular."
                : "Rodar simulação"
            }
          >
            {running ? (
              <>
                <RefreshCw className="h-4 w-4 animate-spin" /> Simulando…
              </>
            ) : (
              <>
                <PlayCircle className="h-4 w-4" /> Rodar simulação
              </>
            )}
          </button>
        }
      />
      <PageBody>
        <div className="space-y-5">
          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800">
              <AlertCircle className="mt-0.5 h-4 w-4 flex-none" /> {error}
            </div>
          )}

          {!readiness.ok && (
            <SectionCard
              title="PRÉ-REQUISITOS"
              icon={<ListChecks className="h-4 w-4" />}
              description="A simulação só roda quando todos os itens abaixo estiverem OK."
            >
              <ul className="grid grid-cols-1 gap-2 md:grid-cols-2">
                {requirements.map((r) => (
                  <li
                    key={r.label}
                    className={cn(
                      "flex items-center justify-between rounded-lg border px-3 py-2 text-xs",
                      r.ok
                        ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                        : "border-amber-200 bg-amber-50 text-amber-900",
                    )}
                  >
                    <span className="flex items-center gap-2">
                      {r.ok ? (
                        <CheckCircle2 className="h-4 w-4" />
                      ) : (
                        <AlertTriangle className="h-4 w-4" />
                      )}
                      {r.label}
                      {r.hint && !r.ok && r.hint.startsWith("/") === false && (
                        <span className="font-mono text-[10px] uppercase tracking-wider">
                          ({r.hint})
                        </span>
                      )}
                    </span>
                    {!r.ok && r.hint?.startsWith("/") && (
                      <Link to={r.hint} className="font-medium underline">
                        resolver
                      </Link>
                    )}
                  </li>
                ))}
              </ul>
            </SectionCard>
          )}

          <SectionCard title="STATUS DA SIMULAÇÃO" icon={<PlayCircle className="h-4 w-4" />}>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
              {[
                {
                  label: "Estado",
                  val: running
                    ? "Em execução…"
                    : result
                      ? "Simulação concluída"
                      : loading
                        ? "Carregando…"
                        : "Aguardando",
                  tone: (running
                    ? "info"
                    : result
                      ? "success"
                      : "neutral") as "info" | "success" | "neutral",
                },
                {
                  label: "Última execução",
                  val: finishedAt
                    ? new Date(finishedAt).toLocaleString("pt-BR")
                    : "—",
                  tone: (finishedAt ? "info" : "neutral") as "info" | "neutral",
                },
                {
                  label: "Sheets processadas",
                  val: result ? `${sheets.length}` : "—",
                  tone: (result ? "success" : "neutral") as "success" | "neutral",
                },
                {
                  label: "Contas inseridas",
                  val:
                    result?.inserted_accounts != null
                      ? Number(result.inserted_accounts).toLocaleString("pt-BR")
                      : "—",
                  tone: (result ? "info" : "neutral") as "info" | "neutral",
                },
              ].map((c) => (
                <div key={c.label} className="rounded-xl border border-border bg-muted/40 p-4">
                  <div className="text-[11px] uppercase tracking-wider text-muted-foreground">
                    {c.label}
                  </div>
                  <div className="mt-1 flex items-center justify-between gap-2">
                    <div className="text-base font-semibold">{c.val}</div>
                    <StatusChip tone={c.tone}>
                      {c.tone === "success" ? "OK" : c.tone === "info" ? "•" : "—"}
                    </StatusChip>
                  </div>
                </div>
              ))}
            </div>

            {engines.length > 0 && (
              <div className="mt-4 flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1 text-[11px] uppercase tracking-wider text-muted-foreground">
                  <Cog className="h-3 w-3" /> Engines:
                </span>
                {engines.map((e) => (
                  <span
                    key={e}
                    className="rounded-md border border-border bg-surface px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider text-foreground"
                  >
                    {e}
                  </span>
                ))}
              </div>
            )}
          </SectionCard>

          {(alerts.length > 0 || pendencies.length > 0 || divergences.length > 0) && (
            <SectionCard
              title="ALERTAS & DIVERGÊNCIAS"
              icon={<AlertTriangle className="h-4 w-4" />}
              description="Itens detectados na simulação — clique no nome da sheet para auditar."
            >
              <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                <div>
                  <div className="mb-2 text-[10px] font-bold uppercase tracking-widest text-amber-700">
                    Alertas ({alerts.length})
                  </div>
                  <ul className="space-y-1.5 text-xs">
                    {alerts.length === 0 && <li className="text-muted-foreground">—</li>}
                    {alerts.map((a, i) => {
                      const tone = (a.tone ?? "").toLowerCase();
                      const cls =
                        tone === "danger" || tone === "error"
                          ? "border-red-200 bg-red-50 text-red-900"
                          : tone === "success"
                            ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                            : tone === "info"
                              ? "border-blue-200 bg-blue-50 text-blue-900"
                              : "border-amber-200 bg-amber-50 text-amber-900";
                      return (
                        <li key={i} className={cn("rounded-md border px-2 py-1.5", cls)}>
                          <div className="font-medium">{a.title ?? a.label ?? "Alerta"}</div>
                          {a.detail && <div className="opacity-80">{a.detail}</div>}
                        </li>
                      );
                    })}
                  </ul>
                </div>
                <div>
                  <div className="mb-2 text-[10px] font-bold uppercase tracking-widest text-slate-700">
                    Pendências ({pendencies.length})
                  </div>
                  <ul className="space-y-1.5 text-xs">
                    {pendencies.length === 0 && <li className="text-muted-foreground">—</li>}
                    {pendencies.map((p, i) => (
                      <li
                        key={i}
                        className="rounded-md border border-slate-200 bg-slate-50 px-2 py-1.5 text-slate-800"
                      >
                        {p.label}
                      </li>
                    ))}
                  </ul>
                </div>
                <div>
                  <div className="mb-2 text-[10px] font-bold uppercase tracking-widest text-red-700">
                    Divergências ({divergences.length})
                  </div>
                  <ul className="space-y-1.5 text-xs">
                    {divergences.length === 0 && <li className="text-muted-foreground">—</li>}
                    {divergences.map((d, i) => (
                      <li
                        key={i}
                        className="flex items-center justify-between rounded-md border border-red-200 bg-red-50 px-2 py-1.5 text-red-900"
                      >
                        <span>{d.label}</span>
                        {d.delta != null && (
                          <span className="font-mono tabular-nums">{String(d.delta)}</span>
                        )}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            </SectionCard>
          )}

          {manualInputs.length > 0 && (
            <SectionCard
              title="INPUTS MANUAIS APLICADOS"
              icon={<ListChecks className="h-4 w-4" />}
              description="Valores informados manualmente que afetaram a simulação."
              noPadding
            >
              <div className="overflow-x-auto">
                <table className="bv-table">
                  <thead>
                    <tr>
                      <th>Item</th>
                      <th>Sheet</th>
                      <th>Valor</th>
                    </tr>
                  </thead>
                  <tbody>
                    {manualInputs.map((m, i) => (
                      <tr key={i}>
                        <td className="font-medium">{m.label}</td>
                        <td className="code">{m.sheet ?? "—"}</td>
                        <td className="num">{String(m.value ?? "—")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </SectionCard>
          )}

          <SectionCard
            title="SHEETS EXECUTADAS"
            icon={<CheckCircle2 className="h-4 w-4" />}
            description={
              result
                ? "Cada sheet abre o viewer correspondente."
                : "Rode a simulação para listar as sheets calculadas."
            }
          >
            {sheets.length === 0 ? (
              <div className="rounded-lg border border-dashed border-border bg-muted/30 px-4 py-6 text-center text-xs text-muted-foreground">
                Nenhuma sheet processada ainda.
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
                {sheets.map((s) => {
                  const status = s.status ?? "pending";
                  const tone =
                    status === "ok"
                      ? ("success" as const)
                      : status === "alert"
                        ? ("danger" as const)
                        : ("neutral" as const);
                  const to = s.to ?? `/sheets/${(s.key ?? s.name ?? "").toString().toLowerCase()}`;
                  const inner = (
                    <div className="rounded-xl border border-border bg-surface p-4 transition-all hover:border-primary/30 hover:shadow-[var(--shadow-elevated)]">
                      <div className="flex items-center justify-between">
                        <div className="text-base font-semibold tracking-tight text-primary-deep">
                          {s.title ?? s.name ?? s.key}
                        </div>
                        <StatusChip tone={tone}>
                          {status === "ok"
                            ? "OK"
                            : status === "alert"
                              ? s.issues && s.issues > 0
                                ? `${s.issues} NOK`
                                : "Atenção"
                              : "Pendente"}
                        </StatusChip>
                      </div>
                      <div className="mt-3 flex items-center justify-between text-xs text-muted-foreground">
                        <span className="tabular">{s.rows ?? 0} linhas</span>
                        <span className="inline-flex items-center gap-1 font-medium text-primary">
                          Abrir <ArrowRight className="h-3 w-3" />
                        </span>
                      </div>
                    </div>
                  );
                  const simulated = !!result || summary?.status === "simulated";
                  return simulated ? (
                    <Link key={s.key ?? s.name} to={to} className="group">
                      {inner}
                    </Link>
                  ) : (
                    <div key={s.key ?? s.name} className="opacity-60">
                      {inner}
                    </div>
                  );
                })}
              </div>
            )}
          </SectionCard>

          <div className="flex items-center gap-3 rounded-2xl border border-border bg-muted/40 px-5 py-4 text-sm">
            <Lock className="h-4 w-4 text-muted-foreground" />
            <span className="font-medium">Export bloqueado</span>
            <span className="text-muted-foreground">
              Liberado automaticamente quando todos os checks estiverem OK.
            </span>
          </div>
        </div>
      </PageBody>
    </AppShell>
  );
}
