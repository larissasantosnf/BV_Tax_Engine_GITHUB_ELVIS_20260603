// Check PDD — viewer real organizado como a aba da Dani.
// Nada é calculado no frontend: valores, fórmulas e flags vêm do backend.

import { useMemo, useState } from "react";
import { FileSpreadsheet, Search } from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { AltCalcBadge } from "@/components/bv/Badges";
import { usePeriod } from "@/lib/period-context";
import { cellDisplay, isCellObject, plainText } from "@/lib/sheet-shape";
import type { SheetCell, SheetPayload } from "@/lib/flask-api";
import { cn } from "@/lib/utils";

type ExcelRow = { number: number; cells: Record<string, unknown> };
type ColumnDef = { letter: string; label: string; kind?: "label" | "date" | "index" | "number" };
type BlockKey = "atacado" | "varejo" | "rt-base" | "rt-varejo" | "rt-atacado" | "compensados";

const ACUM_COLS: ColumnDef[] = [
  { letter: "B", label: "", kind: "index" },
  { letter: "C", label: "Patrimônio", kind: "number" },
  { letter: "D", label: "Resultado", kind: "number" },
  { letter: "E", label: "Diferença", kind: "number" },
  { letter: "F", label: "Legado", kind: "label" },
];

const MES_COLS: ColumnDef[] = [
  { letter: "H", label: "", kind: "index" },
  { letter: "I", label: "Patrimônio", kind: "number" },
  { letter: "J", label: "Resultado", kind: "number" },
  { letter: "K", label: "Diferença", kind: "number" },
  { letter: "L", label: "Legado", kind: "label" },
];

const RT_BASE_COLS: ColumnDef[] = [
  { letter: "O", label: "Data", kind: "date" },
  { letter: "P", label: "", kind: "index" },
  { letter: "Q", label: "SI", kind: "number" },
  { letter: "R", label: "Realização acum.", kind: "number" },
  { letter: "S", label: "Saldo remanesc.", kind: "number" },
];

const RT_VAREJO_COLS: ColumnDef[] = [
  { letter: "U", label: "Data", kind: "date" },
  { letter: "V", label: "", kind: "index" },
  { letter: "W", label: "SI", kind: "number" },
  { letter: "X", label: "Realização acum.", kind: "number" },
  { letter: "Y", label: "Saldo remanesc.", kind: "number" },
];

const RT_ATACADO_COLS: ColumnDef[] = [
  { letter: "AA", label: "Data", kind: "date" },
  { letter: "AB", label: "", kind: "index" },
  { letter: "AC", label: "SI", kind: "number" },
  { letter: "AD", label: "Realização acum.", kind: "number" },
  { letter: "AE", label: "Saldo remanesc.", kind: "number" },
];

const COMP_RT_COLS: ColumnDef[] = [
  { letter: "AG", label: "Parcela", kind: "number" },
  { letter: "AH", label: "IR", kind: "number" },
  { letter: "AI", label: "Realização acum.", kind: "number" },
  { letter: "AJ", label: "CS", kind: "number" },
  { letter: "AK", label: "Realização acum.", kind: "number" },
];

const COMP_EXCED_COLS: ColumnDef[] = [
  { letter: "AM", label: "Parcela", kind: "number" },
  { letter: "AN", label: "IR", kind: "number" },
  { letter: "AO", label: "Realização acum.", kind: "number" },
  { letter: "AP", label: "CS", kind: "number" },
  { letter: "AQ", label: "Realização acum.", kind: "number" },
];

const COMP_RT_CHECK_COLS: ColumnDef[] = [
  { letter: "AG", label: "Conta / referência", kind: "label" },
  { letter: "AH", label: "Tributo", kind: "label" },
  { letter: "AI", label: "Balancete", kind: "number" },
  { letter: "AJ", label: "CHECK", kind: "number" },
  { letter: "AK", label: "A contabilizar", kind: "number" },
];

const COMP_EXCED_CHECK_COLS: ColumnDef[] = [
  { letter: "AM", label: "Conta / referência", kind: "label" },
  { letter: "AN", label: "Tributo", kind: "label" },
  { letter: "AO", label: "Balancete", kind: "number" },
  { letter: "AP", label: "CHECK", kind: "number" },
  { letter: "AQ", label: "A contabilizar", kind: "number" },
];

const BLOCKS: Array<{ key: BlockKey; label: string; hint: string }> = [
  { key: "atacado", label: "Atacado + Fiança", hint: "movimentação acumulada e mês" },
  { key: "varejo", label: "Varejo", hint: "movimentação acumulada e mês" },
  { key: "rt-base", label: "Consumo RT · Ajuste de Base", hint: "cronograma de consumo" },
  { key: "rt-varejo", label: "Consumo RT · Varejo", hint: "cronograma de varejo" },
  { key: "rt-atacado", label: "Consumo RT · Atacado", hint: "cronograma de atacado" },
  { key: "compensados", label: "388 · Compensados", hint: "checks e realização" },
];

