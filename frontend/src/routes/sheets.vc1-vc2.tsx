import { createFileRoute } from "@tanstack/react-router";
import {
  CalendarDays,
  CheckCircle2,
  DollarSign,
  Eye,
  EyeOff,
  FileSpreadsheet,
  Landmark,
  Maximize2,
  RefreshCw,
  Scale,
  Search,
  TrendingUp,
  X,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { AltCalcBadge } from "@/components/bv/Badges";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { VC_SHEETS, type VcCellKey, type VcLine, type VcSheet, type VcSheetKey, type VcSection } from "@/lib/vc-sheet-data";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/sheets/vc1-vc2")({
  head: () => ({ meta: [{ title: "VC1 / VC2 — BV Tax Engine" }] }),
  component: VCDual,
});

const METRICS = [
  { label: "PTAX atual", key: "ptaxAtual", icon: DollarSign },
  { label: "PL USD", key: "plUsd", icon: Landmark },
  { label: "Resultado VC", key: "resultadoVc", icon: TrendingUp },
  { label: "Tributável / dedutível", key: "tributavelDedutivel", icon: Scale },
  { label: "Check apuração", key: "checkApuracao", icon: CheckCircle2 },
  { label: "A reclassificar", key: "aReclassificar", icon: RefreshCw },
] as const;

const SECTION_HINTS: Record<string, string> = {
  branch: "Base do investimento, PTAX e resultado de variação cambial.",
  apuracao: "Transforma o resultado de VC em valor tributável ou dedutível.",
  reclassificacao: "Mostra o que ainda precisa ser reclassificado no mês.",
};

type PtaxQuote = {
  date: string;
  label: string;
  compra: string;
  venda: string;
};

type BancoCentralPtaxRow = {
  cotacaoCompra?: number;
  cotacaoVenda?: number;
  dataHoraCotacao?: string;
};

const PTAX_PERIODS = [
  { value: "2026-01", label: "Janeiro/2026", start: "01-01-2026", end: "01-31-2026" },
  { value: "2026-02", label: "Fevereiro/2026", start: "02-01-2026", end: "02-28-2026" },
  { value: "2026-03", label: "Março/2026", start: "03-01-2026", end: "03-31-2026" },
  { value: "2026-04", label: "Abril/2026", start: "04-01-2026", end: "04-30-2026" },
  { value: "2026-05", label: "Maio/2026", start: "05-01-2026", end: "05-31-2026" },
  { value: "2026-06", label: "Junho/2026", start: "06-01-2026", end: "06-30-2026" },
  { value: "2026-07", label: "Julho/2026", start: "07-01-2026", end: "07-31-2026" },
  { value: "2026-08", label: "Agosto/2026", start: "08-01-2026", end: "08-31-2026" },
  { value: "2026-09", label: "Setembro/2026", start: "09-01-2026", end: "09-30-2026" },
  { value: "2026-10", label: "Outubro/2026", start: "10-01-2026", end: "10-31-2026" },
  { value: "2026-11", label: "Novembro/2026", start: "11-01-2026", end: "11-30-2026" },
  { value: "2026-12", label: "Dezembro/2026", start: "12-01-2026", end: "12-31-2026" },
];

