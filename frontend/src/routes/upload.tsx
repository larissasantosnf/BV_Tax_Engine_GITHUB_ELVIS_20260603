import { createFileRoute, Link } from "@tanstack/react-router";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Upload,
  FileSpreadsheet,
  CheckCircle2,
  AlertCircle,
  Database,
  ClipboardList,
  ArrowRight,
  Clock,
  Shield,
  X,
  Sparkles,
  Activity,
  GitCompareArrows,
  Lock,
  Loader2,
  RotateCcw,
} from "lucide-react";
import { AppShell, PageBody } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { BackendBanner } from "@/components/bv/BackendBanner";
import { PeriodPicker } from "@/components/bv/PeriodPicker";
import { usePeriod } from "@/lib/period-context";
import { useSession } from "@/lib/session-context";
import {
  api,
  clearDetection,
  formatBytes,
  readDetection,
  type Detection,
  type UiSummary,
  type UploadedFileInfo,
} from "@/lib/flask-api";

export const Route = createFileRoute("/upload")({
  head: () => ({ meta: [{ title: "Insumos — BV Tax Engine" }] }),
  component: UploadPage,
});

type SlotKey = "balancete" | "base";
type SlotState = "loaded" | "processing" | "pending" | "error";

interface SlotStatic {
  key: SlotKey;
  index: string;
  title: string;
  hint: string;
  formats: string;
  icon: React.ComponentType<{ className?: string }>;
}

const SLOTS: SlotStatic[] = [
  {
    key: "balancete",
    index: "01",
    title: "Balancete contábil",
    hint: "Saldos contábeis do período de apuração — base do motor fiscal.",
    formats: ".xlsx · .csv — até 50 MB",
    icon: Database,
  },
  {
    key: "base",
    index: "02",
    title: "Apuração do mês anterior",
    hint: "Workbook fiscal do ciclo anterior, usado para checks e variações.",
    formats: ".xlsx — até 50 MB",
    icon: FileSpreadsheet,
  },
];

