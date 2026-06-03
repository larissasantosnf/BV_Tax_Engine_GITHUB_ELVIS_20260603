import { createFileRoute } from "@tanstack/react-router";
import { withRealSheet } from "@/components/bv/RealSheetView";
import {
  CalendarDays,
  Calculator,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Columns3,
  Eye,
  EyeOff,
  Filter,
  Receipt,
  Search,
  ShieldCheck,
  TriangleAlert,
} from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { AltCalcBadge } from "@/components/bv/Badges";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { CSLL_SHEET, type CsllMemoryRow } from "@/lib/csll-sheet-data";
import { cn } from "@/lib/utils";
import { useEffect, useMemo, useRef, useState } from "react";

export const Route = createFileRoute("/sheets/csll")({
  head: () => ({ meta: [{ title: "CSLL — BV Tax Engine" }] }),
  component: withRealSheet("CSLL", CSLL, { technical: true }),
});

const DASH = "-";
type CsllTab = "memory" | "encargos" | "etr" | "checks";
const COMPARISON_COLUMNS = [
  { key: "mesAnterior", col: "O", label: "Fev/26" },
  { key: "mesAtual", col: "P", label: "Mar/26" },
  { key: "varMensal", col: "R", label: "Var. Mensal" },
  { key: "vAnterior", col: "T", label: "V. Anterior" },
  { key: "atualAnterior", col: "U", label: "Atual x Anterior" },
] as const;