function VCDual() {
  const [tab, setTab] = useState<VcSheetKey>("VC1");
  const [showHistory, setShowHistory] = useState(false);
  const [q, setQ] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [ptax, setPtax] = useState<PtaxQuote | null>(null);
  const [appliedPtax, setAppliedPtax] = useState("");
  const [ptaxPeriod, setPtaxPeriod] = useState("2026-03");
  const [recalcNotice, setRecalcNotice] = useState("");
  const sheet = VC_SHEETS[tab];
  const chosenPtax = useMemo(() => buildChosenPtaxQuote(sheet, ptax, appliedPtax), [appliedPtax, ptax, sheet]);
  const displaySheet = useMemo(() => applyPtaxQuote(sheet, chosenPtax), [chosenPtax, sheet]);

  useEffect(() => {
    const controller = new AbortController();
    loadBancoCentralPtax(ptaxPeriod, controller.signal)
      .then((quote) => {
        setPtax(quote);
        setAppliedPtax(quote?.venda ?? sheet.indicators.ptaxAtual);
      })
      .catch(() => {
        setPtax(null);
        setAppliedPtax(sheet.indicators.ptaxAtual);
      });
    return () => controller.abort();
  }, [ptaxPeriod, sheet]);

  useEffect(() => {
    if (!chosenPtax?.venda) return;
    setRecalcNotice(
      `PTAX ${chosenPtax.venda} aplicada em ${chosenPtax.label}. Resultado VC recalculado para ${displaySheet.indicators.resultadoVc}.`,
    );
    const id = window.setTimeout(() => setRecalcNotice(""), 5200);
    return () => window.clearTimeout(id);
  }, [chosenPtax?.venda, chosenPtax?.label, displaySheet.indicators.resultadoVc]);

  const filteredSections = useMemo(() => filterSections(displaySheet, q), [q, displaySheet]);
  const visibleColumns = displaySheet.columns.filter((column) => showHistory || column.compact);

  return (
    <AppShell>
      <CorporateHeader
        subtitle="VC1 / VC2 — Variação cambial de investimento no exterior"
        back={{ to: "/dashboard", label: "Fechar sheet" }}
      />
      <PageBody>
        <SectionCard
          icon={<FileSpreadsheet className="h-4 w-4" />}
          title={displaySheet.title.toUpperCase()}
          description={`${displaySheet.subtitle} · ${displaySheet.branch}`}
          actions={
            <div className="flex flex-wrap items-center justify-end gap-2">
              <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-1">
                {(["VC1", "VC2"] as const).map((key) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setTab(key)}
                    className={cn(
                      "h-8 rounded-md px-4 text-[12px] font-bold transition-colors",
                      tab === key ? "bg-primary text-white shadow-sm" : "text-slate-600 hover:bg-white hover:text-primary",
                    )}
                  >
                    {key}
                  </button>
                ))}
              </div>
              <ToolbarButton active={showHistory} onClick={() => setShowHistory(!showHistory)}>
                {showHistory ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                {showHistory ? "Ocultar histórico" : "Mostrar histórico"}
              </ToolbarButton>
              <button
                type="button"
                onClick={() => setModalOpen(true)}
                className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-primary shadow-sm transition hover:border-primary/40 hover:bg-blue-50"
                title="Abrir tabela em tela cheia"
                aria-label="Abrir tabela em tela cheia"
              >
                <Maximize2 className="h-4 w-4" />
              </button>
            </div>
          }
          noPadding
        >
          <div className="border-b border-slate-200 bg-slate-50/70 p-4">
            <div className="grid gap-3 md:grid-cols-3 xl:grid-cols-6">
              {METRICS.map(({ label, key, icon: Icon }) => (
                <Metric key={key} label={label} value={displaySheet.indicators[key]} icon={<Icon className="h-4 w-4" />} />
              ))}
            </div>
          </div>

          <div className="border-b border-slate-200 bg-white px-4 py-3">
            <div className="flex flex-wrap items-center gap-2">
              <label className="relative min-w-[280px] flex-1">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <input
                  value={q}
                  onChange={(event) => setQ(event.target.value)}
                  placeholder="Buscar descrição, COSIF ou linha"
                  className="h-9 w-full rounded-lg border border-slate-200 bg-white pl-9 pr-3 text-[13px] text-slate-900 outline-none transition-colors focus:border-primary placeholder:text-slate-400"
                />
              </label>
              <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-2 py-1">
                <label className="font-mono text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
                  Taxa aplicada
                </label>
                <input
                  value={appliedPtax}
                  onChange={(event) => setAppliedPtax(event.target.value)}
                  inputMode="decimal"
                  className="h-8 w-24 rounded-md border border-slate-200 bg-white px-2 text-center font-mono text-[12px] font-semibold text-primary-deep outline-none transition-colors focus:border-primary"
                  aria-label="Taxa PTAX aplicada"
                />
                {ptax && (
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => setAppliedPtax(ptax.compra)}
                      className="h-7 rounded-md border border-slate-200 bg-white px-2 font-mono text-[10px] font-bold uppercase tracking-wider text-slate-600 transition hover:border-primary/40 hover:text-primary"
                      title={`Usar cotação de compra da API: ${ptax.compra}`}
                    >
                      Compra
                    </button>
                    <button
                      type="button"
                      onClick={() => setAppliedPtax(ptax.venda)}
                      className="h-7 rounded-md border border-slate-200 bg-white px-2 font-mono text-[10px] font-bold uppercase tracking-wider text-slate-600 transition hover:border-primary/40 hover:text-primary"
                      title={`Usar cotação de venda da API: ${ptax.venda}`}
                    >
                      Venda
                    </button>
                  </div>
                )}
              </div>
              <div className="ml-auto inline-flex items-center gap-2 rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-[11px] font-semibold text-slate-600">
                <CalendarDays className="h-3.5 w-3.5 text-primary" />
                <select
                  value={ptaxPeriod}
                  onChange={(event) => setPtaxPeriod(event.target.value)}
                  className="bg-transparent font-semibold text-slate-700 outline-none"
                  aria-label="Período da PTAX Banco Central"
                >
                  {PTAX_PERIODS.map((period) => (
                    <option key={period.value} value={period.value}>
                      {period.label}
                    </option>
                  ))}
                </select>
                <span className="h-1 w-1 rounded-full bg-primary" />
                PTAX Banco Central
                <AltCalcBadge calc /> fórmulas preservadas
              </div>
            </div>
            {recalcNotice && <RecalcNotice message={recalcNotice} />}
          </div>

          <div className="bg-white">
            <VcTables sheet={displaySheet} sections={filteredSections} columns={visibleColumns.map((column) => column.key)} />
          </div>
        </SectionCard>

        {modalOpen && (
          <FullScreenModal
            sheet={displaySheet}
            sections={filteredSections}
            columns={(showHistory ? displaySheet.columns : displaySheet.columns.filter((column) => column.compact)).map((column) => column.key)}
            showHistory={showHistory}
            setShowHistory={setShowHistory}
            onClose={() => setModalOpen(false)}
          />
        )}
      </PageBody>
    </AppShell>
  );
}

