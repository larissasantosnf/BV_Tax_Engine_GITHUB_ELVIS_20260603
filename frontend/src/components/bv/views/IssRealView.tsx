// ISS — viewer fiel à aba ISS, com os mesmos dados reais de /sheets/ISS.
// A UI não calcula: apenas separa visualmente as faixas da planilha da Dani.

import { Fragment, useMemo, useState } from "react";
import { Calculator, Search } from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { AltCalcBadge } from "@/components/bv/Badges";
import { usePeriod } from "@/lib/period-context";
import { cellDisplay, isCellObject, normalizeSheet, plainText } from "@/lib/sheet-shape";
import type { SheetCell, SheetColumn, SheetPayload } from "@/lib/flask-api";
import { cn } from "@/lib/utils";

type CellMap = Map<string, unknown>;
type RowMap = { rowNumber: number; cells: CellMap };

type IssModel = {
  rows: RowMap[];
  periodoAtual: string;
  periodoAnterior: string;
};

type TableColumn = {
  key: string;
  label: string;
  width: string;
  align?: "left" | "center" | "right";
  kind?: "text" | "code" | "value" | "spacer";
};

type TableBlock = {
  key: string;
  title: string;
  subtitle?: string;
  rows: RowMap[];
  columns: TableColumn[];
  showTitle?: boolean;
  showHeader?: boolean;
  gapBefore?: boolean;
  rowClass?: (row: RowMap) => string;
  cellFor: (row: RowMap, col: TableColumn) => unknown;
  emptyMessage?: string;
};

const ISS_COL = {
  cosif: "255px",
  descricao: "350px",
  codigo: "150px",
  leftWide: "605px",
  gap: "28px",
  atual: "180px",
  anterior: "170px",
  diferenca: "190px",
};