function cellAddress(v: unknown) {
  if (!isCellObject(v)) return "";
  return String((v as SheetCell).address ?? "");
}

function excelColumnLetter(value: unknown) {
  const match = cellAddress(value).match(/\$?([A-Z]+)\$?\d+/i);
  return match?.[1]?.toUpperCase() ?? "";
}

function excelRowNumberFromCell(value: unknown) {
  const match = cellAddress(value).match(/\$?[A-Z]+\$?(\d+)/i);
  return match ? Number(match[1]) : null;
}

function indexToColumn(index: number) {
  let n = index;
  let out = "";
  while (n > 0) {
    const mod = (n - 1) % 26;
    out = String.fromCharCode(65 + mod) + out;
    n = Math.floor((n - mod) / 26);
  }
  return out;
}

function rowNumberFromObject(row: Record<string, unknown>, fallback: number) {
  for (const value of Object.values(row)) {
    const n = excelRowNumberFromCell(value);
    if (n != null) return n;
  }
  return fallback;
}

function rowFromCellArray(row: SheetCell[], fallbackNumber: number): ExcelRow {
  const cells: Record<string, unknown> = {};
  row.forEach((cell, index) => {
    const letter = excelColumnLetter(cell) || indexToColumn(index + 1);
    cells[letter] = cell;
  });
  return { number: rowNumberFromObject(cells, fallbackNumber), cells };
}

function rowFromObject(row: Record<string, unknown>, fallbackNumber: number): ExcelRow {
  const cells: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(row)) {
    const letter = excelColumnLetter(value) || key.toUpperCase();
    cells[letter] = value;
  }
  return { number: rowNumberFromObject(cells, fallbackNumber), cells };
}

function buildRows(payload: SheetPayload): ExcelRow[] {
  const rawRows = (payload.rows ?? []) as unknown[];
  const source = rawRows.length > 0 ? rawRows : Array.isArray(payload.cells) ? (payload.cells as unknown[]) : [];
  return source
    .map((row, index) => (Array.isArray(row) ? rowFromCellArray(row as SheetCell[], index + 1) : rowFromObject((row ?? {}) as Record<string, unknown>, index + 1)))
    .filter((row) => row.number >= 1 && row.number <= 128)
    .sort((a, b) => a.number - b.number);
}

function cellAt(row: ExcelRow, letter: string) {
  return row.cells[letter];
}

function textAt(row: ExcelRow, letter: string) {
  return plainText(cellAt(row, letter));
}

function titleFrom(rows: ExcelRow[]) {
  const row = rows.find((r) => r.number === 2 || r.number === 3);
  return row ? textAt(row, "B") || "Conciliação de PDD por Legado" : "Conciliação de PDD por Legado";
}

function rowsBetween(rows: ExcelRow[], start: number, end: number) {
  return rows.filter((row) => row.number >= start && row.number <= end);
}

function rowsWithAny(rows: ExcelRow[], cols: ColumnDef[]) {
  return rows.filter((row) => cols.some((col) => plainText(cellAt(row, col.letter)).length > 0));
}

function countFormula(rows: ExcelRow[]) {
  return rows.reduce(
    (acc, row) =>
      acc +
      Object.values(row.cells).filter((value) => {
        if (!isCellObject(value)) return false;
        const cell = value as any;
        return !!(cell.formula ?? cell.formula_text);
      }).length,
    0,
  );
}

function searchMatch(row: ExcelRow, q: string) {
  if (!q) return true;
  return Object.values(row.cells).some((value) => plainText(value).toLowerCase().includes(q));
}

