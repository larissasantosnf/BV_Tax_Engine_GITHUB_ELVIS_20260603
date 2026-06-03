// Helpers compartilhados para consumir SheetPayload do Flask sem espalhar
// detecção de header / matriz / fórmula em cada tela. Tudo aqui é puro:
// recebe payload do backend e devolve estrutura amigável pra UI bonita.

import type { SheetCell, SheetColumn, SheetPayload } from "@/lib/flask-api";

export interface CellDisplay {
  text: string;
  tooltip?: string;
  isFormula: boolean;
  isAltered: boolean;
  isNumeric: boolean;
  value: unknown;
}

export function isCellObject(v: unknown): v is SheetCell {
  return !!v && typeof v === "object" && !Array.isArray(v) && (
    "value" in (v as any) ||
    "display_value" in (v as any) ||
    "formula" in (v as any) ||
    "formula_text" in (v as any) ||
    "origin" in (v as any) ||
    "address" in (v as any)
  );
}

const BR_FMT = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const BR_FMT_INT = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 0 });

// Formata número como pt-BR (7226617142.43 → "7.226.617.142,43").
// Inteiros sem fração decimal mantêm-se sem casas (",00" só quando vier float).
export function formatBR(n: number): string {
  if (!Number.isFinite(n)) return String(n);
  return Number.isInteger(n) ? BR_FMT_INT.format(n) : BR_FMT.format(n);
}

// Se a string parece um número técnico (ex: "7226617142.43" ou "-21017227.95"),
// converte e reformata como pt-BR. Caso contrário devolve a string original.
function maybeFormatNumericString(s: string): string {
  const t = s.trim();
  if (!t) return s;
  // aceita opcional sinal, dígitos, ponto decimal, com possíveis zeros à direita
  if (!/^-?\d+(\.\d+)?$/.test(t)) return s;
  const n = Number(t);
  if (!Number.isFinite(n)) return s;
  return formatBR(n);
}

export function cellDisplay(v: unknown): CellDisplay {
  if (isCellObject(v)) {
    const cell = v as any;
    const formula = cell.formula ?? cell.formula_text;
    const origin = cell.origin as string | undefined;
    const flag =
      cell.altered === true ||
      cell.inserted === true ||
      cell.is_alt === true ||
      cell.alt === true ||
      (typeof origin === "string" && /^(alt|insert|manual|override|adjust)/i.test(origin));
    const value = cell.value;
    const rawDisplay = cell.display_value ?? cell.display ?? value;
    let text: string;
    if (rawDisplay == null || rawDisplay === "") {
      text = "—";
    } else if (typeof value === "number") {
      text = formatBR(value);
    } else if (typeof rawDisplay === "number") {
      text = formatBR(rawDisplay);
    } else if (typeof rawDisplay === "string") {
      text = maybeFormatNumericString(rawDisplay);
    } else {
      text = String(rawDisplay);
    }
    const tooltip = [
      cell.address && `cell ${cell.address}`,
      origin && `origem: ${origin}`,
      formula && `fórmula: ${formula}`,
    ].filter(Boolean).join(" • ");
    return {
      text,
      tooltip: tooltip || undefined,
      isFormula: !!formula,
      isAltered: !!flag,
      isNumeric: typeof value === "number" || typeof rawDisplay === "number",
      value,
    };
  }
  let text: string;
  if (v == null || v === "") text = "—";
  else if (typeof v === "number") text = formatBR(v);
  else if (typeof v === "string") text = maybeFormatNumericString(v);
  else text = String(v);
  return {
    text,
    isFormula: false,
    isAltered: false,
    isNumeric: typeof v === "number",
    value: v,
  };
}

export function plainText(v: unknown): string {
  if (v == null) return "";
  if (typeof v === "string") return v.trim();
  if (typeof v === "number") return String(v);
  if (typeof v === "object") {
    const d = (v as any).display_value ?? (v as any).display ?? (v as any).value;
    return d == null ? "" : String(d).trim();
  }
  return String(v);
}

function inferColumns(rows: Record<string, unknown>[]): SheetColumn[] {
  const keys = new Set<string>();
  for (const r of rows.slice(0, 20)) {
    Object.keys(r).forEach((k) => {
      if (["kind", "is_total", "is_section", "is_subtotal", "divergent", "divergente", "level"].includes(k)) return;
      keys.add(k);
    });
  }
  return Array.from(keys).map((k) => {
    const first = rows[0]?.[k];
    const v = isCellObject(first) ? first.value : first;
    return {
      key: k,
      label: k,
      align: typeof v === "number" ? "right" : "left",
    };
  });
}