function norm(s: string) {
  return s
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

function hasUseful(v: unknown) {
  const t = plainText(v);
  return !!t && t !== "—" && t !== "-";
}

function isRawMatrix(payload: SheetPayload) {
  const rows = (payload.rows ?? []) as unknown[];
  return rows.length > 0 && Array.isArray(rows[0]);
}

function addressParts(cell: unknown): { col: string; row: number } | null {
  if (!isCellObject(cell)) return null;
  const address = String((cell as SheetCell).address ?? "");
  const m = /^([A-Z]+)(\d+)$/i.exec(address);
  if (!m) return null;
  return { col: m[1].toUpperCase(), row: Number(m[2]) };
}

function indexToCol(index: number) {
  let n = index + 1;
  let s = "";
  while (n > 0) {
    const r = (n - 1) % 26;
    s = String.fromCharCode(65 + r) + s;
    n = Math.floor((n - 1) / 26);
  }
  return s;
}

function rowFromArray(raw: unknown[], fallbackRow: number): RowMap {
  const cells = new Map<string, unknown>();
  let rowNumber = fallbackRow;
  raw.forEach((cell, index) => {
    const parsed = addressParts(cell);
    const col = parsed?.col ?? indexToCol(index);
    if (parsed?.row) rowNumber = parsed.row;
    cells.set(col, cell);
  });
  return { rowNumber, cells };
}

function findCol(columns: SheetColumn[], patterns: RegExp[]) {
  return columns.find((c) => patterns.some((p) => p.test(norm(String(c.label ?? c.key))))) ?? null;
}

function rowFromObject(
  row: Record<string, unknown>,
  index: number,
  mapping: Record<string, SheetColumn | null>,
): RowMap {
  const cells = new Map<string, unknown>();
  cells.set("B", mapping.cosif ? row[mapping.cosif.key] : undefined);
  cells.set("C", mapping.descricao ? row[mapping.descricao.key] : undefined);
  cells.set("D", mapping.codigo ? row[mapping.codigo.key] : undefined);
  cells.set("F", mapping.atual ? row[mapping.atual.key] : undefined);
  cells.set("H", mapping.anterior ? row[mapping.anterior.key] : undefined);
  cells.set("I", mapping.diferenca ? row[mapping.diferenca.key] : undefined);
  return { rowNumber: index + 1, cells };
}

function buildModel(payload: SheetPayload): IssModel {
  let rows: RowMap[] = [];

  if (isRawMatrix(payload)) {
    rows = ((payload.rows ?? []) as unknown as unknown[][])
      .map((raw, index) => rowFromArray(raw, index + 1))
      .filter((row) => Array.from(row.cells.values()).some(hasUseful));
  } else {
    const normalized = normalizeSheet(payload);
    const mapping = {
      cosif: findCol(normalized.columns, [/cosif/, /conta/]) ?? normalized.columns[0] ?? null,
      descricao: findCol(normalized.columns, [/descri/, /natureza/]) ?? normalized.columns[1] ?? null,
      codigo: findCol(normalized.columns, [/desif/, /c[oó]digo.*sp/, /servi[cç]o/]) ?? normalized.columns[2] ?? null,
      atual: findCol(normalized.columns, [/v\.?\s*atual/, /consolidado/, /atual/]) ?? normalized.columns[3] ?? null,
      anterior: findCol(normalized.columns, [/anterior/]) ?? normalized.columns[4] ?? null,
      diferenca: findCol(normalized.columns, [/diferen/, /atual.*anterior/, /varia/]) ?? normalized.columns[5] ?? null,
    };
    rows = normalized.rows
      .map((row, index) => rowFromObject(row, index + 1, mapping))
      .filter((row) => Array.from(row.cells.values()).some(hasUseful));
  }

  const header = rows.find((row) => row.rowNumber === 5);
  const periodoAtual = cleanHeader(plainText(header?.cells.get("F"))) || "Consolidado V.Atual";
  const periodoAnterior = cleanHeader(plainText(header?.cells.get("H"))) || "V. Anterior";
  return { rows, periodoAtual, periodoAnterior };
}

function between(model: IssModel, start: number, end: number) {
  return model.rows.filter((row) => row.rowNumber >= start && row.rowNumber <= end);
}

function get(row: RowMap, col: string) {
  return row.cells.get(col);
}

function rowText(row: RowMap) {
  return ["B", "C", "D", "F", "H", "I"].map((col) => plainText(get(row, col))).join(" ");
}

function cleanHeader(text: string) {
  return text.replace(/\s+/g, " ").trim();
}

function isTotalRow(row: RowMap) {
  const text = norm(rowText(row));
  return /total|diferenca|base de calculo|descricao - iss|softpar|iss a recolher/.test(text);
}

function isIssMergedTitleRow(row: RowMap) {
  return [66, 69, 71, 72, 88, 92, 97, 98].includes(row.rowNumber);
}

function isIssDarkRow(row: RowMap) {
  return row.rowNumber === 68;
}

function isImportantAccount(row: RowMap) {
  const text = norm(`${plainText(get(row, "B"))} ${plainText(get(row, "C"))}`);
  return /rendas adm|rendas servicos|rendas de prestacao|comissoes - fiancas/.test(text);
}

function visibleRows(rows: RowMap[], q: string) {
  const needle = q.trim().toLowerCase();
  if (!needle) return rows;
  return rows.filter((row) => rowText(row).toLowerCase().includes(needle));
}

export function IssRealView({ payload }: { payload: SheetPayload }) {
  const period = usePeriod();
  const [q, setQ] = useState("");
  const model = useMemo(() => buildModel(payload), [payload]);

  const blocks = useMemo<TableBlock[]>(() => {
    const baseColumns = [
      { key: "cosif", label: "COSIF", width: ISS_COL.cosif, kind: "code" as const },
      { key: "descricao", label: "Descrição", width: ISS_COL.descricao, kind: "text" as const },
      { key: "codigo", label: "Código SP · DESIF", width: ISS_COL.codigo, align: "center" as const, kind: "code" as const },
      { key: "gap-a", label: "", width: ISS_COL.gap, kind: "spacer" as const },
      { key: "atual", label: model.periodoAtual, width: ISS_COL.atual, align: "center" as const, kind: "value" as const },
      { key: "gap-b", label: "", width: ISS_COL.gap, kind: "spacer" as const },
      { key: "anterior", label: model.periodoAnterior, width: ISS_COL.anterior, align: "center" as const, kind: "value" as const },
      { key: "diferenca", label: "V. Atual × V. Anterior", width: ISS_COL.diferenca, align: "center" as const, kind: "value" as const },
    ];
    const calcColumns = [
      { key: "descricao", label: "Descrição", width: ISS_COL.leftWide, kind: "text" as const },
      { key: "codigo", label: "Serviço / Alíquota", width: ISS_COL.codigo, align: "center" as const, kind: "code" as const },
      { key: "gap-a", label: "", width: ISS_COL.gap, kind: "spacer" as const },
      { key: "atual", label: model.periodoAtual, width: ISS_COL.atual, align: "center" as const, kind: "value" as const },
      { key: "gap-b", label: "", width: ISS_COL.gap, kind: "spacer" as const },
      { key: "anterior", label: model.periodoAnterior, width: ISS_COL.anterior, align: "center" as const, kind: "value" as const },
      { key: "diferenca", label: "Diferença", width: ISS_COL.diferenca, align: "center" as const, kind: "value" as const },
    ];
    const baseServicoColumns = [
      { key: "descricao", label: "DESCRIÇÃO - Base de Calculo por Serviço", width: ISS_COL.leftWide, kind: "text" as const },
      { key: "codigo", label: "SERVIÇO", width: ISS_COL.codigo, align: "center" as const, kind: "code" as const },
      { key: "gap-a", label: "", width: ISS_COL.gap, kind: "spacer" as const },
      { key: "atual", label: "TOTAL", width: ISS_COL.atual, align: "center" as const, kind: "value" as const },
      { key: "gap-b", label: "", width: ISS_COL.gap, kind: "spacer" as const },
      { key: "anterior", label: "TOTAL", width: ISS_COL.anterior, align: "center" as const, kind: "value" as const },
      { key: "diferenca", label: "", width: ISS_COL.diferenca, align: "center" as const, kind: "value" as const },
    ];
    const accountingColumns = [
      { key: "cosif", label: "Conta", width: ISS_COL.cosif, kind: "code" as const },
      { key: "descricao", label: "Descrição", width: ISS_COL.descricao, kind: "text" as const },
      { key: "codigo", label: "", width: ISS_COL.codigo, align: "center" as const, kind: "code" as const },
      { key: "gap-a", label: "", width: ISS_COL.gap, kind: "spacer" as const },
      { key: "atual", label: model.periodoAtual, width: ISS_COL.atual, align: "center" as const, kind: "value" as const },
      { key: "gap-b", label: "", width: ISS_COL.gap, kind: "spacer" as const },
      { key: "anterior", label: model.periodoAnterior, width: ISS_COL.anterior, align: "center" as const, kind: "value" as const },
      { key: "diferenca", label: "Diferença", width: ISS_COL.diferenca, align: "center" as const, kind: "value" as const },
    ];

    return [
      {
        key: "receitas",
        title: "RECEITAS DE PRESTAÇÃO DE SERVIÇOS",
        subtitle: "Linhas COSIF e DESIF da base do ISS.",
        rows: between(model, 6, 69),
        columns: baseColumns,
        rowClass: (row) =>
          cn(
            isImportantAccount(row) && "bg-blue-50/90 font-bold",
            isTotalRow(row) && "bg-blue-50/90 font-bold",
            row.rowNumber === 66 && "border-t border-blue-200",
            row.rowNumber === 68 && "border-t-[18px] border-t-white bg-blue-100 text-primary-deep font-bold",
            row.rowNumber === 69 && "bg-blue-50/90 font-bold",
          ),
        cellFor: cellForStandard,
      },
      {
        key: "rendas",
        title: "CONCILIAÇÃO DAS RENDAS",
        subtitle: "Rendas de prestação de serviços e diferença com a composição da base.",
        rows: between(model, 71, 72),
        columns: accountingColumns,
        showTitle: false,
        showHeader: false,
        gapBefore: true,
        rowClass: () => "bg-blue-50/90 font-bold",
        cellFor: cellForStandard,
      },
      {
        key: "base",
        title: "BASE DE CÁLCULO POR SERVIÇO",
        subtitle: "Agrupamento por item da LC 116/2003.",
        rows: between(model, 75, 88),
        columns: baseServicoColumns,
        gapBefore: true,
        rowClass: (row) => cn(isTotalRow(row) && "bg-blue-50/90 font-bold"),
        cellFor: cellForStandard,
      },
      {
        key: "iss",
        title: "ISS A RECOLHER",
        subtitle: "Linhas de alíquota e total do imposto.",
        rows: between(model, 89, 92),
        columns: calcColumns,
        rowClass: (row) =>
          cn(
            isTotalRow(row) && "bg-blue-50/90 font-bold",
            row.rowNumber === 97 && "border-t-[22px] border-t-white",
          ),
        cellFor: cellForStandard,
      },
      {
        key: "contabil",
        title: "CONCILIAÇÃO CONTÁBIL",
        subtitle: "Contábil, obrigação legal, Softpar ISS e diferença final.",
        rows: between(model, 94, 98),
        columns: accountingColumns,
        gapBefore: true,
        rowClass: (row) => cn(isTotalRow(row) && "bg-blue-50/90 font-bold"),
        cellFor: cellForStandard,
      },
    ];
  }, [model]);

  return (
    <AppShell>
      <CorporateHeader
        subtitle="Apuração do imposto sobre serviços e conciliação por contas COSIF e código DESIF."
        fechamento={period.fechamento}
        back={{ to: "/dashboard", label: "Fechar sheet" }}
      />
      <PageBody>
        <SectionCard
          icon={<Calculator className="h-4 w-4" />}
          title="ISS - APURAÇÃO DO IMPOSTO SOBRE SERVIÇOS"
          description="Estrutura preservada da sheet ISS. Dados reais de /sheets/ISS; fórmulas ficam no tooltip."
          actions={
            <div className="flex items-center gap-3">
              <LegendBadges />
              <div className="relative">
                <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                <input
                  value={q}
                  onChange={(e) => setQ(e.target.value)}
                  placeholder="Pesquisar conta, serviço ou DESIF"
                  className="h-9 w-80 rounded-lg border border-slate-200 bg-white pl-9 pr-3 text-[13px] text-slate-900 outline-none transition-colors focus:border-primary placeholder:text-slate-400"
                />
              </div>
            </div>
          }
          noPadding
        >
          <div className="space-y-0">
            {blocks.map((block) => (
              <IssBlockTable key={block.key} block={{ ...block, rows: visibleRows(block.rows, q) }} />
            ))}
          </div>
        </SectionCard>
      </PageBody>
    </AppShell>
  );
}

function cellForStandard(row: RowMap, col: TableColumn) {
  if (col.key === "cosif") return get(row, "B");
  if (col.key === "descricao") return firstUseful(row, ["C", "B"]);
  if (col.key === "codigo") return get(row, "D");
  if (col.key === "atual") return get(row, "F");
  if (col.key === "anterior") return get(row, "H");
  if (col.key === "diferenca") return get(row, "I");
  return null;
}

function firstUseful(row: RowMap, cols: string[]) {
  for (const col of cols) {
    const v = get(row, col);
    if (hasUseful(v)) return v;
  }
  return null;
}

function IssBlockTable({ block }: { block: TableBlock }) {
  if (!block.rows.length) return null;
  const minWidth = block.columns.reduce((sum, col) => sum + Number(col.width.replace("px", "")), 0);
  return (
    <div className={cn("border-b border-slate-200 last:border-b-0", block.gapBefore && "border-t-[18px] border-t-white")}>
      {block.showTitle !== false && (
      <div className="bg-info-soft/70 px-4 py-3">
        <div className="flex flex-wrap items-end justify-between gap-2">
          <div>
            <div className="font-mono text-[12px] font-semibold uppercase tracking-[0.22em] text-primary-deep">
              {block.title}
            </div>
            {block.subtitle && <div className="mt-0.5 text-[11px] text-slate-500">{block.subtitle}</div>}
          </div>
          <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500">
            {block.rows.length} linhas
          </span>
        </div>
      </div>
      )}
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-[12px]" style={{ minWidth, tableLayout: "fixed" }}>
          <colgroup>
            {block.columns.map((col) => (
              <col key={col.key} style={{ width: col.width }} />
            ))}
          </colgroup>
          {block.showHeader !== false && (
          <thead>
            <tr className="border-b border-slate-300 bg-slate-50 font-mono text-[10.5px] uppercase tracking-[0.18em] text-slate-600">
              {block.columns.map((col) => (
                <th
                  key={col.key}
                  className={cn(
                    "px-3 py-3",
                    col.kind === "spacer" && "border-x border-white bg-white p-0",
                    alignClass(col.align ?? (col.kind === "value" ? "center" : "left")),
                  )}
                >
                  {col.label}
                </th>
              ))}
            </tr>
          </thead>
          )}
          <tbody>
            {block.rows.map((row) => (
              <Fragment key={row.rowNumber}>
                {row.rowNumber === 97 && (
                  <tr aria-hidden="true">
                    <td colSpan={block.columns.length} className="h-5 bg-white p-0" />
                  </tr>
                )}
                <tr className={cn("border-b border-slate-100 last:border-b-0", block.rowClass?.(row))}>
                  {renderIssRowCells(row, block)}
                </tr>
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function renderIssRowCells(row: RowMap, block: TableBlock) {
  const valueColumns = block.columns.filter((col) => col.kind === "value");
  const firstSpacerIndex = block.columns.findIndex((col) => col.kind === "spacer");
  const firstValueIndex = block.columns.findIndex((col) => col.kind === "value");
  const titleColSpan =
    firstSpacerIndex > 0
      ? firstSpacerIndex
      : firstValueIndex > 0
        ? firstValueIndex
        : Math.max(1, block.columns.length - valueColumns.length);
  if (isIssMergedTitleRow(row) && block.columns.length >= 5) {
    const titleValue = firstUseful(row, ["B", "C"]);
    return (
      <>
        <td className="px-3 py-3 align-middle" colSpan={titleColSpan}>
          <TextCell value={titleValue} code={false} strong={isIssDarkRow(row) || isTotalRow(row)} />
        </td>
        {block.columns.slice(titleColSpan).map((col) =>
          col.kind === "spacer" ? (
            <td key={col.key} className="bg-white p-0" />
          ) : (
            <td key={col.key} className="px-3 py-3 text-center align-middle">
              <ValueCell value={block.cellFor(row, col)} />
            </td>
          ),
        )}
      </>
    );
  }

  return block.columns.map((col) => (
    <td
      key={col.key}
      className={cn(
        "px-3 py-3 align-middle",
        col.kind === "spacer" && "bg-white p-0",
        alignClass(col.align ?? (col.kind === "value" ? "center" : "left")),
      )}
    >
      {col.kind === "spacer" ? null : col.kind === "value" ? (
        <ValueCell value={block.cellFor(row, col)} />
      ) : (
        <TextCell value={block.cellFor(row, col)} code={col.kind === "code"} />
      )}
    </td>
  ));
}

function alignClass(align: "left" | "center" | "right") {
  if (align === "center") return "text-center";
  if (align === "right") return "text-right";
  return "text-left";
}

function TextCell({ value, code, strong }: { value: unknown; code?: boolean; strong?: boolean }) {
  const d = cellDisplay(value);
  return (
    <span
      className={cn("block whitespace-nowrap", strong && "font-bold", code && "font-mono text-[11.5px] tabular-nums text-slate-600")}
      title={d.tooltip ?? d.text}
    >
      {cleanText(d.text)}
    </span>
  );
}

function ValueCell({ value }: { value: unknown }) {
  const d = cellDisplay(value);
  return (
    <span className="inline-flex max-w-full items-baseline justify-center gap-1 whitespace-nowrap" title={d.tooltip ?? d.text}>
      <span className="font-mono text-[12px] tabular-nums text-slate-950">{d.text}</span>
      <span className="shrink-0 scale-75 origin-left">
        <AltCalcBadge alt={d.isAltered} calc={d.isFormula} />
      </span>
    </span>
  );
}

function cleanText(text: string) {
  return text.replace(/\.{2,}/g, "").replace(/\s{2,}/g, " ").trim();
}

function LegendBadges() {
  return (
    <div className="hidden items-center gap-3 text-[10px] font-semibold uppercase tracking-widest text-black md:flex">
      <span className="inline-flex items-center gap-1">
        <span className="rounded-sm bg-warning-soft px-1.5 py-0.5 text-[9px] font-bold tracking-wider text-warning-foreground/80">ALT</span>
        Alterado
      </span>
      <span className="inline-flex items-center gap-1">
        <span className="rounded-sm bg-info-soft px-1.5 py-0.5 text-[9px] font-bold tracking-wider text-primary-deep">CALC</span>
        Calculado
      </span>
    </div>
  );
}
