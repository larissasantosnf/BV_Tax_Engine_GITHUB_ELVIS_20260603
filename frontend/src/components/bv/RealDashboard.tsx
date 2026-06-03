import { useEffect, useMemo, useState } from "react";
import { Link } from "@tanstack/react-router";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Calendar,
  CheckCircle2,
  Clock,
  Database,
  FileSpreadsheet,
  Info,
  Loader2,
  Lock,
  PlayCircle,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Upload,
} from "lucide-react";
import { AppShell, PageBody } from "@/components/bv/AppShell";
import { StatusChip } from "@/components/bv/Badges";
import {
  api,
  type ReferencesPayload,
  type SheetsIndex,
  type TreatmentsResponse,
  type UiAlert,
  type UiSummary,
} from "@/lib/flask-api";
import { useSession } from "@/lib/session-context";
import { cn } from "@/lib/utils";

interface State {
  summary: UiSummary | null;
  references: ReferencesPayload | null;
  sheets: SheetsIndex | null;
  treatments: TreatmentsResponse | null;
  loading: boolean;
  error: string | null;
}

export function RealDashboard() {
  const { ensureSession } = useSession();
  const [st, setSt] = useState<State>({
    summary: null,
    references: null,
    sheets: null,
    treatments: null,
    loading: true,
    error: null,
  });

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const sid = await ensureSession();
        const [summary, references, sheets, treatments] = await Promise.all([
          api.uiSummary(sid).catch(() => null),
          api.references(sid).catch(() => null),
          api.sheets(sid).catch(() => null),
          api.treatments(sid).catch(() => null),
        ]);
        if (cancelled) return;
        setSt({ summary, references, sheets, treatments, loading: false, error: null });
      } catch (e) {
        if (!cancelled)
          setSt((s) => ({ ...s, loading: false, error: e instanceof Error ? e.message : String(e) }));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [ensureSession]);

  const data = useMemo(() => derive(st), [st]);

  if (st.loading) {
    return (
      <AppShell>
        <PageBody>
          <div className="flex items-center justify-center gap-2 py-24 text-xs text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" /> Carregando estado real do motor…
          </div>
        </PageBody>
      </AppShell>
    );
  }

  return (
    <AppShell>
      <PageBody>
        {/* HEADER */}
        <section className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.18em] text-slate-400">
              <Calendar className="h-3 w-3" />
              Sessão · {data.periodLabel}
              <span className="mx-1 h-1 w-1 rounded-full bg-slate-300" />
              <StatusChip tone={data.statusTone} dot>
                {data.statusLabel}
              </StatusChip>
            </div>
            <h1 className="mt-2 font-display text-[26px] font-bold tracking-tight text-slate-900">
              Estado real da apuração{" "}
              <span className="font-extrabold text-[#1D4ED8]">Flask</span>.
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-slate-500">
              Tudo nesta tela vem do backend ({"/ui-summary, /references, /sheets, /treatments"}). Sem
              mock, sem cálculo fiscal no frontend.
            </p>
          </div>
          <div className="flex items-center gap-3">
            <Link
              to="/upload"
              className="inline-flex items-center gap-1.5 rounded-md border border-[#1D4ED8] px-4 py-2 text-xs font-semibold text-[#1D4ED8] transition-colors hover:bg-[#DBEAFE]"
            >
              <Upload className="h-3.5 w-3.5" /> Carregar insumos
            </Link>
            <Link
              to="/simulacao"
              className="inline-flex items-center gap-1.5 rounded-md bg-[#1D4ED8] px-4 py-2 text-xs font-semibold text-white shadow-sm transition-colors hover:bg-[#1E40AF]"
            >
              <PlayCircle className="h-3.5 w-3.5" /> Ir para simulação
            </Link>
          </div>
        </section>

        {st.error && (
          <div className="mt-4 flex items-start gap-2 rounded-md border border-red-200 bg-red-50 px-4 py-2 text-xs text-red-800">
            <AlertTriangle className="mt-0.5 h-4 w-4 flex-none" />
            <div>
              <div className="font-medium">Falha ao carregar estado da sessão</div>
              <div className="opacity-80">{st.error}</div>
            </div>
          </div>
        )}

        {/* KPIs reais */}
        <section className="mt-6 grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">
          <Kpi
            label="Status da sessão"
            value={data.statusLabel}
            footer={`status bruto: ${data.statusRaw || "—"}`}
          />
          <Kpi
            label="Sheets processadas"
            value={`${data.sheetsDone} / ${data.sheetsTotal}`}
            footer={`${data.sheetsAlert} com alerta · ${data.sheetsPending} pendentes`}
          />
          <Kpi
            label="Tratamentos"
            value={`${data.treatTratados} / ${data.treatTotal}`}
            footer={`${data.treatPendentes} pendentes · ${data.treatIgnoradas} ignoradas`}
          />
          <Kpi
            label="Export"
            value={data.exportBlocked ? "Bloqueado" : "Liberado"}
            tone={data.exportBlocked ? "danger" : "success"}
            icon={data.exportBlocked ? <Lock className="h-4 w-4 text-rose-600" /> : <ShieldCheck className="h-4 w-4 text-emerald-600" />}
            footer={
              data.writeValidatedReleased
                ? "write_validated: liberado"
                : "write_validated: não liberado"
            }
          />
        </section>

        {/* Uploads + Cruzamento */}
        <section className="mt-6 grid grid-cols-1 gap-5 lg:grid-cols-3">
          <UploadCard
            title="Base (plano de contas)"
            file={data.uploadBase}
            href="/upload"
          />
          <UploadCard
            title="Balancete"
            file={data.uploadBalancete}
            href="/upload"
          />
          <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-[0_2px_4px_rgba(0,0,0,0.02)]">
            <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">
              Cruzamento
            </p>
            <div className="mt-2 flex items-baseline gap-2">
              <span className="text-[26px] font-bold leading-none tracking-tight text-slate-900">
                {data.crossDone ? "Concluído" : "Pendente"}
              </span>
            </div>
            <p className="mt-2 text-xs text-slate-500">
              Plano: <strong>{data.planoCount}</strong> contas · Ignoradas:{" "}
              <strong>{data.ignoredCount}</strong>
            </p>
            <Link
              to="/tratamento"
              className="mt-3 inline-flex items-center gap-1 text-[11px] font-semibold text-[#1D4ED8] hover:underline"
            >
              Ir para tratamento <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
        </section>

        {/* Sheets reais + Alertas reais */}
        <section className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="overflow-hidden rounded-lg border border-slate-200 bg-white shadow-[0_2px_10px_rgba(0,0,0,0.03)] lg:col-span-8">
            <header className="flex items-center justify-between border-b border-slate-100 bg-slate-50/50 p-5">
              <h3 className="flex items-center gap-2 text-sm font-bold text-slate-800">
                <FileSpreadsheet className="h-4 w-4 text-[#1D4ED8]" />
                Sheets do motor
              </h3>
              <span className="font-mono text-[10px] uppercase tracking-widest text-slate-400">
                {data.sheetsTotal} sheets
              </span>
            </header>
            {data.sheets.length === 0 ? (
              <div className="px-5 py-10 text-center text-xs text-muted-foreground">
                Nenhuma sheet retornada por <span className="font-mono">/sheets</span>. Rode a simulação.
              </div>
            ) : (
              <ul className="divide-y divide-slate-100">
                {data.sheets.map((s) => (
                  <li key={s.name} className="flex items-center justify-between px-5 py-3 text-xs">
                    <div className="flex items-center gap-3">
                      <Database className="h-3.5 w-3.5 text-slate-400" />
                      <span className="font-semibold text-slate-800">{s.name}</span>
                      {typeof s.rows === "number" && (
                        <span className="font-mono text-[10px] text-slate-400">
                          {s.rows} linhas
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-3">
                      <StatusChip tone={sheetTone(s.status)} dot={false}>
                        {(s.status ?? "—").toString().toUpperCase()}
                      </StatusChip>
                      <a
                        href={`/sheets/${slugifySheet(s.name)}`}
                        className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#1D4ED8] hover:underline"
                      >
                        Abrir <ArrowRight className="h-3 w-3" />
                      </a>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="lg:col-span-4">
            <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-[0_2px_10px_rgba(0,0,0,0.03)]">
              <header className="mb-4 flex items-baseline justify-between">
                <h3 className="flex items-center gap-2 text-sm font-bold text-slate-800">
                  <ShieldAlert className="h-4 w-4 text-rose-500" />
                  Avisos reais
                </h3>
                <span className="font-mono text-[10px] uppercase tracking-widest text-slate-400">
                  {data.alerts.length} itens
                </span>
              </header>
              {data.alerts.length === 0 ? (
                <div className="rounded-md border border-dashed border-slate-200 px-3 py-4 text-center text-[11px] text-slate-400">
                  Nenhum alerta retornado pelo backend.
                </div>
              ) : (
                <ul className="space-y-2">
                  {data.alerts.map((a, i) => {
                    const tone = alertTone(a);
                    const Icon = tone === "danger" ? AlertTriangle : tone === "warning" ? Clock : tone === "success" ? CheckCircle2 : Info;
                    return (
                      <li
                        key={i}
                        className={cn(
                          "flex items-start gap-2 rounded-md border px-3 py-2 text-[11px]",
                          tone === "danger" && "border-rose-200 bg-rose-50 text-rose-900",
                          tone === "warning" && "border-amber-200 bg-amber-50 text-amber-900",
                          tone === "success" && "border-emerald-200 bg-emerald-50 text-emerald-900",
                          tone === "info" && "border-slate-200 bg-slate-50 text-slate-800",
                        )}
                      >
                        <Icon className="mt-0.5 h-3.5 w-3.5 flex-none" />
                        <div className="min-w-0">
                          <div className="font-semibold">{a.title ?? a.label ?? "Aviso"}</div>
                          {a.detail && <div className="opacity-80">{a.detail}</div>}
                          {a.sheet && (
                            <div className="mt-0.5 font-mono text-[10px] opacity-60">sheet: {a.sheet}</div>
                          )}
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>

            {data.newAccounts > 0 && (
              <Link
                to="/plano-contas"
                className="mt-4 flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-xs font-semibold text-amber-900 hover:bg-amber-100"
              >
                <Sparkles className="h-4 w-4" /> {data.newAccounts} contas novas detectadas
                <ArrowRight className="ml-auto h-3.5 w-3.5" />
              </Link>
            )}
          </div>
        </section>

        <p className="mt-6 font-mono text-[10px] uppercase tracking-widest text-slate-400">
          <Activity className="-mt-0.5 mr-1 inline h-3 w-3" />
          export_blocked={String(data.exportBlocked)} · write_validated_released=
          {String(data.writeValidatedReleased)} · status={data.statusRaw || "—"}
        </p>
      </PageBody>
    </AppShell>
  );
}

/* ------------ derive (sem cálculo fiscal — só agregação de contadores) ------------ */

function derive(st: State) {
  const u = st.summary ?? {};
  const refs = st.references ?? {};
  const sheetsIdx = st.sheets ?? {};
  const tre = st.treatments?.treatments ?? [];

  const status = (u.status ?? "").toString();
  const statusRaw = status;
  const statusMap: Record<string, { label: string; tone: "info" | "success" | "warning" | "danger" | "neutral" }> = {
    idle: { label: "Aguardando upload", tone: "neutral" },
    uploaded: { label: "Insumos carregados", tone: "info" },
    crossed: { label: "Cruzamento concluído", tone: "info" },
    treated: { label: "Tratamentos aplicados", tone: "info" },
    simulated: { label: "Simulação concluída", tone: "success" },
    error: { label: "Erro", tone: "danger" },
  };
  const s = statusMap[status] ?? { label: status || "—", tone: "neutral" as const };

  const sheetsRaw = (sheetsIdx.sheets ?? []) as Array<{ name: string; status?: string; rows?: number }>;
  const sheetsList = sheetsRaw.map((x) => ({
    name: x.name,
    status: (x.status ?? "").toString(),
    rows: x.rows,
  }));
  const sheetsDone = sheetsList.filter((x) => /ok|done|simulated/i.test(x.status)).length;
  const sheetsAlert = sheetsList.filter((x) => /alert|nok|partial|danger/i.test(x.status)).length;
  const sheetsPending = sheetsList.filter((x) => /pending|idle|todo/i.test(x.status) || !x.status).length;

  const treatTotal = tre.length;
  const treatIgnoradas = tre.filter((t) => t.destination === "Ignorar").length;
  const treatTratados = tre.filter((t) => t.destination && t.destination !== "Ignorar").length;
  const treatPendentes = Math.max(0, treatTotal - treatTratados - treatIgnoradas);

  const planoCount = Number(refs.planoCount ?? (refs.plano?.length ?? 0));
  const ignoredCount = Number(refs.ignoredCount ?? (refs.ignored?.length ?? 0));
  const newAccounts = (refs.plano ?? []).filter((r) => r.is_new).length;

  const crossDone = status === "crossed" || status === "treated" || status === "simulated";

  const alerts: UiAlert[] = Array.isArray(u.alerts) ? (u.alerts as UiAlert[]) : [];

  return {
    statusLabel: s.label,
    statusTone: s.tone,
    statusRaw,
    periodLabel: u.period?.label ?? u.period?.short ?? "—",
    uploadBase: u.uploads?.base ?? null,
    uploadBalancete: u.uploads?.balancete ?? null,
    crossDone,
    sheets: sheetsList,
    sheetsTotal: sheetsList.length,
    sheetsDone,
    sheetsAlert,
    sheetsPending,
    treatTotal,
    treatTratados,
    treatPendentes,
    treatIgnoradas,
    planoCount,
    ignoredCount,
    newAccounts,
    exportBlocked: u.export_blocked !== false, // default seguro: bloqueado
    writeValidatedReleased: !!u.write_validated_released,
    alerts,
  };
}

function sheetTone(s?: string): "info" | "success" | "warning" | "danger" | "neutral" {
  const x = (s ?? "").toLowerCase();
  if (/ok|done|simulated/.test(x)) return "success";
  if (/alert|partial/.test(x)) return "warning";
  if (/nok|error|danger/.test(x)) return "danger";
  if (/pending|idle|todo/.test(x) || !x) return "neutral";
  return "info";
}

function alertTone(a: UiAlert): "info" | "success" | "warning" | "danger" {
  const t = (a.tone ?? a.severity ?? "").toString().toLowerCase();
  if (/danger|error|critical|bloque/.test(t)) return "danger";
  if (/warn|atenç|alert/.test(t)) return "warning";
  if (/success|ok/.test(t)) return "success";
  return "info";
}

// Mapa explícito de sheet do backend → rota da UI. Cobre aliases, acentos,
// barras e variações de caixa.
const SHEET_ROUTE: Record<string, string> = {
  LAIR: "/sheets/lair",
  LEAD: "/sheets/lead",
  Lead: "/sheets/lead",
  LALUR: "/sheets/lalur",
  IRPJ: "/sheets/irpj",
  CSLL: "/sheets/csll",
  ISS: "/sheets/iss",
  Balancete: "/sheets/balancete",
  "01/Balancete": "/sheets/balancete",
  "01": "/sheets/balancete",
  "Cessão": "/sheets/cessao",
  Cessao: "/sheets/cessao",
  Cont: "/sheets/cont",
  CONT: "/sheets/cont",
  CT: "/sheets/ct",
  DOA: "/sheets/doa",
  Doa: "/sheets/doa",
  Goodwill: "/sheets/goodwill",
  OFD: "/sheets/ofd",
  "P&C": "/sheets/pc",
  PC: "/sheets/pc",
  "P&C PGTO": "/sheets/pc-pgto",
  "P&C-PGTO": "/sheets/pc-pgto",
  "PC-PGTO": "/sheets/pc-pgto",
  PCPGTO: "/sheets/pc-pgto",
  PREV: "/sheets/prev",
  AA: "/sheets/aa",
  "A A": "/sheets/aa",
  "Ant-IRCS": "/sheets/ant-ircs",
  "ANT-IRCS": "/sheets/ant-ircs",
  "Est-IRCS": "/sheets/est-ircs",
  "EST-IRCS": "/sheets/est-ircs",
  "Check PDD": "/sheets/check-pdd",
  "Check-PDD": "/sheets/check-pdd",
  CheckPDD: "/sheets/check-pdd",
  VC1: "/sheets/vc1-vc2",
  VC2: "/sheets/vc1-vc2",
  "VC1/VC2": "/sheets/vc1-vc2",
  "VC1-VC2": "/sheets/vc1-vc2",
  "VC1 / VC2": "/sheets/vc1-vc2",
};
function slugifySheet(name: string): string {
  if (SHEET_ROUTE[name]) return SHEET_ROUTE[name].replace(/^\/sheets\//, "");
  const norm = name.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
  for (const [k, v] of Object.entries(SHEET_ROUTE)) {
    const nk = k.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
    if (nk === norm) return v.replace(/^\/sheets\//, "");
  }
  return name
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/&/g, "")
    .replace(/[/]/g, "-")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

/* ------------ subcomponentes visuais ------------ */

function Kpi({
  label,
  value,
  footer,
  tone,
  icon,
}: {
  label: string;
  value: string;
  footer?: string;
  tone?: "success" | "danger";
  icon?: React.ReactNode;
}) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-[0_2px_4px_rgba(0,0,0,0.02)]">
      <div className="mb-2 flex items-center justify-between">
        <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">{label}</p>
        {icon}
      </div>
      <div
        className={cn(
          "text-[28px] font-bold leading-none tracking-tight tabular",
          tone === "danger" && "text-rose-700",
          tone === "success" && "text-emerald-700",
          !tone && "text-slate-900",
        )}
      >
        {value}
      </div>
      {footer && <p className="mt-2 text-[11px] text-slate-500">{footer}</p>}
    </div>
  );
}

function UploadCard({
  title,
  file,
  href,
}: {
  title: string;
  file: { name?: string; filename?: string; size_kb?: number; sheets?: unknown; status?: string } | null;
  href: string;
}) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-[0_2px_4px_rgba(0,0,0,0.02)]">
      <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">{title}</p>
      {file ? (
        <>
          <div className="mt-2 truncate text-[15px] font-semibold text-slate-900">
            {file.filename ?? file.name ?? "arquivo"}
          </div>
          <p className="mt-1 text-[11px] text-slate-500">
            {typeof file.size_kb === "number" ? `${file.size_kb.toFixed(1)} KB` : "—"}
            {Array.isArray(file.sheets) ? ` · ${file.sheets.length} abas` : ""}
            {typeof file.sheets === "number" ? ` · ${file.sheets} abas` : ""}
          </p>
          <StatusChip tone="success" dot={false} className="mt-3 text-[10px]">
            {file.status ?? "Recebido"}
          </StatusChip>
        </>
      ) : (
        <>
          <div className="mt-2 text-[15px] font-semibold text-slate-500">Não enviado</div>
          <Link
            to={href}
            className="mt-3 inline-flex items-center gap-1 text-[11px] font-semibold text-[#1D4ED8] hover:underline"
          >
            Enviar agora <ArrowRight className="h-3 w-3" />
          </Link>
        </>
      )}
    </div>
  );
}