function CSLL() {
  const [q, setQ] = useState("");
  const [historyOpen, setHistoryOpen] = useState(false);
  const [onlyVariation, setOnlyVariation] = useState(false);
  const [additionsOpen, setAdditionsOpen] = useState(true);
  const [exclusionsOpen, setExclusionsOpen] = useState(true);
  const [activeTab, setActiveTab] = useState<CsllTab>(() => {
    if (typeof window === "undefined") return "memory";
    const saved = window.sessionStorage.getItem("bv:csll-active-tab");
    return isCsllTab(saved) ? saved : "memory";
  });
  const contentRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    window.sessionStorage.setItem("bv:csll-active-tab", activeTab);
    contentRef.current?.scrollTo({ top: 0, left: 0 });
  }, [activeTab]);

  const valueColumns = useMemo(() => {
    return historyOpen ? [...CSLL_SHEET.monthColumns, ...COMPARISON_COLUMNS] : COMPARISON_COLUMNS;
  }, [historyOpen]);

  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return CSLL_SHEET.rows.filter((row) => {
      if (!additionsOpen && row.section === "additions" && row.kind === "line") return false;
      if (!exclusionsOpen && row.section === "exclusions" && row.kind === "line") return false;
      if (onlyVariation && !hasVariation(row)) return false;
      if (!needle) return true;
      return `${row.cod} ${row.cosif} ${row.desc} ${row.encargo}`.toLowerCase().includes(needle);
    });
  }, [additionsOpen, exclusionsOpen, onlyVariation, q]);

  const checkIssue = useMemo(() => hasCheckIssue(), []);

  return (
    <AppShell>
      <CorporateHeader
        subtitle="Apuração da Contribuição Social sobre o Lucro Líquido"
        back={{ to: "/dashboard", label: "Fechar sheet" }}
      />
      <PageBody>
        <div className="mb-5">
          <SectionCard
            icon={<Calculator className="h-4 w-4" />}
            title="CSLL — MEMÓRIA DE CÁLCULO"
            description="Alíquota majorada 20% — Instituições Financeiras."
          >
            <div className="grid grid-cols-2 gap-0 rounded-md border border-border bg-white md:grid-cols-5">
              <Param label="Período" value={CSLL_SHEET.period} />
              <Param label="Fechamento" value={CSLL_SHEET.closingDate} />
              <Param label="Resultado antes IR/CS" value={CSLL_SHEET.totals.resultadoAntes} />
              <Param label="Base ajustada" value={CSLL_SHEET.totals.baseCalculo} />
              <Param label="CSLL do período" value={CSLL_SHEET.totals.contribuicaoPeriodo} last />
            </div>
          </SectionCard>
        </div>

        <section className="overflow-hidden rounded-lg border border-border bg-white shadow-sm">
          <Toolbar
            q={q}
            setQ={setQ}
            historyOpen={historyOpen}
            setHistoryOpen={setHistoryOpen}
            onlyVariation={onlyVariation}
            setOnlyVariation={setOnlyVariation}
            additionsOpen={additionsOpen}
            setAdditionsOpen={setAdditionsOpen}
            exclusionsOpen={exclusionsOpen}
            setExclusionsOpen={setExclusionsOpen}
          />
          <Tabs activeTab={activeTab} setActiveTab={setActiveTab} checkIssue={checkIssue} />

          <div ref={contentRef} className="max-h-[calc(100vh-360px)] overflow-auto bg-white">
            {activeTab === "memory" && (
              <table className="w-full min-w-[1080px] border-separate border-spacing-0 text-[12px]">
                <thead className="sticky top-0 z-30 bg-white shadow-md [&_th]:bg-inherit">
                  <tr>
                    <Th className="w-[88px]">Cod.</Th>
                    <Th className="min-w-[360px]">Descrição</Th>
                    {valueColumns.map((col) => (
                      <Th key={`${col.col}-${col.label}`} right className={columnWidth(col.col)}>{col.label}</Th>
                    ))}
                    <Th center className="w-[76px]">Encargo</Th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => (
                    <MemoryRow
                      key={`${row.sourceRow}-${row.desc}`}
                      row={row}
                      columns={valueColumns}
                      additionsOpen={additionsOpen}
                      exclusionsOpen={exclusionsOpen}
                      onToggleAdditions={() => setAdditionsOpen(!additionsOpen)}
                      onToggleExclusions={() => setExclusionsOpen(!exclusionsOpen)}
                    />
                  ))}
                </tbody>
              </table>
            )}

            {activeTab === "encargos" && (
              <TabPanel
                icon={<Receipt className="h-4 w-4" />}
                title="ENCARGOS DE CSLL — Alíq. 20%"
                subtitle="Componentes do encargo do período"
                summary={[
                  ["Encargo do mês", CSLL_SHEET.totals.contribuicaoPeriodo],
                  ["Encargo do ano", CSLL_SHEET.totals.contribuicaoPeriodo],
                ]}
              >
                <SideTable
                  heads={["Cód.", "Descrição", "Mês", "Ano 2026"]}
                  rows={CSLL_SHEET.encargos.map((row) => [
                    row.code ?? "—",
                    row.desc,
                    row.mes,
                    row.ano,
                  ])}
                  totalLabel="Contribuição Social do período"
                  wide
                />
              </TabPanel>
            )}

            {activeTab === "etr" && (
              <TabPanel icon={<Columns3 className="h-4 w-4" />} title="Reconciliação ETR" subtitle="Alíquota efetiva do período e ano">
                <SideTable
                  heads={["Descrição", "Mês", "Ano 2026"]}
                  rows={CSLL_SHEET.etr.map((row) => [row.desc, row.mes, row.ano])}
                  totalLabel="Effective Tax Rate"
                  wide
                />
              </TabPanel>
            )}

            {activeTab === "checks" && (
              <TabPanel
                icon={checkIssue ? <TriangleAlert className="h-4 w-4" /> : <CheckCircle2 className="h-4 w-4" />}
                title="Checks / Validação"
                subtitle="Conferência contábil e diferença de apuração"
                status={checkIssue ? "Diferença identificada" : "Check OK"}
                statusTone={checkIssue ? "warn" : "ok"}
              >
                <SideTable
                  heads={["Item", "Mês", "Ano"]}
                  rows={[...CSLL_SHEET.checkContabil, ...CSLL_SHEET.checkFinal].map((row) => [row.desc, row.mes, row.ano])}
                  warnLabels={["Diferença"]}
                  wide
                />
              </TabPanel>
            )}
          </div>
        </section>
      </PageBody>
    </AppShell>
  );
}

