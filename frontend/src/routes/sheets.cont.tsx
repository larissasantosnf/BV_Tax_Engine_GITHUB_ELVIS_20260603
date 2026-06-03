import { createFileRoute } from "@tanstack/react-router";
import { withRealSheet } from "@/components/bv/RealSheetView";
import { Eye, EyeOff, Filter, Maximize2, Search, X } from "lucide-react";
import { AppShell, PageBody } from "@/components/bv/AppShell";
import { AltCalcBadge } from "@/components/bv/Badges";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import {
  CONT_SHEET,
  type ContAuxRow,
  type ContClosingRow,
  type ContFormulaKey,
  type ContLaunch,
} from "@/lib/cont-sheet-data";
import { cn } from "@/lib/utils";
import { useMemo, useState } from "react";

export const Route = createFileRoute("/sheets/cont")({
  head: () => ({ meta: [{ title: "CONT — BV Tax Engine" }] }),
  component: withRealSheet("CONT", CONT, { technical: true }),
});

type ConditionValue = "Sim" | "Não";
type ConditionState = Record<number, ConditionValue>;

type MainColumn = {
  key: ContFormulaKey | "sourceRow";
  label: string;
  align?: "left" | "center" | "right";
  className?: string;
};

const MAIN_COLUMNS: MainColumn[] = [
  { key: "sourceRow", label: "Linha", className: "w-[70px]" },
  { key: "seq", label: "Seq.", className: "w-[58px]" },
  { key: "dtMov", label: "Dt. Mov.", className: "w-[92px]" },
  { key: "codEvento", label: "Evento", className: "w-[84px]" },
  { key: "codLanc", label: "Lanç.", className: "w-[84px]" },
  { key: "emp", label: "Emp.", className: "w-[70px]" },
  { key: "agencia", label: "Ag.", className: "w-[72px]" },
  { key: "ctaDebito", label: "CTA Débito", className: "min-w-[225px]" },
  { key: "ctaCredito", label: "CTA Crédito", className: "min-w-[225px]" },
  { key: "historico", label: "Histórico", className: "min-w-[280px]" },
  { key: "complHist", label: "Compl. Hist.", className: "w-[112px]" },
  { key: "valLanc", label: "Val. Lanç.", align: "right", className: "min-w-[130px]" },
  { key: "rd", label: "RD", className: "w-[72px]" },
  { key: "rc", label: "RC", className: "w-[72px]" },
];