function StateBadge({ state }: { state: SlotState }) {
  if (state === "loaded")
    return (
      <span
        data-upload-status="loaded"
        className="inline-flex items-center gap-1 rounded-full border border-blue-200 bg-blue-50 px-2 py-0.5 text-[10px] font-bold uppercase tracking-widest text-blue-700"
      >
        <span className="h-1.5 w-1.5 rounded-full bg-blue-500" />
        Carregado
      </span>
    );
  if (state === "processing")
    return (
      <span
        data-upload-status="processing"
        className="inline-flex items-center gap-1 rounded-full border border-[#BFDBFE] bg-[#DBEAFE] px-2 py-0.5 text-[10px] font-bold uppercase tracking-widest text-[#1D4ED8]"
      >
        <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-[#1D4ED8]" />
        Enviando
      </span>
    );
  if (state === "error")
    return (
      <span
        data-upload-status="error"
        className="inline-flex items-center gap-1 rounded-full border border-rose-200 bg-rose-50 px-2 py-0.5 text-[10px] font-bold uppercase tracking-widest text-rose-700"
      >
        <span className="h-1.5 w-1.5 rounded-full bg-rose-500" />
        Erro
      </span>
    );
  return (
    <span
      data-upload-status="pending"
      className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-bold uppercase tracking-widest text-amber-700"
    >
      <span className="h-1.5 w-1.5 rounded-full bg-amber-500" />
      Pendente
    </span>
  );
}

interface SlotRuntime {
  state: SlotState;
  file?: UploadedFileInfo & { localName?: string; localSize?: number };
  progress?: number;
  error?: string;
}

function Slot({
  slot,
  runtime,
  onSelect,
  onClear,
}: {
  slot: SlotStatic;
  runtime: SlotRuntime;
  onSelect: (file: File) => void;
  onClear: () => void;
}) {
  const Icon = slot.icon;
  const inputRef = useRef<HTMLInputElement>(null);
  const { state } = runtime;
  const loaded = state === "loaded";
  const processing = state === "processing";
  const errored = state === "error";

  const filename =
    runtime.file?.filename || runtime.file?.name || runtime.file?.localName || "—";
  const size =
    typeof runtime.file?.size === "number"
      ? formatBytes(runtime.file?.size)
      : runtime.file?.localSize
        ? formatBytes(runtime.file.localSize)
        : "—";
  const uploadedAt = runtime.file?.uploaded_at || "agora";
  const meta = runtime.file?.rows
    ? `${runtime.file.rows.toLocaleString("pt-BR")} contas${runtime.file.hash ? " · SHA-256 OK" : ""}`
    : runtime.file?.status || "Arquivo recebido pelo motor";


  return (
    <div
      data-upload-card={slot.key}
      data-upload-state={state}
      className="group relative overflow-hidden rounded-xl border border-slate-200 bg-white shadow-[0_2px_8px_rgba(15,23,42,0.04)] transition-all hover:border-[#1D4ED8]/40 hover:shadow-[0_8px_24px_rgba(0,71,187,0.08)]"
    >
      <div className="absolute right-4 top-4 text-[44px] font-bold leading-none text-slate-100 transition-colors group-hover:text-blue-50">
        {slot.index}
      </div>

      <div className="relative p-5">
        <div className="mb-4 flex items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <div
              className={`flex h-10 w-10 items-center justify-center rounded-lg ${
                loaded
                  ? "bg-blue-50 text-blue-600"
                  : processing
                    ? "bg-[#DBEAFE] text-[#1D4ED8]"
                    : errored
                      ? "bg-rose-50 text-rose-600"
                      : "bg-slate-100 text-slate-500"
              }`}
            >
              <Icon className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-bold text-slate-900">{slot.title}</h3>
                <span className="rounded bg-rose-50 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider text-rose-600">
                  Obrigatório
                </span>
              </div>
              <p className="mt-1 max-w-md text-xs leading-relaxed text-slate-500">{slot.hint}</p>
            </div>
          </div>
          <StateBadge state={state} />
        </div>

        <input
          ref={inputRef}
          id={`upload-input-${slot.key}`}
          type="file"
          className="sr-only"
          accept=".xlsx,.xls,.csv"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) onSelect(f);
            e.target.value = "";
          }}
        />

        {state === "pending" || state === "error" ? (
          <label
            htmlFor={`upload-input-${slot.key}`}
            onDragOver={(e) => {
              e.preventDefault();
            }}
            onDrop={(e) => {
              e.preventDefault();
              const f = e.dataTransfer.files?.[0];
              if (f) onSelect(f);
            }}
            className={`relative flex w-full cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed px-6 py-8 text-center transition-all ${
              errored
                ? "border-rose-200 bg-rose-50/40 hover:border-rose-400"
                : "border-slate-200 bg-slate-50/60 hover:border-[#1D4ED8]/50 hover:bg-[#DBEAFE]/40"
            }`}
          >
            <div className="flex h-10 w-10 items-center justify-center rounded-full bg-white text-[#1D4ED8] shadow-sm ring-1 ring-slate-200">
              <Upload className="h-4 w-4" />
            </div>
            <div className="text-xs font-semibold text-slate-700">
              {errored ? (
                <>
                  Falha no upload — <span className="text-[#1D4ED8]">tentar novamente</span>
                </>
              ) : (
                <>
                  Arraste o arquivo ou <span className="text-[#1D4ED8]">selecione</span>
                </>
              )}
            </div>
            <div className="text-[10px] uppercase tracking-wider text-slate-400">
              {slot.formats}
            </div>
            {errored && runtime.error && (
              <div className="mt-1 max-w-full truncate text-[10px] text-rose-600">
                {runtime.error}
              </div>
            )}
          </label>
        ) : (

          <div className="rounded-lg border border-slate-200 bg-slate-50/60 p-4">
            <div className="flex items-center gap-3">
              <div
                className={`flex h-10 w-10 flex-none items-center justify-center rounded-md ${
                  loaded ? "bg-blue-100 text-blue-700" : "bg-[#DBEAFE] text-[#1D4ED8]"
                }`}
              >
                <FileSpreadsheet className="h-5 w-5" />
              </div>
              <div className="min-w-0 flex-1">
                <p data-file-name className="truncate text-xs font-bold text-slate-800">
                  {filename}
                </p>
                <p className="mt-0.5 flex items-center gap-2 text-[10px] text-slate-500">
                  <span data-file-size>{size}</span>
                  <span className="h-1 w-1 rounded-full bg-slate-300" />
                  <span className="flex items-center gap-1">
                    <Clock className="h-2.5 w-2.5" />
                    {uploadedAt}
                  </span>
                </p>
              </div>
              {loaded && (
                <button
                  type="button"
                  onClick={onClear}
                  className="flex h-7 w-7 items-center justify-center rounded text-slate-400 hover:bg-white hover:text-rose-500"
                  aria-label="Substituir arquivo"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              )}
            </div>

            {processing ? (
              <div className="mt-3">
                <div className="flex items-center justify-between text-[10px] font-medium text-slate-500">
                  <span>Enviando para o motor…</span>
                  <span data-upload-progress className="font-bold text-[#1D4ED8]">
                    {runtime.progress ?? 0}%
                  </span>
                </div>
                <div className="mt-1.5 h-1 w-full overflow-hidden rounded-full bg-slate-200">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-[#1D4ED8] to-[#3B82F6] transition-all"
                    style={{ width: `${runtime.progress ?? 0}%` }}
                  />
                </div>
              </div>
            ) : (
              <p className="mt-3 flex items-center gap-1.5 text-[10px] font-medium text-blue-700">
                <CheckCircle2 className="h-3 w-3" />
                {meta}
              </p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

type CrossState = "idle" | "running" | "done" | "error";

function UploadPage() {
  const period = usePeriod();
  const { sessionId, ensureSession, resetSession } = useSession();
  const [runtime, setRuntime] = useState<Record<SlotKey, SlotRuntime>>({
    balancete: { state: "pending" },
    base: { state: "pending" },
  });
  const [summary, setSummary] = useState<UiSummary | null>(null);
  const [crossState, setCrossState] = useState<CrossState>("idle");
  const [crossError, setCrossError] = useState<string | null>(null);
  const [detection, setDetection] = useState<Detection | null>(() => readDetection());

  // hidrata estado a partir do backend
  const refreshSummary = useCallback(async (id: string) => {
    try {
      const s = await api.uiSummary(id);
      setSummary(s);
      setRuntime((r) => ({
        balancete: s.uploads?.balancete
          ? { state: "loaded", file: s.uploads.balancete }
          : r.balancete.state === "processing"
            ? r.balancete
            : { state: "pending" },
        base: s.uploads?.base
          ? { state: "loaded", file: s.uploads.base }
          : r.base.state === "processing"
            ? r.base
            : { state: "pending" },
      }));
      const st = s.status;
      if (st === "crossed" || st === "treated" || st === "simulated") setCrossState("done");
      else if (s.cross?.status === "running") setCrossState("running");
      else if (s.cross?.status === "error") setCrossState("error");
    } catch (e) {
      // silencioso — sem sessão/backend, mantém estado vazio
      console.warn("ui-summary indisponível", e);
    }
  }, []);

  useEffect(() => {
    if (sessionId) void refreshSummary(sessionId);
  }, [sessionId, refreshSummary]);

  const handleSelect = useCallback(
    async (key: SlotKey, file: File) => {
      setRuntime((r) => ({
        ...r,
        [key]: {
          state: "processing",
          progress: 10,
          file: { localName: file.name, localSize: file.size },
        },
      }));
      try {
        const id = await ensureSession();
        setRuntime((r) => ({ ...r, [key]: { ...r[key], progress: 45 } }));
        const info =
          key === "balancete" ? await api.uploadBalancete(id, file) : await api.uploadBase(id, file);
        setRuntime((r) => ({
          ...r,
          [key]: { state: "loaded", file: { ...info, localName: file.name, localSize: file.size } },
        }));
        void refreshSummary(id);
      } catch (e) {
        setRuntime((r) => ({
          ...r,
          [key]: { state: "error", error: e instanceof Error ? e.message : String(e) },
        }));
      }
    },
    [ensureSession, refreshSummary],
  );

  const handleClear = useCallback((key: SlotKey) => {
    setRuntime((r) => ({ ...r, [key]: { state: "pending" } }));
    // novo arquivo invalida o cruzamento anterior
    setCrossState("idle");
    setDetection(null);
    clearDetection();
  }, []);

  const resetCycle = useCallback(() => {
    resetSession();
    clearDetection();
    setSummary(null);
    setDetection(null);
    setCrossError(null);
    setCrossState("idle");
    setRuntime({
      balancete: { state: "pending" },
      base: { state: "pending" },
    });
  }, [resetSession]);

  const total = SLOTS.length;
  const loaded = useMemo(
    () => SLOTS.filter((s) => runtime[s.key].state === "loaded").length,
    [runtime],
  );
  const progress = Math.round((loaded / total) * 100);
  const allLoaded = loaded === total;
  const processingCount = SLOTS.filter((s) => runtime[s.key].state === "processing").length;

  const validations = summary?.validations;
  const validationRows = useMemo(() => {
    if (validations && validations.length > 0) return validations;
    return [
      {
        label: "Balancete recebido",
        ok: runtime.balancete.state === "loaded",
        meta:
          runtime.balancete.file?.filename ||
          runtime.balancete.file?.localName ||
          "Aguardando arquivo mensal",
      },
      {
        label: "Apuração anterior recebida",
        ok: runtime.base.state === "loaded",
        meta:
          runtime.base.file?.filename ||
          runtime.base.file?.localName ||
          "Aguardando workbook fiscal",
      },
      {
        label: "Cruzamento balancete x apuração",
        ok: crossState === "done",
        meta:
          crossState === "done"
            ? `${detection?.pending_count ?? summary?.counts?.pending_accounts ?? 0} pendência(s) neste balancete`
            : allLoaded
              ? "Pronto para executar"
              : "Liberado após os dois uploads",
      },
    ];
  }, [allLoaded, crossState, detection, runtime, summary, validations]);
  const validationOkCount = validationRows.filter((item) => item.ok).length;

  async function startCross() {
    if (!allLoaded || crossState === "running") return;
    if (!period.confirmed) {
      setCrossError("Confirme o mês da apuração antes de cruzar. Esse período será usado em todas as sheets.");
      return;
    }
    setCrossError(null);
    setCrossState("running");
    try {
      const id = await ensureSession();
      const det = await api.cross(id);
      setDetection(det);
      await refreshSummary(id);
      setCrossState("done");
    } catch (e) {
      setCrossState("error");
      setCrossError(e instanceof Error ? e.message : String(e));
    }
  }

  const periodLabel = summary?.period?.label || period.label;
  const fechamento = summary?.period?.fechamento || period.fechamento;

  return (
    <AppShell>
      <CorporateHeader
        subtitle="Carregamento do balancete e da apuração do mês anterior"
        periodo={String(period.year)}
        fechamento={fechamento}
      />
      <PageBody>
        <BackendBanner />
        {!period.confirmed && (
          <div className="mb-5 rounded-xl border border-amber-200 bg-amber-50 px-5 py-4 shadow-[0_2px_8px_rgba(15,23,42,0.04)]">
            <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
              <div>
                <p className="font-mono text-[10px] font-bold uppercase tracking-widest text-amber-700">
                  Confirmar período da apuração
                </p>
                <h2 className="mt-1 text-sm font-bold text-slate-900">
                  Selecione o mês antes de subir os insumos
                </h2>
                <p className="mt-1 text-xs leading-relaxed text-slate-600">
                  O período selecionado será levado para cruzamento, tratamento, simulação e sheets.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <PeriodPicker variant="light" />
                <button
                  type="button"
                  onClick={period.confirmPeriod}
                  className="inline-flex items-center justify-center rounded-lg bg-[#1D4ED8] px-4 py-2 text-xs font-bold text-white hover:bg-[#003a99]"
                >
                  Confirmar {period.label}
                </button>
              </div>
            </div>
          </div>
        )}
        {/* Compact status strip */}
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-[0_2px_8px_rgba(15,23,42,0.04)]">
          <div className="grid grid-cols-1 lg:grid-cols-[1.4fr_0.8fr_0.8fr_0.8fr]">
            <div className="border-b border-slate-100 p-5 lg:border-b-0 lg:border-r">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-[9px] font-bold uppercase tracking-widest text-slate-600">
                    <Sparkles className="h-2.5 w-2.5" />
                    Etapa 01
                  </div>
                  <h2 className="mt-2 text-lg font-bold tracking-tight text-slate-900">
                    Insumos do ciclo {periodLabel}
                  </h2>
                  <p className="mt-1 text-xs leading-relaxed text-slate-500">
                    Balancete corrente + apuração do mês anterior. Validação automática.
                  </p>
                </div>
                {(sessionId || loaded > 0 || summary) && (
                  <button
                    type="button"
                    onClick={resetCycle}
                    className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-bold text-slate-700 shadow-sm transition hover:border-blue-200 hover:bg-blue-50 hover:text-blue-700"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    Nova apuração
                  </button>
                )}
              </div>
            </div>
            <div className="border-b border-slate-100 p-5 lg:border-b-0 lg:border-r">
              <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">
                Progresso
              </p>
              <div className="mt-2 flex items-baseline gap-1.5">
                <span className="text-3xl font-bold tabular-nums text-slate-900">{progress}</span>
                <span className="text-base font-bold text-slate-400">%</span>
                <span
                  data-uploads-count
                  className="ml-auto text-[10px] font-bold text-slate-500"
                >
                  {loaded}/{total}
                </span>
              </div>
              <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full rounded-full bg-[#1D4ED8] transition-all"
                  style={{ width: `${progress}%` }}
                />
              </div>
            </div>
            <div className="border-b border-slate-100 p-5 lg:border-b-0 lg:border-r">
              <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">
                Carregados
              </p>
              <p className="mt-2 text-3xl font-bold tabular-nums text-blue-600">{loaded}</p>
              <p className="mt-1 flex items-center gap-1 text-[10px] text-slate-500">
                <Shield className="h-2.5 w-2.5 text-blue-600" />
                Trilha de auditoria por arquivo
              </p>
            </div>
            <div className="p-5">
              <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">
                Em validação
              </p>
              <p className="mt-2 text-3xl font-bold tabular-nums text-[#1D4ED8]">
                {processingCount}
              </p>
              <p className="mt-1 flex items-center gap-1 text-[10px] text-slate-500">
                <Activity className="h-2.5 w-2.5 text-[#1D4ED8]" />
                Schema · integridade · variação
              </p>
            </div>
          </div>
        </div>

        {/* Slots grid */}
        <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-2">
          {SLOTS.map((s) => (
            <Slot
              key={s.key}
              slot={s}
              runtime={runtime[s.key]}
              onSelect={(f) => handleSelect(s.key, f)}
              onClear={() => handleClear(s.key)}
            />
          ))}
        </div>

        {/* Validations + cross panel */}
        <div className="mt-5 grid grid-cols-1 items-start gap-5 lg:grid-cols-3">
          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-[0_2px_8px_rgba(15,23,42,0.04)] lg:col-span-3">
            <div className="border-b border-slate-100 bg-slate-50/70 px-5 py-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex items-start gap-3">
                  <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-50 text-[#1D4ED8] ring-1 ring-blue-100">
                    <ClipboardList className="h-4 w-4" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-slate-900">
                      Validações pré-processamento
                    </h3>
                    <p className="mt-0.5 text-[11px] text-slate-500">
                      Conferência dos arquivos antes de liberar tratamento e simulação.
                    </p>
                  </div>
                </div>
                <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-right shadow-sm">
                  <p className="text-[9px] font-bold uppercase tracking-widest text-slate-400">
                    {validations ? "Atualizado agora" : "Status local"}
                  </p>
                  <p className="mt-0.5 font-mono text-sm font-bold text-slate-900">
                    {validationOkCount}/{validationRows.length} OK
                  </p>
                </div>
              </div>
            </div>
            {validationRows.length > 0 ? (
              <div className="p-4">
                <ul className="grid grid-cols-1 gap-3 md:grid-cols-3">
                  {validationRows.map((c, index) => (
                  <li
                    key={c.label}
                    className={`rounded-lg border p-3 ${
                      c.ok
                        ? "border-blue-100 bg-blue-50/50"
                        : "border-slate-200 bg-white"
                    }`}
                  >
                    <div className="flex items-start gap-3">
                      {c.ok ? (
                        <div className="flex h-8 w-8 flex-none items-center justify-center rounded-full bg-white text-blue-600 shadow-sm ring-1 ring-blue-100">
                          <CheckCircle2 className="h-4 w-4" />
                        </div>
                      ) : (
                        <div className="flex h-8 w-8 flex-none items-center justify-center rounded-full bg-slate-50 text-slate-400 ring-1 ring-slate-200">
                          <AlertCircle className="h-4 w-4" />
                        </div>
                      )}
                      <div className="min-w-0">
                        <p className="font-mono text-[9px] font-bold uppercase tracking-widest text-slate-400">
                          Check {String(index + 1).padStart(2, "0")}
                        </p>
                        <p className="text-xs font-semibold text-slate-800">{c.label}</p>
                        {c.meta && (
                          <p className="mt-1 truncate text-[10px] text-slate-500" title={c.meta}>
                            {c.meta}
                          </p>
                        )}
                      </div>
                    </div>
                    <span
                      className={`mt-3 inline-flex rounded-full px-2 py-0.5 text-[9px] font-bold uppercase tracking-widest ${
                        c.ok ? "bg-white text-blue-700 ring-1 ring-blue-100" : "bg-slate-50 text-slate-500 ring-1 ring-slate-200"
                      }`}
                    >
                      {c.ok ? "OK" : "Pendente"}
                    </span>
                  </li>
                  ))}
              </ul>
              </div>
            ) : (
              <div className="px-5 py-8 text-center text-xs text-slate-400">
                Carregue os insumos para visualizar as validações do motor.
              </div>
            )}
          </div>

          {/* Cross panel */}
          <div className="overflow-hidden rounded-xl border border-blue-100 bg-white shadow-[0_12px_34px_rgba(29,78,216,0.08)] lg:order-first lg:col-span-3">
            <div className="flex items-center justify-between border-b border-blue-100 bg-blue-50/40 px-5 py-4">
              <h3 className="flex items-center gap-2 text-base font-bold text-slate-900">
                <GitCompareArrows className="h-4 w-4 text-[#1D4ED8]" />
                Cruzamento
              </h3>
              <span
                data-cross-status={crossState}
                className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[9px] font-bold uppercase tracking-widest ${
                  crossState === "done"
                    ? "border-blue-200 bg-blue-50 text-blue-700"
                    : crossState === "running"
                      ? "border-[#BFDBFE] bg-[#DBEAFE] text-[#1D4ED8]"
                      : crossState === "error"
                        ? "border-rose-200 bg-rose-50 text-rose-700"
                        : "border-slate-200 bg-slate-50 text-slate-500"
                }`}
              >
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    crossState === "done"
                      ? "bg-blue-500"
                      : crossState === "running"
                        ? "animate-pulse bg-[#1D4ED8]"
                        : crossState === "error"
                          ? "bg-rose-500"
                          : "bg-slate-400"
                  }`}
                />
                {crossState === "done"
                  ? "Concluído"
                  : crossState === "running"
                    ? "Em execução"
                    : crossState === "error"
                      ? "Erro"
                      : "Aguardando"}
              </span>
            </div>
            <div className="grid grid-cols-1 gap-5 p-5 lg:grid-cols-[1fr_360px]">
              <div>
                <div className="inline-flex items-center gap-1.5 rounded-full border border-blue-200 bg-blue-50 px-2 py-0.5 text-[9px] font-bold uppercase tracking-widest text-blue-700">
                  <GitCompareArrows className="h-2.5 w-2.5" />
                  Etapa 02
                </div>
                <h2 className="mt-2 text-xl font-bold tracking-tight text-slate-900">
                  Cruzar balancete · {periodLabel}
                </h2>
                <p className="mt-1 max-w-2xl text-sm leading-relaxed text-slate-500">
                  Confronta o balancete corrente com a apuração do mês anterior para liberar o
                  tratamento real das contas novas.
                </p>

              {crossState === "done" && detection ? (
                <div className="mt-5 space-y-3">
                  <div className="flex items-center gap-2 rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-[11px] font-semibold text-emerald-800">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Cruzamento concluído · {detection.pending_count} conta(s) pendente(s)
                  </div>
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 xl:grid-cols-5">
                    {[
                      { l: "Contas analisadas", v: detection.balancete_account_count, tone: "slate" },
                      { l: "Plano de contas", v: detection.plano_account_count, tone: "slate" },
                      { l: "Novas / pendentes", v: detection.pending_count, tone: "amber" },
                      { l: "Conhecidas", v: detection.known_accounts, tone: "blue" },
                      { l: "Ignoradas", v: detection.ignored_accounts, tone: "slate" },
                    ].map((m) => (
                      <div
                        key={m.l}
                        className={`rounded-md border px-3 py-2 ${
                          m.tone === "amber"
                            ? "border-amber-200 bg-amber-50"
                            : m.tone === "blue"
                              ? "border-blue-200 bg-blue-50"
                              : "border-slate-200 bg-slate-50"
                        }`}
                      >
                        <div className="text-[9px] font-bold uppercase tracking-widest text-slate-500">
                          {m.l}
                        </div>
                        <div
                          className={`mt-0.5 font-mono text-lg font-bold tabular-nums ${
                            m.tone === "amber"
                              ? "text-amber-700"
                              : m.tone === "blue"
                                ? "text-blue-700"
                                : "text-slate-800"
                          }`}
                        >
                          {Number(m.v ?? 0).toLocaleString("pt-BR")}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <dl className="mt-5 grid grid-cols-1 gap-2 sm:grid-cols-3">
                  {[
                    { l: "Insumos validados", v: `${loaded}/${total}` },
                    { l: "Período alvo", v: periodLabel },
                    {
                      l: "Status",
                      v:
                        crossState === "running"
                          ? `${summary?.cross?.progress ?? 0}%`
                          : crossState === "error"
                            ? "Erro no motor"
                            : "Não iniciado",
                    },
                  ].map((m) => (
                    <div
                      key={m.l}
                      className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-[11px]"
                    >
                      <dt className="text-slate-500">{m.l}</dt>
                      <dd className="mt-1 font-mono text-base font-bold text-slate-800">{m.v}</dd>
                    </div>
                  ))}
                </dl>
              )}
              </div>

              <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
                <p className="font-mono text-[9px] font-bold uppercase tracking-widest text-slate-400">
                  Ação principal
                </p>
                <p className="mt-1 text-sm font-semibold text-slate-800">
                  {crossState === "done" ? "Tratamento liberado" : allLoaded ? "Pronto para cruzar" : "Aguardando os dois arquivos"}
                </p>

              {crossError && (
                <div className="mt-3 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-[10px] text-rose-700">
                  Erro ao cruzar: {crossError}
                </div>
              )}

              {crossState !== "done" ? (
                <button
                  data-cross-action
                  onClick={startCross}
                  disabled={!allLoaded || crossState === "running"}
                  className={`mt-4 inline-flex w-full items-center justify-center gap-1.5 rounded-lg px-4 py-3 text-xs font-bold uppercase tracking-wider transition-all ${
                    !allLoaded
                      ? "cursor-not-allowed bg-slate-100 text-slate-400"
                      : crossState === "running"
                        ? "cursor-wait bg-[#DBEAFE] text-[#1D4ED8]"
                        : "bg-[#1D4ED8] text-white hover:bg-[#003a99]"
                  }`}
                >
                  {!allLoaded ? (
                    <>
                      <Lock className="h-3.5 w-3.5" />
                      Aguardando insumos
                    </>
                  ) : crossState === "running" ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      Cruzando balancete…
                    </>
                  ) : (
                    <>
                      <GitCompareArrows className="h-3.5 w-3.5" />
                      {crossState === "error" ? "Tentar novamente" : "Cruzar balancete"}
                    </>
                  )}
                </button>
              ) : (
                <Link
                  to="/tratamento"
                  className="mt-4 inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-blue-600 px-4 py-3 text-xs font-bold uppercase tracking-wider text-white shadow-[0_12px_28px_rgba(29,78,216,0.22)] hover:bg-blue-700"
                >
                  Ir para tratamento de contas
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              )}

              <p className="mt-3 text-center text-[10px] text-slate-400">
                {crossState === "done"
                  ? "Cruzamento concluído · trilha registrada"
                  : "O tratamento só é liberado após o cruzamento."}
              </p>
              </div>
            </div>
          </div>
        </div>
      </PageBody>
    </AppShell>
  );
}