function VcTables({ sheet, sections, columns }: { sheet: VcSheet; sections: VcSection[]; columns: VcCellKey[] }) {
  return (
    <div className="space-y-0">
      {sections.map((section) => (
        <SheetBlock key={section.id} title={section.title} subtitle={`${SECTION_HINTS[section.id] ?? section.sourceRange} · ${sheet.branch}`}>
          <VcTable columns={columns} lines={section.lines} allColumns={sheet.columns} />
        </SheetBlock>
      ))}
      {sheet.ptaxRows.length > 0 && (
        <SheetBlock title="Cotação BACEN" subtitle="Compra e venda usadas como referência da apuração.">
          <div className="overflow-auto bg-white">
            <table className="w-full min-w-[560px] border-collapse text-[12px]">
              <thead>
                <tr className="border-b border-slate-300 bg-slate-50">
                  <Th>Linha</Th>
                  <Th>Data</Th>
                  <Th>Cotação compra</Th>
                  <Th>Cotação venda</Th>
                </tr>
              </thead>
              <tbody>
                {sheet.ptaxRows.map((row) => (
                  <tr key={row.sourceRow}>
                    <Td mono>{row.sourceRow}</Td>
                    <Td>{row.data}</Td>
                    <ValueTd value={row.compra} />
                    <ValueTd value={row.venda} />
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SheetBlock>
      )}
    </div>
  );
}

function VcTable({
  columns,
  lines,
  allColumns,
}: {
  columns: VcCellKey[];
  lines: VcLine[];
  allColumns: VcSheet["columns"];
}) {
  const labels = new Map(allColumns.map((column) => [column.key, column.label]));
  const minWidth = 70 + 380 + 240 + columns.length * 168 + 110;
  return (
    <div className="overflow-auto bg-white">
      <table className="w-full border-collapse text-[12px]" style={{ minWidth }}>
        <colgroup>
          <col style={{ width: 70 }} />
          <col style={{ width: 380 }} />
          <col style={{ width: 240 }} />
          {columns.map((column) => (
            <col key={column} style={{ width: 168 }} />
          ))}
          <col style={{ width: 110 }} />
        </colgroup>
        <thead>
          <tr className="border-b border-slate-300 bg-slate-50">
            <Th>Linha</Th>
            <Th>Descrição da regra</Th>
            <Th>COSIF / fator</Th>
            {columns.map((column) => (
                  <Th key={column}>
                    {labels.get(column)}
                  </Th>
            ))}
            <Th>Origem</Th>
          </tr>
        </thead>
        <tbody>
          {lines.map((line) => (
            <tr
              key={line.sourceRow}
              className={cn(
                "border-b border-[#e3edf7] transition-colors hover:bg-blue-50/40",
                line.kind === "total" && "bg-blue-50/90 font-bold text-primary-deep",
                line.kind === "check" && "bg-slate-50 font-bold text-slate-950",
                isPercentualLine(line) && "bg-[#eef6ff] font-bold text-primary-deep",
              )}
            >
              <Td mono>{line.sourceRow}</Td>
              <Td strong={line.kind === "total" || line.kind === "check"}>{line.desc}</Td>
              <Td mono strong={isPercentualLine(line)} title={referenceDisplay(line)}>
                {referenceDisplay(line)}
              </Td>
              {columns.map((column) => (
                <ValueTd key={`${line.sourceRow}-${column}`} value={line.values[column]} formula={line.formulas[column]} />
              ))}
              <Td mono>{line.engineStatus === "preserved_formula_pending_engine" ? "CALC" : "VAL"}</Td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function FullScreenModal({
  sheet,
  sections,
  columns,
  showHistory,
  setShowHistory,
  onClose,
}: {
  sheet: VcSheet;
  sections: VcSection[];
  columns: VcCellKey[];
  showHistory: boolean;
  setShowHistory: (value: boolean) => void;
  onClose: () => void;
}) {
  return (
    <div className="fixed inset-0 z-[120] bg-slate-950/45 p-2 backdrop-blur-sm">
      <section className="flex h-[calc(100vh-16px)] w-full flex-col overflow-hidden rounded-lg border border-border bg-white shadow-2xl">
        <div className="flex items-start justify-between gap-4 border-b border-border bg-white px-5 py-3">
          <div>
            <div className="font-mono text-[10px] font-bold uppercase tracking-[0.24em] text-muted-foreground">
              {sheet.sourceSheet} · {sheet.branch}
            </div>
            <h2 className="mt-1 font-display text-lg font-semibold text-slate-950">{sheet.title}</h2>
            <p className="mt-1 text-xs text-muted-foreground">Visualização ampliada da apuração de variação cambial.</p>
          </div>
          <div className="flex items-center gap-2">
            <ToolbarButton active={showHistory} onClick={() => setShowHistory(!showHistory)}>
              {showHistory ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
              {showHistory ? "Ocultar histórico" : "Mostrar histórico"}
            </ToolbarButton>
            <button
              type="button"
              onClick={onClose}
              className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-border bg-white text-slate-600 transition hover:border-primary/40 hover:text-primary"
              title="Fechar"
              aria-label="Fechar"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
        <div className="min-h-0 flex-1 overflow-auto bg-[#f7fbff] p-2">
          <VcTables sheet={sheet} sections={sections} columns={columns} />
        </div>
      </section>
    </div>
  );
}

function SheetBlock({ title, subtitle, children }: { title: string; subtitle: string; children: React.ReactNode }) {
  return (
    <section className="border-b border-slate-200 bg-white last:border-b-0">
      <div className="border-b border-blue-100 bg-info-soft/80 px-5 py-4">
        <div className="flex flex-wrap items-end justify-between gap-2">
          <div>
            <div className="font-mono text-[12px] font-semibold uppercase tracking-[0.22em] text-primary-deep">{title}</div>
            <div className="mt-1 text-[12px] text-slate-600">{subtitle}</div>
          </div>
        </div>
      </div>
      {children}
    </section>
  );
}

function Metric({ label, value, icon }: { label: string; value: string; icon: React.ReactNode }) {
  const negative = isNegative(value);
  return (
    <div className="min-w-0 rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex items-center gap-3">
        <div className={cn("flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border", negative ? "border-red-100 bg-red-50 text-red-600" : "border-blue-100 bg-blue-50 text-primary")}>
          {icon}
        </div>
        <div className="min-w-0">
          <div className="font-mono text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-500">{label}</div>
          <div className={cn("mt-1 truncate font-mono text-[14px] font-bold tabular-nums", negative ? "text-red-600" : "text-primary-deep")}>
            {value}
          </div>
        </div>
      </div>
    </div>
  );
}

function RecalcNotice({ message }: { message: string }) {
  return (
    <div className="mt-3 flex items-center gap-3 rounded-lg border border-blue-100 bg-blue-50/70 px-3 py-2 text-[12px] font-medium text-primary-deep shadow-sm">
      <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-white text-primary shadow-sm">
        <RefreshCw className="h-3.5 w-3.5" />
      </span>
      <span className="min-w-0 flex-1">{message}</span>
    </div>
  );
}

function ToolbarButton({ active, onClick, children }: { active?: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        "inline-flex h-9 items-center gap-2 rounded-lg border px-3 text-[12px] font-semibold transition-colors",
        active ? "border-primary/40 bg-primary text-white shadow-sm" : "border-slate-200 bg-white text-slate-800 hover:border-primary/40 hover:text-primary",
      )}
    >
      {children}
    </button>
  );
}

function Th({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <th className={cn("border-r border-white px-3 py-3 text-center font-mono text-[10.5px] font-semibold uppercase tracking-[0.18em] text-slate-600 last:border-r-0", className)}>
      {children}
    </th>
  );
}

function Td({
  children,
  mono,
  strong,
  title,
}: {
  children: React.ReactNode;
  mono?: boolean;
  strong?: boolean;
  title?: string;
}) {
  return (
    <td
      title={title}
      className={cn("border-r border-[#edf2f7] px-3 py-2.5 text-center align-middle last:border-r-0", mono && "font-mono text-[11.5px] text-primary-deep", strong && "font-semibold text-primary-deep")}
    >
      <span className={cn(mono ? "block max-w-full truncate whitespace-nowrap" : "block leading-snug")}>{children}</span>
    </td>
  );
}

function ValueTd({ value, formula }: { value?: string; formula?: string }) {
  return (
    <td title={formula || undefined} className="border-r border-[#edf2f7] px-3 py-2.5 text-center align-middle last:border-r-0">
      <span className="inline-flex max-w-full items-baseline justify-center gap-1 whitespace-nowrap">
        <span className={cn("font-mono text-[12px] tabular-nums", isNegative(value) ? "text-red-600" : "text-slate-950")}>
          {display(value)}
        </span>
        <span className="shrink-0 scale-75 origin-left">
          <AltCalcBadge calc={Boolean(formula)} alt={isNonZero(value)} />
        </span>
      </span>
    </td>
  );
}

function referenceDisplay(line: VcLine) {
  if (isPercentualLine(line) && line.cosif === "1") return "100%";
  return line.cosif || "-";
}

function isPercentualLine(line: VcLine) {
  return normalize(line.desc).includes("percentual do resultado de vc");
}

function filterSections(sheet: VcSheet, q: string) {
  const needle = normalize(q);
  if (!needle) return sheet.sections;
  return sheet.sections
    .map((section) => ({
      ...section,
      lines: section.lines.filter((line) =>
        normalize([line.sourceRow, line.desc, line.cosif, ...Object.values(line.values)].join(" ")).includes(needle),
      ),
    }))
    .filter((section) => section.lines.length > 0);
}

function display(value?: string) {
  const text = `${value ?? ""}`.trim();
  return text || "-";
}

function isNegative(value?: string) {
  return `${value ?? ""}`.includes("(") || `${value ?? ""}`.startsWith("-");
}

function isNonZero(value?: string) {
  const text = `${value ?? ""}`.trim();
  if (!text || text === "-") return false;
  const normalized = text.replace(/[().]/g, "").replace(",", ".");
  const numeric = Number(normalized);
  return Number.isFinite(numeric) && Math.abs(numeric) > 0.004;
}

function normalize(value: string) {
  return value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
}

async function loadBancoCentralPtax(periodValue: string, signal?: AbortSignal): Promise<PtaxQuote | null> {
  const period = PTAX_PERIODS.find((item) => item.value === periodValue) ?? PTAX_PERIODS[2];
  const url =
    "https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/" +
    `CotacaoMoedaPeriodo(moeda=@moeda,dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)?` +
    `@moeda='USD'&@dataInicial='${period.start}'&@dataFinalCotacao='${period.end}'&$format=json`;
  const response = await fetch(url, { signal });
  if (!response.ok) return null;
  const data = (await response.json()) as { value?: BancoCentralPtaxRow[] };
  const rows = data.value ?? [];
  const last = rows
    .filter((row) => Number.isFinite(row.cotacaoVenda) && Number.isFinite(row.cotacaoCompra))
    .sort((a, b) => String(a.dataHoraCotacao ?? "").localeCompare(String(b.dataHoraCotacao ?? "")))
    .at(-1);
  if (!last || last.cotacaoCompra == null || last.cotacaoVenda == null) return null;
  return {
    date: formatBancoCentralDate(last.dataHoraCotacao) || period.end,
    label: period.label,
    compra: formatPtax(last.cotacaoCompra),
    venda: formatPtax(last.cotacaoVenda),
  };
}

function applyPtaxQuote(sheet: VcSheet, ptax: PtaxQuote | null): VcSheet {
  if (!ptax) return sheet;
  const recomputed = recomputeVcFromPtax(sheet, ptax.venda);
  return {
    ...recomputed,
    period: ptax.label || sheet.period,
    indicators: {
      ...recomputed.indicators,
      ptaxAtual: ptax.venda,
    },
    sections: recomputed.sections.map((section) =>
      section.id !== "branch"
        ? section
        : {
            ...section,
            lines: section.lines.map((line) =>
              line.sourceRow !== 7
                ? line
                : {
                    ...line,
                    values: {
                      ...line.values,
                      F: ptax.venda,
                    },
                  },
            ),
          },
    ),
    ptaxRows:
      recomputed.ptaxRows.length > 0
        ? recomputed.ptaxRows.map((row) => ({
            ...row,
            data: ptax.date || row.data,
            compra: ptax.compra,
            venda: ptax.venda,
          }))
        : [{ sourceRow: 29, data: ptax.date, compra: ptax.compra, venda: ptax.venda }],
  };
}

function recomputeVcFromPtax(sheet: VcSheet, ptaxValue: string): VcSheet {
  const basePtax = numberFromBr(findLine(sheet, "branch", 7)?.values.D);
  const currentPtax = numberFromBr(ptaxValue);
  const investmentCost = numberFromBr(findLine(sheet, "branch", 11)?.values.F ?? findLine(sheet, "branch", 11)?.values.D);
  if (!Number.isFinite(basePtax) || !Number.isFinite(currentPtax) || !Number.isFinite(investmentCost)) return sheet;

  const variation = currentPtax - basePtax;
  const result = round2(investmentCost * variation);
  const taxable = result;
  const reclassBaseline = reclassBase(sheet);
  const reclassValue = reclassBaseline == null ? numberFromBr(sheet.indicators.aReclassificar) : absForApuracao(taxable) - reclassBaseline;

  return {
    ...sheet,
    indicators: {
      ...sheet.indicators,
      resultadoVc: formatBrMoney(result),
      tributavelDedutivel: formatBrMoney(taxable),
      checkApuracao: "0,00",
      aReclassificar: formatBrMoney(reclassValue),
    },
    sections: sheet.sections.map((section) => ({
      ...section,
      lines: section.lines.map((line) => recomputeLine(line, currentPtax, variation, result, taxable, reclassValue)),
    })),
  };
}

function recomputeLine(line: VcLine, currentPtax: number, variation: number, result: number, taxable: number, reclassValue: number): VcLine {
  if (line.sourceRow === 7) return withCurrentValue(line, formatPtax(currentPtax));
  if (line.sourceRow === 12) return withCurrentValue(line, formatBrRate(variation));
  if (line.sourceRow === 13 || line.sourceRow === 14) return withCurrentValue(line, formatBrMoney(result));
  if (line.sourceRow === 17) return withCurrentValue(line, taxable > 0 ? formatBrMoney(-taxable) : "0,00");
  if (line.sourceRow === 18) return withCurrentValue(line, taxable < 0 ? formatBrMoney(-taxable) : "0,00");
  if (line.sourceRow === 19) return withCurrentValue(line, "0,00");
  if (line.sourceRow === 22) return withCurrentValue(line, taxable > 0 ? formatBrMoney(-taxable) : "0,00");
  if (line.sourceRow === 23) return withCurrentValue(line, formatBrMoney(reclassValue));
  if (line.sourceRow === 24) return withCurrentValue(line, formatBrMoney(reclassValue));
  return line;
}

function withCurrentValue(line: VcLine, value: string): VcLine {
  return {
    ...line,
    values: {
      ...line.values,
      F: value,
    },
  };
}

function findLine(sheet: VcSheet, sectionId: string, row: number) {
  return sheet.sections.find((section) => section.id === sectionId)?.lines.find((line) => line.sourceRow === row);
}

function reclassBase(sheet: VcSheet) {
  const line = findLine(sheet, "reclassificacao", 23);
  if (!line) return null;
  const currentD = numberFromBr(line.values.D);
  const currentF = numberFromBr(line.values.F);
  if (!Number.isFinite(currentD) || !Number.isFinite(currentF)) return null;
  return currentD - currentF;
}

function absForApuracao(value: number) {
  return value < 0 ? -value : 0;
}

function numberFromBr(value?: string) {
  const text = `${value ?? ""}`.trim();
  if (!text || text === "-") return Number.NaN;
  const negative = text.includes("(") || text.startsWith("-");
  const normalized = text.replace(/[().]/g, "").replace(/\s/g, "").replace(",", ".");
  const n = Number(normalized);
  if (!Number.isFinite(n)) return Number.NaN;
  return negative ? -Math.abs(n) : n;
}

function round2(value: number) {
  return Math.round((value + Number.EPSILON) * 100) / 100;
}

function formatBrRate(value: number) {
  return value.toLocaleString("pt-BR", {
    minimumFractionDigits: 4,
    maximumFractionDigits: 4,
  });
}

function formatBrMoney(value: number) {
  const abs = Math.abs(value).toLocaleString("pt-BR", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  return value < 0 ? `(${abs})` : abs;
}

function buildChosenPtaxQuote(sheet: VcSheet, apiQuote: PtaxQuote | null, appliedValue: string): PtaxQuote | null {
  const value = normalizePtaxInput(appliedValue || apiQuote?.venda || sheet.indicators.ptaxAtual);
  if (!value) return apiQuote;
  return {
    date: apiQuote?.date ?? sheet.ptaxRows[0]?.data ?? "",
    label: apiQuote?.label ?? sheet.period,
    compra: apiQuote?.compra ?? sheet.ptaxRows[0]?.compra ?? value,
    venda: value,
  };
}

function normalizePtaxInput(value: string) {
  const cleaned = value.trim().replace(/[^\d,.]/g, "");
  if (!cleaned) return "";
  return cleaned.replace(".", ",");
}

function formatBancoCentralDate(value?: string) {
  const match = String(value ?? "").match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (!match) return "";
  return `${match[3]}/${match[2]}/${match[1]}`;
}

function formatPtax(value: number) {
  return value.toLocaleString("pt-BR", {
    minimumFractionDigits: 4,
    maximumFractionDigits: 4,
  });
}