function MemoryRow({
  row,
  columns,
  additionsOpen,
  exclusionsOpen,
  onToggleAdditions,
  onToggleExclusions,
}: {
  row: CsllMemoryRow;
  columns: readonly { col: string; label: string }[];
  additionsOpen: boolean;
  exclusionsOpen: boolean;
  onToggleAdditions: () => void;
  onToggleExclusions: () => void;
}) {
  if (row.kind === "section_additions" || row.kind === "section_exclusions") {
    const isAdd = row.kind === "section_additions";
    const open = isAdd ? additionsOpen : exclusionsOpen;
    const onClick = isAdd ? onToggleAdditions : onToggleExclusions;
    return (
      <tr className="bg-[#eaf2fb]">
        <td colSpan={2 + columns.length + 1} className="border-b border-blue-100 px-3 py-2">
          <button type="button" onClick={onClick} className="flex w-full items-center gap-2 text-left">
            {open ? <ChevronDown className="h-4 w-4 text-primary" /> : <ChevronRight className="h-4 w-4 text-primary" />}
            <span className="font-mono text-[11px] font-bold uppercase tracking-[0.24em] text-[#002b5c]">{row.desc}</span>
            <span className={cn("ml-auto font-mono text-[12px] font-bold tabular-nums", isNegative(row.values.P) && "text-rose-600")}>
              {row.values.P}
            </span>
          </button>
        </td>
      </tr>
    );
  }

  return (
    <tr
      className={cn(
        "bg-white",
        row.kind === "opening" && "bg-[#eaf2fb] font-bold text-slate-950",
        row.kind === "closing" && "bg-[#dcecff] font-bold text-slate-950",
        row.kind === "adjustment" && "bg-slate-50 text-slate-700",
        hasVariation(row) && row.kind === "line" && "bg-blue-50/45"
      )}
    >
      <td className="border-b border-border px-3 py-2 font-mono text-[11px] text-slate-700">
        {row.kind === "line" ? row.cod || row.cosif || DASH : DASH}
      </td>
      <td className="border-b border-border px-3 py-2 text-slate-800">
        <div className="flex items-center gap-2">
          <span>{row.desc}</span>
          <AltCalcBadge alt={row.kind === "line" && hasVariation(row)} />
        </div>
      </td>
      {columns.map((col) => (
        <NumCell
          key={`${row.sourceRow}-${col.col}`}
          value={valueFor(row, col.col)}
          strong={["P", "T", "U"].includes(col.col)}
          calc={hasFormula(row, col.col)}
          alt={col.col === "U" && hasVariation(row)}
          formula={formulaFor(row, col.col)}
        />
      ))}
      <td className="border-b border-border px-3 py-2 text-center">
        {row.encargo ? (
          <span className={cn("inline-flex min-w-7 justify-center rounded border px-1.5 py-0.5 font-mono text-[10px] font-bold", encargoTone(row.encargo))}>
            {row.encargo}
          </span>
        ) : (
          <span className="text-slate-400">{DASH}</span>
        )}
      </td>
    </tr>
  );
}