function cellsToRows(cells: SheetCell[][], columns: SheetColumn[]): Record<string, unknown>[] {
  return cells.map((row) => {
    const obj: Record<string, unknown> = {};
    row.forEach((cell, i) => {
      const k = columns[i]?.key ?? `c${i}`;
      obj[k] = cell;
    });
    return obj;
  });
}

function promoteHeaderRow(
  rows: Record<string, unknown>[],
  columns: SheetColumn[],
): { rows: Record<string, unknown>[]; columns: SheetColumn[] } {
  if (!rows.length || !columns.length) return { rows, columns };

  const looksGeneric = columns.every((c) => {
    const lbl = String(c.label ?? c.key);
    return /^(c?\d+|col\s*\d+)$/i.test(lbl);
  });
  if (!looksGeneric) return { rows, columns };

  const KEYWORDS = /(conta|descri|saldo|apurado|diferen|check|cosif|s\.i\.|aj\.|entrada|saída|saida|aliq|al[ií]quota|obs|base|irpj|csll|d[eé]bito|cr[eé]dito|sinal|grau|tipo|sem|acumulado|anterior|varia|adi[cç]|exclus|liquido|líquido|valor|natureza)/i;

  const scan = Math.min(rows.length, 10);
  let headerIdx = -1;
  for (let i = 0; i < scan; i++) {
    const texts = columns.map((c) => plainText(rows[i][c.key]));
    const nonEmpty = texts.filter((t) => t.length > 0);
    if (nonEmpty.length < 2) continue;
    const allShort = nonEmpty.every((t) => t.length <= 60 && !/[\d.,]{6,}/.test(t));
    const anyKeyword = nonEmpty.some((t) => KEYWORDS.test(t));
    if (allShort && anyKeyword) { headerIdx = i; break; }
  }
  if (headerIdx < 0) return { rows, columns };

  const headerTexts = columns.map((c) => plainText(rows[headerIdx][c.key]));

  // Sheets exportadas da planilha Dani frequentemente chegam com header em
  // duas linhas: a primeira com o grupo ("v.Atual") e a segunda com o detalhe
  // ("Acumulado 2026", "1º Semestre"). Promovemos as duas juntas para evitar
  // headers técnicos como "Col 4" na tabela principal.
  let consumedHeaderRows = 1;
  const subHeaderTexts = columns.map(() => "");
  for (let offset = 1; offset <= 2 && headerIdx + offset < rows.length; offset++) {
    const texts = columns.map((c) => plainText(rows[headerIdx + offset][c.key]));
    const nonEmpty = texts.filter((t) => t.length > 0);
    if (nonEmpty.length < 2) continue;
    const shortish = nonEmpty.every((t) => t.length <= 80);
    const numericHeavy = nonEmpty.filter((t) => /^-?\d+(?:[.,]\d+)?$/.test(t.replace(/\s+/g, ""))).length;
    const keywordish = nonEmpty.some((t) => KEYWORDS.test(t) || /semestre|acumulado|ano|atual|anterior/i.test(t));
    if (!shortish || numericHeavy > Math.max(1, nonEmpty.length / 3) || !keywordish) break;
    texts.forEach((t, i) => {
      if (t && !subHeaderTexts[i]) subHeaderTexts[i] = t;
    });
    consumedHeaderRows = offset + 1;
  }

  const combinedHeaderTexts = headerTexts.map((h, i) => {
    const sub = subHeaderTexts[i];
    const generic = !h || /^(c?\d+|col\s*\d+)$/i.test(h);
    if (generic) return sub || h;
    if (!sub || sub === h) return h;
    return `${h} · ${sub}`;
  });

  const allDataRows = rows.slice(headerIdx + consumedHeaderRows);
  const dataSample = allDataRows.slice(0, 10);
  const newColumns: SheetColumn[] = columns.map((c, i) => {
    const lbl = combinedHeaderTexts[i] || `Col ${i + 1}`;
    const isNumeric = dataSample.some((r) => {
      const t = plainText(r[c.key]);
      return t.length > 0 && /^[(\-]?\s*[\d.,]+\)?$/.test(t.replace(/\s+/g, ""));
    });
    return { ...c, label: lbl, align: isNumeric ? "right" : c.align ?? "left" };
  });
  const keepIdx: number[] = [];
  newColumns.forEach((c, i) => {
    const headerEmpty = !combinedHeaderTexts[i];
    const anyData = allDataRows.some((r) => plainText(r[c.key]).length > 0);
    if (!headerEmpty || anyData) keepIdx.push(i);
  });
  const trimmedColumns = keepIdx.map((i) => newColumns[i]);
  const trimmedRows = rows.slice(headerIdx + consumedHeaderRows);
  return { rows: trimmedRows, columns: trimmedColumns };
}