export function CheckPddRealView({ payload }: { payload: SheetPayload }) {
  const period = usePeriod();
  const [q, setQ] = useState("");
  const [active, setActive] = useState<BlockKey>("atacado");
  const rows = useMemo(() => buildRows(payload), [payload]);
  const query = q.trim().toLowerCase();
  const visibleRows = useMemo(() => rows.filter((row) => searchMatch(row, query)), [rows, query]);
  const atacadoRows = rowsBetween(visibleRows, 8, 24);
  const varejoRows = rowsBetween(visibleRows, 29, 41);
  const scheduleRows = rowsBetween(visibleRows, 7, 127);

  return (
    <AppShell>
      <CorporateHeader
        subtitle="Check PDD · conciliação de PDD por legado"
        fechamento={period.fechamento}
        back={{ to: "/dashboard", label: "Fechar sheet" }}
      />
      <PageBody>
        <SectionCard
          icon={<FileSpreadsheet className="h-4 w-4" />}
          title={titleFrom(rows).toUpperCase()}
          description="Estrutura preservada da sheet — blocos de PDD e cronogramas. Dados reais de /sheets/Check PDD."
          actions={
            <div className="relative">
              <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <input
                value={q}
                onChange={(event) => setQ(event.target.value)}
                placeholder="Pesquisar legado ou valor"
                className="h-9 w-80 rounded-lg border border-slate-200 bg-white pl-9 pr-3 text-[13px] text-slate-900 outline-none transition-colors focus:border-primary placeholder:text-slate-400"
              />
            </div>
          }
          noPadding
        >
          <div className="space-y-0 bg-white">
            <div className="border-b border-slate-200 bg-white px-4 py-3">
              <div className="grid gap-2 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-6">
                {BLOCKS.map((block) => (
                  <button
                    key={block.key}
                    type="button"
                    onClick={() => setActive(block.key)}
                    className={cn(
                      "rounded-lg border px-3 py-2 text-left transition-colors",
                      active === block.key
                        ? "border-primary bg-primary text-white shadow-sm"
                        : "border-slate-200 bg-white text-slate-900 hover:border-primary/40 hover:bg-slate-50",
                    )}
                  >
                    <span className="block font-display text-[12px] font-semibold tracking-tight">{block.label}</span>
                    <span className={cn("mt-0.5 block text-[10.5px]", active === block.key ? "text-white/75" : "text-slate-500")}>
                      {block.hint}
                    </span>
                  </button>
                ))}
              </div>
            </div>

            {active === "atacado" && (
              <PddSection title="Atacado + Fiança" description="Mesma leitura do Excel: acumulado e movimentação do mês lado a lado.">
                <div className="grid gap-4 xl:grid-cols-2">
                  <ExcelTable title="Movimentação Acumulado" rows={atacadoRows} columns={ACUM_COLS} totalRows={[23, 24]} />
                  <ExcelTable title="Movimentação Mês" rows={atacadoRows} columns={MES_COLS} totalRows={[23, 24]} />
                </div>
              </PddSection>
            )}

            {active === "varejo" && (
              <PddSection title="Varejo" description="Movimentação acumulada e mês, preservando o agrupamento da planilha.">
                <div className="grid gap-4 xl:grid-cols-2">
                  <ExcelTable title="Movimentação Acumulado" rows={varejoRows} columns={ACUM_COLS} totalRows={[40, 41]} />
                  <ExcelTable title="Movimentação Mês" rows={varejoRows} columns={MES_COLS} totalRows={[40, 41]} />
                </div>
              </PddSection>
            )}

            {active === "rt-base" && (
              <PddSection title="Consumo da RT · Ajuste de Base" description="Cronograma de consumo preservado da planilha.">
                <ExcelTable title="Consumo da RT · Ajuste de Base" rows={rowsWithAny(scheduleRows, RT_BASE_COLS)} columns={RT_BASE_COLS} dense />
              </PddSection>
            )}

            {active === "rt-varejo" && (
              <PddSection title="Consumo da RT · Varejo" description="Cronograma de consumo do varejo.">
                <ExcelTable title="Consumo da RT · Varejo" rows={rowsWithAny(scheduleRows, RT_VAREJO_COLS)} columns={RT_VAREJO_COLS} dense />
              </PddSection>
            )}

            {active === "rt-atacado" && (
              <PddSection title="Consumo da RT · Atacado" description="Cronograma de consumo do atacado.">
                <ExcelTable title="Consumo da RT · Atacado" rows={rowsWithAny(scheduleRows, RT_ATACADO_COLS)} columns={RT_ATACADO_COLS} dense />
              </PddSection>
            )}

            {active === "compensados" && (
              <PddSection title="388 · Compensados" description="Checks superiores e cronograma embaixo, como na planilha.">
                <div className="grid gap-4 xl:grid-cols-2">
                  <div className="space-y-3">
                    <ExcelTable title="Conciliação superior · 388 Compensado RT" rows={rowsBetween(rows, 2, 3)} columns={COMP_RT_CHECK_COLS} compact />
                    <ExcelTable title="388 · Compensado RT" rows={rowsWithAny(scheduleRows, COMP_RT_COLS)} columns={COMP_RT_COLS} dense />
                  </div>
                  <div className="space-y-3">
                    <ExcelTable title="Conciliação superior · 388 Compensado Excedente" rows={rowsBetween(rows, 2, 3)} columns={COMP_EXCED_CHECK_COLS} compact />
                    <ExcelTable title="388 · Compensado Excedente" rows={rowsWithAny(scheduleRows, COMP_EXCED_COLS)} columns={COMP_EXCED_COLS} dense />
                  </div>
                </div>
              </PddSection>
            )}
          </div>
        </SectionCard>
      </PageBody>
    </AppShell>
  );
}