function CONT() {
  const [q, setQ] = useState("");
  const [onlyValue, setOnlyValue] = useState(false);
  const [showAux, setShowAux] = useState(true);
  const [mainModalOpen, setMainModalOpen] = useState(false);
  const [conditionState, setConditionState] = useState<ConditionState>(() =>
    Object.fromEntries(
      CONT_SHEET.conditions.map((condition) => [
        condition.sourceRow,
        condition.value === "Não" ? "Não" : "Sim",
      ]),
    ) as ConditionState,
  );

  const auxByRow = useMemo(
    () => new Map(CONT_SHEET.auxiliaryRows.map((row) => [row.sourceRow, row])),
    [],
  );

  const filteredRows = useMemo(() => {
    const needle = normalize(q);
    return CONT_SHEET.rows.filter((row) => {
      const aux = auxByRow.get(row.sourceRow);
      const text = normalize(
        [
          row.sourceRow,
          row.seq,
          row.dtMov,
          row.codEvento,
          row.codLanc,
          row.emp,
          row.agencia,
          row.ctaDebito,
          row.ctaCredito,
          row.historico,
          row.complHist,
          row.valLanc,
          aux?.valorOrigem,
          aux?.contaDebito,
          aux?.contaCredito,
          aux?.irpj,
          aux?.csll,
        ].join(" "),
      );
      if (needle && !text.includes(needle)) return false;
      if (onlyValue && !hasAnyValue(row, aux, conditionState)) return false;
      return true;
    });
  }, [auxByRow, conditionState, onlyValue, q]);

  const filteredAuxRows = useMemo(() => {
    const allowedRows = new Set(filteredRows.map((row) => row.sourceRow));
    return CONT_SHEET.auxiliaryRows.filter((row) => allowedRows.has(row.sourceRow));
  }, [filteredRows]);

  return (
    <AppShell>
      <CorporateHeader
        subtitle="CONT — Lançamentos contábeis gerados pela apuração"
        back={{ to: "/dashboard", label: "Fechar sheet" }}
      />
      <PageBody>
        <section className="mb-5 overflow-hidden rounded-lg border border-border bg-white shadow-sm">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-border px-4 py-3">
            <div>
              <div className="font-mono text-[10px] font-bold uppercase tracking-[0.24em] text-muted-foreground">
                CONT — parâmetros da sheet
              </div>
              <h1 className="mt-1 font-display text-lg font-semibold text-slate-950">{CONT_SHEET.title}</h1>
              <p className="mt-1 text-xs text-muted-foreground">
                {CONT_SHEET.subtitle}. Espelho modernizado, preservando ordem das linhas e quadros auxiliares.
              </p>
            </div>
            <div className="inline-flex items-center gap-2 rounded-full border border-border bg-white px-3 py-1.5 text-[11px] font-semibold text-slate-600">
              <AltCalcBadge alt /> Alterado
              <AltCalcBadge calc /> Calculado
            </div>
          </div>
          <div className="grid divide-y divide-border lg:grid-cols-2 lg:divide-x lg:divide-y-0">
            {CONT_SHEET.conditions.map((condition) => (
              <ConditionBox
                key={condition.sourceRow}
                condition={condition}
                value={conditionState[condition.sourceRow] ?? "Sim"}
                onChange={(value) =>
                  setConditionState((current) => ({ ...current, [condition.sourceRow]: value }))
                }
              />
            ))}
          </div>
        </section>

        <section className="overflow-hidden rounded-lg border border-border bg-white shadow-sm">
          <div className="sticky top-0 z-40 border-b border-border bg-white px-4 py-3 shadow-sm">
            <div className="flex flex-wrap items-center gap-2">
              <label className="relative min-w-[260px] flex-1">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <input
                  value={q}
                  onChange={(event) => setQ(event.target.value)}
                  placeholder="Buscar por lançamento, conta, histórico ou linha"
                  className="h-9 w-full rounded-md border border-border bg-white pl-9 pr-3 text-sm outline-none transition focus:border-primary focus:ring-2 focus:ring-primary/10"
                />
              </label>
              <ToolbarButton active={onlyValue} onClick={() => setOnlyValue(!onlyValue)}>
                <Filter className="h-3.5 w-3.5" />
                Somente com valor
              </ToolbarButton>
              <ToolbarButton active={showAux} onClick={() => setShowAux(!showAux)}>
                {showAux ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                {showAux ? "Ocultar quadros" : "Mostrar quadros"}
              </ToolbarButton>
            </div>
          </div>

          <div className="bg-[#f7fbff] p-4">
            <SheetBlock
              title="Tabela principal — lançamentos"
              subtitle="Colunas A:N da aba CONT, na mesma ordem física da planilha."
              actions={
                <IconButton title="Abrir tabela principal em tela cheia" onClick={() => setMainModalOpen(true)}>
                  <Maximize2 className="h-4 w-4" />
                </IconButton>
              }
            >
              <MainTable rows={filteredRows} auxByRow={auxByRow} conditionState={conditionState} />
            </SheetBlock>

            {showAux && (
              <div className="mt-5 space-y-5">
                <div className="grid gap-5 xl:grid-cols-2">
                  <SheetBlock title="Quadro auxiliar — VAL_LANC" subtitle="Coluna P da planilha.">
                    <AuxValueTable rows={filteredAuxRows} conditionState={conditionState} />
                  </SheetBlock>
                  <SheetBlock title="Quadro auxiliar — Nº conta" subtitle="Colunas R:S da planilha.">
                    <AuxAccountsTable rows={filteredAuxRows} />
                  </SheetBlock>
                </div>
                <div className="grid gap-5 xl:grid-cols-2">
                  <SheetBlock title="Quadro auxiliar — IRPJ / CSLL" subtitle="Colunas AD:AE da planilha.">
                    <AuxTaxTable rows={filteredAuxRows} conditionState={conditionState} />
                  </SheetBlock>
                  <SheetBlock title="Quadro auxiliar — raízes contábeis" subtitle="Colunas AG:AH da planilha.">
                    <AuxRootsTable rows={filteredAuxRows} />
                  </SheetBlock>
                </div>
                <SheetBlock
                  title="Fechamento — Despesa x IRPJ x CSLL"
                  subtitle="Tabela de conferência nas linhas 354 a 363 da aba CONT."
                >
                  <ClosingTable rows={CONT_SHEET.closingRows} />
                </SheetBlock>
              </div>
            )}
          </div>
        </section>

        {mainModalOpen && (
          <FullScreenTableModal
            rows={filteredRows}
            auxByRow={auxByRow}
            conditionState={conditionState}
            onClose={() => setMainModalOpen(false)}
          />
        )}
      </PageBody>
    </AppShell>
  );
}

function MainTable({
  rows,
  auxByRow,
  conditionState,
  className,
}: {
  rows: readonly ContLaunch[];
  auxByRow: Map<number, ContAuxRow>;
  conditionState: ConditionState;
  className?: string;
}) {
  let lastCategory = "";
  return (
    <div className={cn("max-h-[520px] overflow-auto bg-white", className)}>
      <table className="w-full min-w-[1540px] border-separate border-spacing-0 text-[12px]">
        <thead className="sticky top-0 z-30 bg-white shadow-sm [&_th]:bg-inherit">
          <tr>
            {MAIN_COLUMNS.map((column) => (
              <Th key={column.key} align={column.align} className={column.className}>
                {column.label}
              </Th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const showCategory = row.category !== lastCategory;
            lastCategory = row.category;
            const aux = auxByRow.get(row.sourceRow);
            return (
              <FragmentRow key={row.sourceRow} showCategory={showCategory} category={row.category}>
                <tr
                  className={cn(
                    "hover:bg-blue-50/40",
                    !hasAnyValue(row, aux, conditionState) && "text-slate-500",
                    disabledByCondition(row, aux, conditionState) && "bg-slate-50/70 opacity-75",
                  )}
                >
                  {MAIN_COLUMNS.map((column) => (
                    <MainCell
                      key={`${row.sourceRow}-${column.key}`}
                      row={row}
                      column={column}
                      aux={aux}
                      conditionState={conditionState}
                    />
                  ))}
                </tr>
              </FragmentRow>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function FullScreenTableModal({
  rows,
  auxByRow,
  conditionState,
  onClose,
}: {
  rows: readonly ContLaunch[];
  auxByRow: Map<number, ContAuxRow>;
  conditionState: ConditionState;
  onClose: () => void;
}) {
  return (
    <div className="fixed inset-0 z-[120] bg-slate-950/45 p-2 backdrop-blur-sm">
      <div className="flex h-[calc(100vh-16px)] w-full flex-col overflow-hidden rounded-lg border border-border bg-white shadow-2xl">
        <div className="flex items-start justify-between gap-4 border-b border-border bg-white px-5 py-3">
          <div>
            <div className="font-mono text-[10px] font-bold uppercase tracking-[0.24em] text-muted-foreground">
              CONT · tabela principal
            </div>
            <h3 className="mt-1 font-display text-lg font-semibold text-slate-950">
              Lançamentos contábeis
            </h3>
            <p className="mt-1 text-xs text-muted-foreground">
              Mesma grade da tela, em área ampliada para leitura e conferência.
            </p>
          </div>
          <IconButton title="Fechar modal" onClick={onClose}>
            <X className="h-4 w-4" />
          </IconButton>
        </div>
        <div className="min-h-0 flex-1 bg-[#f7fbff] p-2">
          <section className="flex h-full flex-col overflow-hidden rounded-lg border border-blue-100 bg-white shadow-sm">
            <div className="border-b border-blue-100 bg-[#eef6ff] px-4 py-3">
              <div className="font-mono text-[11px] font-bold uppercase tracking-[0.24em] text-primary-deep">
                Tabela principal — lançamentos
              </div>
              <div className="mt-1 text-xs text-slate-600">
                Visualização expandida das colunas A:N da aba CONT.
              </div>
            </div>
            <MainTable
              rows={rows}
              auxByRow={auxByRow}
              conditionState={conditionState}
              className="min-h-0 flex-1 max-h-none"
            />
          </section>
        </div>
      </div>
    </div>
  );
}

function FragmentRow({
  showCategory,
  category,
  children,
}: {
  showCategory: boolean;
  category: string;
  children: React.ReactNode;
}) {
  return (
    <>
      {showCategory && (
        <tr>
          <td colSpan={MAIN_COLUMNS.length} className="border-y border-blue-100 bg-[#eef6ff] px-4 py-2">
            <div className="font-mono text-[11px] font-bold uppercase tracking-[0.22em] text-primary-deep">
              {category}
            </div>
          </td>
        </tr>
      )}
      {children}
    </>
  );
}

function MainCell({
  row,
  column,
  aux,
  conditionState,
}: {
  row: ContLaunch;
  column: MainColumn;
  aux?: ContAuxRow;
  conditionState: ConditionState;
}) {
  if (column.key === "sourceRow") {
    return <td className="border-b border-border px-3 py-2 font-mono text-[11px] text-slate-500">{row.sourceRow}</td>;
  }
  const value = column.key === "valLanc" ? effectiveMainValue(row, aux, conditionState) : row[column.key];
  const formula = row.formulas[column.key];
  const isValue = column.key === "valLanc";
  const isCode = ["seq", "dtMov", "codEvento", "codLanc", "emp", "agencia", "ctaDebito", "ctaCredito", "rd", "rc"].includes(column.key);
  return (
    <td
      title={formula || undefined}
      className={cn(
        "border-b border-border px-3 py-2",
        column.align === "right" && "text-right",
        isCode && "font-mono text-[11px] tabular-nums text-primary-deep",
        isValue && valueClass("font-mono tabular-nums", value),
        column.key === "historico" && "font-semibold text-slate-900",
      )}
    >
      {display(value)}
      <AltCalcBadge calc={Boolean(formula)} alt={isValue && isNonZero(value)} />
    </td>
  );
}

function AuxValueTable({ rows, conditionState }: { rows: readonly ContAuxRow[]; conditionState: ConditionState }) {
  return (
    <MiniTable heads={["Linha", "Histórico", "VAL_LANC"]}>
      {rows.map((row) => {
        const value = effectiveAuxValue(row, "valorOrigem", conditionState);
        return (
          <tr key={`value-${row.sourceRow}`} className="hover:bg-blue-50/40">
            <MiniCell code>{row.sourceRow}</MiniCell>
            <MiniCell>{row.historico || "-"}</MiniCell>
            <MiniCell right negative={isNegative(value)}>
              {display(value)}
              <AltCalcBadge calc={Boolean(row.formulas.valorOrigem)} alt={isNonZero(value)} />
            </MiniCell>
          </tr>
        );
      })}
    </MiniTable>
  );
}

function AuxAccountsTable({ rows }: { rows: readonly ContAuxRow[] }) {
  return (
    <MiniTable heads={["Linha", "Nº conta", "Nº conta"]}>
      {rows.map((row) => (
        <tr key={`accounts-${row.sourceRow}`} className="hover:bg-blue-50/40">
          <MiniCell code>{row.sourceRow}</MiniCell>
          <MiniCell code>{display(row.contaDebito)}</MiniCell>
          <MiniCell code>{display(row.contaCredito)}</MiniCell>
        </tr>
      ))}
    </MiniTable>
  );
}

function AuxTaxTable({ rows, conditionState }: { rows: readonly ContAuxRow[]; conditionState: ConditionState }) {
  return (
    <MiniTable heads={["Linha", "IRPJ", "CSLL"]}>
      {rows.map((row) => {
        const irpj = effectiveAuxValue(row, "irpj", conditionState);
        const csll = effectiveAuxValue(row, "csll", conditionState);
        return (
          <tr key={`tax-${row.sourceRow}`} className="hover:bg-blue-50/40">
            <MiniCell code>{row.sourceRow}</MiniCell>
            <MiniCell right negative={isNegative(irpj)}>
              {display(irpj)}
              <AltCalcBadge calc={Boolean(row.formulas.irpj)} alt={isNonZero(irpj)} />
            </MiniCell>
            <MiniCell right negative={isNegative(csll)}>
              {display(csll)}
              <AltCalcBadge calc={Boolean(row.formulas.csll)} alt={isNonZero(csll)} />
            </MiniCell>
          </tr>
        );
      })}
    </MiniTable>
  );
}

function AuxRootsTable({ rows }: { rows: readonly ContAuxRow[] }) {
  return (
    <MiniTable heads={["Linha", "Débito", "Crédito"]}>
      {rows.map((row) => (
        <tr key={`roots-${row.sourceRow}`} className="hover:bg-blue-50/40">
          <MiniCell code>{row.sourceRow}</MiniCell>
          <MiniCell code red>{display(row.raizDebito)}</MiniCell>
          <MiniCell code red>{display(row.raizCredito)}</MiniCell>
        </tr>
      ))}
    </MiniTable>
  );
}

function ClosingTable({ rows }: { rows: readonly ContClosingRow[] }) {
  return (
    <MiniTable heads={["Despesa", "IRPJ", "CSLL"]} maxHeight="none">
      {rows.map((row) => {
        const isTotal = /total|dif|base/i.test(row.label);
        return (
          <tr key={`closing-${row.sourceRow}`} className={cn(isTotal && "bg-[#eef6ff] font-semibold")}>
            <MiniCell>{row.label}</MiniCell>
            <MiniCell right negative={isNegative(row.irpj)}>
              {display(row.irpj)}
              <AltCalcBadge calc={Boolean(row.formulas.irpj)} />
            </MiniCell>
            <MiniCell right negative={isNegative(row.csll)}>
              {display(row.csll)}
              <AltCalcBadge calc={Boolean(row.formulas.csll)} />
            </MiniCell>
          </tr>
        );
      })}
    </MiniTable>
  );
}

function SheetBlock({
  title,
  subtitle,
  actions,
  children,
}: {
  title: string;
  subtitle: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section className="overflow-hidden rounded-lg border border-border bg-white shadow-sm">
      <div className="flex items-start justify-between gap-3 border-b border-blue-100 bg-[#eef6ff] px-4 py-3">
        <div>
          <div className="font-mono text-[11px] font-bold uppercase tracking-[0.24em] text-primary-deep">{title}</div>
          <div className="mt-1 text-xs text-slate-600">{subtitle}</div>
        </div>
        {actions && <div className="shrink-0">{actions}</div>}
      </div>
      {children}
    </section>
  );
}

function IconButton({ title, onClick, children }: { title: string; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      title={title}
      aria-label={title}
      onClick={onClick}
      className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-blue-200 bg-white text-primary shadow-sm transition hover:border-primary/50 hover:bg-blue-50"
    >
      {children}
    </button>
  );
}

function MiniTable({
  heads,
  children,
  maxHeight = "360px",
}: {
  heads: string[];
  children: React.ReactNode;
  maxHeight?: string;
}) {
  return (
    <div className="overflow-auto bg-white" style={{ maxHeight }}>
      <table className="w-full min-w-[520px] border-separate border-spacing-0 text-[12px]">
        <thead className="sticky top-0 z-10 bg-white shadow-sm [&_th]:bg-inherit">
          <tr>
            {heads.map((head, index) => (
              <Th key={head} align={index === 0 ? "left" : index > 1 ? "right" : "left"}>
                {head}
              </Th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

function MiniCell({
  children,
  right,
  code,
  negative,
  red,
}: {
  children: React.ReactNode;
  right?: boolean;
  code?: boolean;
  negative?: boolean;
  red?: boolean;
}) {
  return (
    <td
      className={cn(
        "border-b border-border px-3 py-2",
        right && "text-right",
        code && "font-mono text-[11px] tabular-nums text-primary-deep",
        negative && "font-mono text-red-600",
        red && "text-red-600",
      )}
    >
      {children}
    </td>
  );
}

function ConditionBox({
  condition,
  value,
  onChange,
}: {
  condition: (typeof CONT_SHEET.conditions)[number];
  value: ConditionValue;
  onChange: (value: ConditionValue) => void;
}) {
  const on = value === "Sim";
  const changed = value !== condition.value;
  return (
    <div className="flex min-h-[84px] items-start justify-between gap-4 bg-white px-4 py-3">
      <div className="min-w-0">
        <div>
          <div className="font-mono text-[9.5px] uppercase tracking-[0.18em] text-muted-foreground">
            CONT!{condition.sourceRow}
          </div>
          <div className="mt-1 text-[12px] font-semibold text-slate-900">{condition.label}</div>
        </div>
        <div className="inline-flex shrink-0 rounded-full border border-border bg-slate-50 p-0.5">
          {(["Sim", "Não"] as const).map((option) => (
            <button
              key={option}
              type="button"
              onClick={() => onChange(option)}
              className={cn(
                "h-7 rounded-full px-3 text-[11px] font-bold transition",
                value === option
                  ? option === "Sim"
                    ? "bg-success-soft text-success"
                    : "bg-warning-soft text-warning-foreground"
                  : "text-slate-500 hover:text-primary",
              )}
            >
              {option}
            </button>
          ))}
        </div>
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
        <span className="font-mono">flag {on ? "1,00" : "0,00"}</span>
        <AltCalcBadge calc={Boolean(condition.formula)} />
        <AltCalcBadge alt={changed} />
        <span className="ml-auto text-[10px] uppercase tracking-[0.12em] text-slate-400">prévia local</span>
      </div>
    </div>
  );
}

function ToolbarButton({ active, onClick, children }: { active?: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        "inline-flex h-9 items-center gap-2 rounded-full border px-3 text-[12px] font-semibold transition",
        active ? "border-primary/40 bg-primary text-white shadow-sm" : "border-border bg-white text-slate-800 hover:border-primary/40 hover:text-primary",
      )}
    >
      {children}
    </button>
  );
}

function Th({ children, align = "left", className }: { children: React.ReactNode; align?: "left" | "center" | "right"; className?: string }) {
  return (
    <th
      className={cn(
        "border-b border-border px-3 py-3 font-mono text-[10px] font-bold uppercase tracking-[0.22em] text-slate-600",
        align === "right" && "text-right",
        align === "center" && "text-center",
        align === "left" && "text-left",
        className,
      )}
    >
      {children}
    </th>
  );
}

function display(value: string | number | undefined) {
  const text = `${value ?? ""}`.trim();
  return text || "-";
}

function isNonZero(value: string | undefined) {
  const text = `${value ?? ""}`.trim();
  if (!text || text === "-") return false;
  const normalized = text.replace(/[().]/g, "").replace(",", ".");
  const numeric = Number(normalized);
  return Number.isFinite(numeric) && Math.abs(numeric) > 0.004;
}

function isNegative(value: string | undefined) {
  return `${value ?? ""}`.includes("(") || `${value ?? ""}`.startsWith("-");
}

function valueClass(base: string, value?: string) {
  return cn(base, isNegative(value) ? "text-red-600" : "text-slate-950");
}

function normalize(value: string) {
  return value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
}

function hasAnyValue(row: ContLaunch, aux: ContAuxRow | undefined, conditionState: ConditionState) {
  return [
    effectiveMainValue(row, aux, conditionState),
    effectiveAuxValue(aux, "valorOrigem", conditionState),
    effectiveAuxValue(aux, "irpj", conditionState),
    effectiveAuxValue(aux, "csll", conditionState),
  ].some(isNonZero);
}

function effectiveMainValue(row: ContLaunch, aux: ContAuxRow | undefined, conditionState: ConditionState) {
  return disabledByCondition(row, aux, conditionState) ? "0,00" : row.valLanc;
}

function effectiveAuxValue(
  row: ContAuxRow | undefined,
  key: "valorOrigem" | "irpj" | "csll",
  conditionState: ConditionState,
) {
  if (!row) return "";
  return disabledByCondition(undefined, row, conditionState) ? "0,00" : row[key];
}

function disabledByCondition(
  row: ContLaunch | undefined,
  aux: ContAuxRow | undefined,
  conditionState: ConditionState,
) {
  const formulas = [
    ...Object.values(row?.formulas ?? {}),
    ...Object.values(aux?.formulas ?? {}),
  ].join(" ");
  if ((conditionState[2] ?? "Sim") === "Não" && /\$?O\$?2\b/i.test(formulas)) return true;
  if ((conditionState[3] ?? "Sim") === "Não" && /\$?O\$?3\b/i.test(formulas)) return true;
  return false;
}