function Toolbar(props: {
  q: string;
  setQ: (v: string) => void;
  historyOpen: boolean;
  setHistoryOpen: (v: boolean) => void;
  onlyVariation: boolean;
  setOnlyVariation: (v: boolean) => void;
  additionsOpen: boolean;
  setAdditionsOpen: (v: boolean) => void;
  exclusionsOpen: boolean;
  setExclusionsOpen: (v: boolean) => void;
}) {
  const allOpen = props.additionsOpen && props.exclusionsOpen;
  return (
    <div className="sticky top-0 z-40 border-b border-border bg-white px-4 py-3 shadow-sm">
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex min-w-[260px] flex-1 items-center gap-2 rounded-md border border-border bg-white px-3 py-2 text-sm">
          <Search className="h-4 w-4 text-muted-foreground" />
          <input
            value={props.q}
            onChange={(event) => props.setQ(event.target.value)}
            placeholder="Buscar código, descrição ou encargo..."
            className="w-full bg-transparent outline-none placeholder:text-muted-foreground"
          />
        </div>
        <PlainButton icon={<Filter className="h-4 w-4" />}>Filtros</PlainButton>
        <PlainButton
          icon={props.historyOpen ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
          onClick={() => props.setHistoryOpen(!props.historyOpen)}
        >
          {props.historyOpen ? "Recolher histórico" : "Mostrar histórico"}
        </PlainButton>
        <ToggleButton active={props.onlyVariation} onClick={() => props.setOnlyVariation(!props.onlyVariation)}>
          Somente variação
        </ToggleButton>
        <PlainButton
          icon={allOpen ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
          onClick={() => {
            props.setAdditionsOpen(!allOpen);
            props.setExclusionsOpen(!allOpen);
          }}
        >
          {allOpen ? "Recolher seções" : "Expandir seções"}
        </PlainButton>
        <div className="ml-auto inline-flex h-10 items-center gap-2 rounded-full border border-border bg-white px-4 text-sm font-semibold text-foreground">
          <CalendarDays className="h-4 w-4 text-primary" />
          Abril/2026
        </div>
      </div>
    </div>
  );
}

function Tabs({ activeTab, setActiveTab, checkIssue }: { activeTab: CsllTab; setActiveTab: (tab: CsllTab) => void; checkIssue: boolean }) {
  const tabs: { id: CsllTab; label: string; icon: React.ReactNode; alert?: boolean }[] = [
    { id: "memory", label: "Memória de Cálculo", icon: <Calculator className="h-4 w-4" /> },
    { id: "encargos", label: "Encargos de CSLL", icon: <Receipt className="h-4 w-4" /> },
    { id: "etr", label: "Reconciliação ETR", icon: <Columns3 className="h-4 w-4" /> },
    { id: "checks", label: "Checks / Validação", icon: <ShieldCheck className="h-4 w-4" />, alert: checkIssue },
  ];
  return (
    <div className="sticky top-[65px] z-30 border-b border-border bg-white px-4">
      <div className="flex flex-wrap items-end gap-1">
        {tabs.map((tab) => {
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={cn(
                "inline-flex h-11 items-center gap-2 border-b-2 px-3 text-sm font-semibold transition-colors",
                active ? "border-primary text-primary" : "border-transparent text-slate-600 hover:text-primary"
              )}
            >
              {tab.icon}
              {tab.label}
              {tab.alert && <TriangleAlert className="h-3.5 w-3.5 text-amber-600" />}
            </button>
          );
        })}
      </div>
    </div>
  );
}

function TabPanel({
  icon,
  title,
  subtitle,
  children,
  summary,
  status,
  statusTone,
}: {
  icon: React.ReactNode;
  title: string;
  subtitle: string;
  children: React.ReactNode;
  summary?: readonly (readonly [string, string])[];
  status?: string;
  statusTone?: "ok" | "warn";
}) {
  return (
    <div className="p-4">
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <span className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-slate-100 text-primary">{icon}</span>
        <div className="mr-auto">
          <div className="font-semibold text-foreground">{title}</div>
          <div className="text-xs text-muted-foreground">{subtitle}</div>
        </div>
        {summary?.map(([label, value]) => (
          <div key={label} className="rounded-md border border-border bg-slate-50 px-4 py-2">
            <div className="font-mono text-[10px] font-bold uppercase tracking-[0.16em] text-slate-500">{label}</div>
            <div className={cn("mt-1 text-right font-mono text-sm font-bold tabular-nums", isNegative(value) && "text-rose-600")}>{value}</div>
          </div>
        ))}
        {status && (
          <span className={cn("inline-flex h-9 items-center rounded-full border px-3 text-sm font-semibold", statusTone === "warn" ? "border-amber-200 bg-amber-50 text-amber-700" : "border-emerald-200 bg-emerald-50 text-emerald-700")}>
            {status}
          </span>
        )}
      </div>
      {children}
    </div>
  );
}

function SideTable({
  heads,
  rows,
  totalLabel,
  warnLabels = [],
  wide = false,
}: {
  heads: string[];
  rows: readonly string[][];
  totalLabel?: string;
  warnLabels?: string[];
  wide?: boolean;
}) {
  return (
    <div className="overflow-hidden rounded-md border border-border">
      <table className={cn("w-full border-separate border-spacing-0 text-[12px]", wide && "min-w-[760px]")}>
        <thead className="bg-slate-50">
          <tr>
            {heads.map((head, index) => (
              <th key={head} className={cn("border-b border-border px-3 py-2 text-left font-mono text-[10px] uppercase tracking-[0.18em] text-slate-600", index >= heads.length - 2 && "text-right")}>
                {head}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => {
            const label = row[1] ?? row[0];
            const total = totalLabel && label === totalLabel;
            const warn = warnLabels.includes(label) && row.some((value, valueIndex) => valueIndex > 0 && isNegative(value));
            return (
              <tr key={`${label}-${index}`} className={cn(total && "bg-[#eaf2fb] font-bold", warn && "bg-amber-50")}>
                {row.map((cell, cellIndex) => (
                  <td
                    key={`${label}-${cellIndex}`}
                    className={cn(
                      "border-b border-border px-3 py-2",
                      cellIndex >= row.length - 2 && "text-right font-mono tabular-nums",
                      isNegative(cell) && "text-rose-600"
                    )}
                  >
                    {cell || DASH}
                    {warn && cellIndex > 0 && isNegative(cell) && <TriangleAlert className="ml-2 inline h-3.5 w-3.5 text-amber-600" />}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function Param({ label, value, last = false }: { label: string; value: string; last?: boolean }) {
  return (
    <div className={cn("px-4 py-2", !last && "border-r border-border")}>
      <div className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted-foreground">{label}</div>
      <div className={cn("mt-1 font-mono text-sm font-bold tabular-nums", isNegative(value) ? "text-rose-600" : "text-primary")}>{value}</div>
    </div>
  );
}

function Th({ children, right = false, center = false, className }: { children: React.ReactNode; right?: boolean; center?: boolean; className?: string }) {
  return (
    <th className={cn("border-b border-border px-3 py-2 text-left font-mono text-[10px] font-bold uppercase tracking-[0.18em] text-slate-600", right && "text-right", center && "text-center", className)}>
      {children}
    </th>
  );
}

function NumCell({
  value,
  strong = false,
  calc = false,
  alt = false,
  formula,
}: {
  value: string;
  strong?: boolean;
  calc?: boolean;
  alt?: boolean;
  formula?: string;
}) {
  return (
    <td
      className={cn(
        "border-b border-border px-3 py-2 text-right font-mono tabular-nums",
        strong && "font-bold",
        alt && "bg-blue-50/70 text-primary-deep",
        isNegative(value) && "text-rose-600"
      )}
      title={formula ? `Formula preservada: ${formula}` : undefined}
    >
      <span className="inline-flex items-baseline justify-end gap-1 whitespace-nowrap">
        <span>{value || DASH}</span>
        <AltCalcBadge alt={alt} calc={calc} />
      </span>
    </td>
  );
}

function PlainButton({ icon, onClick, children }: { icon: React.ReactNode; onClick?: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="inline-flex h-10 items-center gap-2 rounded-md border border-border bg-white px-3 text-sm font-semibold text-foreground hover:border-primary/40 hover:text-primary"
    >
      {icon}
      {children}
    </button>
  );
}

function ToggleButton({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn("inline-flex h-10 items-center gap-2 rounded-md border px-3 text-sm font-semibold", active ? "border-primary bg-primary text-white" : "border-border bg-white text-foreground hover:border-primary/40")}
    >
      <span className={cn("h-4 w-8 rounded-full border p-0.5", active ? "border-white/60 bg-white/20" : "border-slate-300 bg-slate-100")}>
        <span className={cn("block h-2.5 w-2.5 rounded-full bg-current transition-transform", active && "translate-x-4")} />
      </span>
      {children}
    </button>
  );
}

function isNegative(value?: string) {
  return Boolean(value?.trim().startsWith("("));
}

function hasVariation(row: CsllMemoryRow) {
  const value = row.values.U;
  return Boolean(value && value !== DASH && value !== "0,00");
}

function formulaFor(row: CsllMemoryRow, col: string) {
  if (col === "R") return row.formulae[`R${row.sourceRow}`] ?? `P${row.sourceRow}-O${row.sourceRow}`;
  return row.formulae[`${col}${row.sourceRow}`];
}

function hasFormula(row: CsllMemoryRow, col: string) {
  return Boolean(formulaFor(row, col));
}

function columnWidth(col: string) {
  if (["E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "R", "U"].includes(col)) return "w-[130px]";
  if (["P", "T"].includes(col)) return "w-[150px]";
  return "w-[130px]";
}

function valueFor(row: CsllMemoryRow, col: string) {
  if (col === "O") return row.values.O ?? row.values.F ?? DASH;
  if (col === "R") return row.values.R ?? monthlyVariation(row);
  return row.values[col] ?? DASH;
}

function monthlyVariation(row: CsllMemoryRow) {
  const current = rawNumber(row.rawValues.P);
  const previous = rawNumber(row.rawValues.O ?? row.rawValues.F);
  if (current === null || previous === null) return DASH;
  return formatNumber(current - previous);
}

function rawNumber(value: number | string | null | undefined) {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function formatNumber(value: number) {
  if (Math.abs(value) < 0.005) return "0,00";
  const formatted = Math.abs(value).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return value < 0 ? `(${formatted})` : formatted;
}

function encargoTone(encargo: string) {
  const tone: Record<string, string> = {
    K: "border-slate-200 bg-slate-100 text-slate-700",
    C: "border-blue-200 bg-blue-50 text-primary",
    F: "border-violet-200 bg-violet-50 text-violet-700",
    L: "border-amber-200 bg-amber-50 text-amber-700",
    B: "border-emerald-200 bg-emerald-50 text-emerald-700",
    H: "border-teal-200 bg-teal-50 text-teal-700",
    I: "border-yellow-200 bg-yellow-50 text-yellow-700",
  };
  return tone[encargo] ?? "border-slate-200 bg-slate-50 text-slate-600";
}

function hasCheckIssue() {
  return [...CSLL_SHEET.checkContabil, ...CSLL_SHEET.checkFinal].some((row) => row.desc === "Diferença" && (isNegative(row.mes) || isNegative(row.ano)));
}

function isCsllTab(value: string | null): value is CsllTab {
  return value === "memory" || value === "encargos" || value === "etr" || value === "checks";
}