function PddSection({ title, description, children }: { title: string; description?: string; children: React.ReactNode }) {
  return (
    <section className="bg-white">
      <header className="border-b border-slate-200 bg-info-soft/70 px-4 py-3">
        <h3 className="font-mono text-[12px] font-semibold uppercase tracking-[0.22em] text-primary-deep">{title}</h3>
        {description && <p className="mt-1 text-[12px] leading-tight text-slate-600">{description}</p>}
      </header>
      <div className="p-4">{children}</div>
    </section>
  );
}

function ExcelTable({
  title,
  rows,
  columns,
  totalRows = [],
  dense = false,
  compact = false,
}: {
  title: string;
  rows: ExcelRow[];
  columns: ColumnDef[];
  totalRows?: number[];
  dense?: boolean;
  compact?: boolean;
}) {
  const width = tableWidth(columns, compact ? "compact" : dense ? "dense" : "normal");
  return (
    <section className="overflow-hidden rounded-lg border border-slate-200 bg-white">
      <div className="border-b border-slate-200 bg-slate-50 px-4 py-3 text-center font-mono text-[10.5px] font-semibold uppercase tracking-[0.18em] text-slate-600">
        {title}
      </div>
      <div className="overflow-x-auto bg-white">
        <table
          className={cn("w-full border-collapse", compact ? "text-[11.5px]" : dense ? "text-[12px]" : "text-[12.5px]")}
          style={{ tableLayout: "fixed", minWidth: width }}
        >
          <colgroup>
            {columns.map((col) => (
              <col key={col.letter} style={{ width: columnWidth(col, compact ? "compact" : dense ? "dense" : "normal") }} />
            ))}
          </colgroup>
          <thead>
            <tr className="border-b border-slate-300 bg-slate-100 font-mono text-[10.5px] uppercase tracking-[0.16em] text-slate-700">
              {columns.map((col) => (
                <th key={col.letter} className="border-r border-white px-3 py-3 text-center last:border-r-0">
                  {col.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <TableRow key={`${title}-${row.number}`} row={row} columns={columns} total={totalRows.includes(row.number)} dense={dense || compact} />
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function TableRow({
  row,
  columns,
  total,
  dense,
}: {
  row: ExcelRow;
  columns: ColumnDef[];
  total: boolean;
  dense: boolean;
}) {
  return (
    <tr className={cn("border-b border-[#e3edf7]", total ? "bg-[#fde8d6] font-bold" : "bg-white")}>
      {columns.map((col) => (
        <DataCell key={col.letter} row={row} col={col} total={total} dense={dense} />
      ))}
    </tr>
  );
}

function DataCell({ row, col, total, dense }: { row: ExcelRow; col: ColumnDef; total: boolean; dense: boolean }) {
  const value = cellAt(row, col.letter);
  const display = cellDisplay(value);
  const text = normalizeDisplayText(display.text, col.kind);
  const numeric = col.kind === "number" || (display.isNumeric && col.kind !== "label" && col.kind !== "date");
  const isIndex = col.kind === "index";

  return (
    <td
      className={cn(
        "border-b border-r border-[#edf2f7] align-middle last:border-r-0",
        dense ? "px-2.5 py-2.5" : "px-3 py-3",
        "text-center",
        isIndex && "text-center font-bold text-red-600",
        col.kind === "date" && "text-center font-bold text-red-600",
        total && "border-t border-t-black bg-blue-50/80 font-bold text-primary-deep",
      )}
      title={display.tooltip ?? text}
    >
      <span
        className={cn(
          "inline-flex max-w-full items-baseline gap-1",
          "justify-center",
          numeric ? "font-mono tabular-nums" : "font-medium",
          text === "—" && "text-slate-400",
        )}
      >
        <span className="whitespace-nowrap">{text}</span>
        {(display.isAltered || display.isFormula) && (
          <span className="shrink-0 scale-75 origin-left">
            <AltCalcBadge alt={display.isAltered} calc={display.isFormula} />
          </span>
        )}
      </span>
    </td>
  );
}

function columnWidth(col: ColumnDef, size: "compact" | "dense" | "normal") {
  if (size === "compact") {
    if (col.kind === "label") return 128;
    if (col.kind === "index") return 62;
    return 118;
  }
  if (size === "dense") {
    if (col.kind === "date") return 118;
    if (col.kind === "index") return 58;
    if (col.kind === "label") return 150;
    return 142;
  }
  if (col.kind === "index") return 66;
  if (col.kind === "label") return 180;
  return 148;
}

function tableWidth(columns: ColumnDef[], size: "compact" | "dense" | "normal") {
  return columns.reduce((sum, col) => sum + columnWidth(col, size), 0);
}

function normalizeDisplayText(text: string, kind?: ColumnDef["kind"]) {
  if (kind !== "date") return text;
  const match = text.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (!match) return text;
  return `${match[3]}/${match[2]}/${match[1]}`;
}