export interface NormalizedSheet {
  columns: SheetColumn[];
  rows: Record<string, unknown>[];
  status: string;
}

// Pega payload cru do Flask e devolve {columns, rows} prontos: aceita matriz,
// objetos posicionais ou rows nomeadas; promove header real; descarta colunas
// e linhas vazias.
export function normalizeSheet(payload: SheetPayload | null | undefined): NormalizedSheet {
  if (!payload) return { columns: [], rows: [], status: "" };
  const rawRows = (payload.rows ?? []) as unknown[];
  const isMatrix = rawRows.length > 0 && Array.isArray(rawRows[0]);
  let rows: Record<string, unknown>[];
  let columns = payload.columns?.length ? payload.columns.slice() : [];

  if (isMatrix) {
    const matrix = rawRows as SheetCell[][];
    if (!columns.length) {
      const width = matrix.reduce((m, r) => Math.max(m, r.length), 0);
      columns = Array.from({ length: width }, (_, i) => ({ key: `c${i}`, label: `c${i}` }));
    }
    rows = cellsToRows(matrix, columns);
  } else {
    rows = rawRows as Record<string, unknown>[];
    if (!columns.length) columns = inferColumns(rows);
  }

  if ((!rows || rows.length === 0) && Array.isArray(payload.cells) && payload.cells.length > 0) {
    if (!columns.length) {
      columns = payload.cells[0].map((_, i) => ({ key: `c${i}`, label: `c${i}` }));
    }
    rows = cellsToRows(payload.cells, columns);
  }

  const nonEmptyCols = columns.filter((c) => rows.some((r) => plainText(r[c.key]).length > 0));
  if (nonEmptyCols.length > 0) columns = nonEmptyCols;

  ({ rows, columns } = promoteHeaderRow(rows, columns));
  rows = rows.filter((r) => columns.some((c) => plainText(r[c.key]).length > 0));

  const status = (payload.status ?? "").toString().toUpperCase();
  return { columns, rows, status };
}

export type RowKind = "section" | "total" | "subtotal" | "divergent" | "row";
export function rowKind(r: Record<string, unknown>): RowKind {
  const k = String((r as any).kind ?? "").toLowerCase();
  if (k === "section" || (r as any).is_section) return "section";
  if (k === "total" || (r as any).is_total) return "total";
  if (k === "subtotal" || (r as any).is_subtotal) return "subtotal";
  if (k === "divergent" || (r as any).divergente || (r as any).divergent) return "divergent";

  // Quando o backend devolve a planilha como matriz pura, os blocos da Dani
  // chegam como uma linha textual em caixa alta, sem valores numéricos. Tratar
  // isso como seção melhora LAIR/LALUR sem usar nenhuma regra fiscal.
  const texts = Object.entries(r)
    .filter(([key]) => !["level"].includes(key))
    .map(([, value]) => plainText(value))
    .filter(Boolean);
  if (texts.length > 0 && texts.length <= 2) {
    const first = texts[0];
    const allUpper = first.length >= 4 && first === first.toUpperCase() && /[A-ZÀ-Ý]/.test(first);
    const hasNumberValue = texts.some((t) => /^-?\s*[\d.,]+$/.test(t));
    if (allUpper && !hasNumberValue) return "section";
  }
  return "row";
}

// Heurística leve: pega a primeira coluna cujo label bate com algum keyword.
// Usada pelas telas bonitas (LAIR/LEAD/LALUR) pra mapear "Saldo do balancete"
// → coluna real do backend sem precisar saber o índice.
export function pickColumn(columns: SheetColumn[], keywords: (string | RegExp)[]): SheetColumn | null {
  for (const k of keywords) {
    const re = k instanceof RegExp ? k : new RegExp(k, "i");
    const found = columns.find((c) => re.test(String(c.label ?? c.key)));
    if (found) return found;
  }
  return null;
}

export function getCell(row: Record<string, unknown>, col: SheetColumn | null): unknown {
  if (!col) return null;
  return row[col.key];
}
