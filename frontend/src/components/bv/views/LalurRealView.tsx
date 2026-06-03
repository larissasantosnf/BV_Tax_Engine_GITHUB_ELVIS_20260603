// LALUR — navegação por blocos reais do backend.
// A UI não calcula regra fiscal: organiza linhas/colunas de /sheets/LALUR para
// a Dani se localizar melhor, preservando inclusive tabelas auxiliares.

import { useMemo, useState } from "react";
import {
  AlertTriangle,
  ChevronDown,
  FileSpreadsheet,
  Lock,
  Search,
} from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { AltCalcBadge } from "@/components/bv/Badges";
import { usePeriod } from "@/lib/period-context";
import { cellDisplay, isCellObject, normalizeSheet, plainText, rowKind } from "@/lib/sheet-shape";
import type { SheetColumn, SheetPayload } from "@/lib/flask-api";
import { cn } from "@/lib/utils";

type LalurLineKind = "section" | "title" | "total" | "aux" | "data";

type LalurLine = {
  row: Record<string, unknown>;
  kind: LalurLineKind;
};

type LalurGroup = {
  id: string;
  name: string;
  code: string;
  hint: string;
  auxiliary: boolean;
  lines: LalurLine[];
  calcCount: number;
  nokCount: number;
  auxCount: number;
};

type LalurSubgroup = {
  id: string;
  name: string;
  rowStart?: number;
  rowEnd?: number;
  level?: number;
  lines: LalurLine[];
  calcCount: number;
  nokCount: number;
  auxCount: number;
};

type AuxiliaryBox = {
  id: string;
  label: string;
  value?: unknown;
};

type LalurModel = {
  columns: SheetColumn[];
  groups: LalurGroup[];
  totals: {
    linhas: number;
    calc: number;
    nok: number;
    auxiliares: number;
  };
};

type ProvisionBlockBlueprint = {
  row: number;
  name: string;
  level: number;
};

const TEMP_PROVISION_BLUEPRINT: ProvisionBlockBlueprint[] = [
  { row: 239, name: "Cotas FIP (VERT e VERKEF) - Adoção Inicial", level: 0 },
  { row: 244, name: "Transferência PL x Ativo", level: 1 },
  { row: 248, name: "Realização em resultado - Adoção Inicial", level: 1 },
  { row: 256, name: "Ajuste Impairment Incentivos Fiscais - CIMESA", level: 0 },
  { row: 270, name: "Provisão p/ compensação Crédito de Carbono", level: 0 },
  { row: 286, name: "Provisão para Participações nos Lucros", level: 0 },
  { row: 308, name: "Crédito Presumido Lei 12.838/2013 - Recuperação", level: 0 },
  { row: 330, name: "Provisão - Créditos de Liquidação Duvidosa - ATACADO", level: 0 },
  { row: 422, name: "Adoção Inicial - Perda Esperada - RN", level: 1 },
  { row: 425, name: "Perda Esperada (Temporária) - A.I.", level: 2 },
  { row: 435, name: "Transf. Esperada Ad.Inicial (permanente) - A.I.", level: 2 },
  { row: 448, name: "Reversão 2.682 - Adoção Inicial", level: 2 },
  { row: 459, name: "Perda Esperada - RN", level: 1 },
  { row: 551, name: "PDDF - RN", level: 1 },
  { row: 574, name: "BAIXA W.O. - REGISTRO DE CONTRATOS - CARTEIRA PREJUÍZO - ATACADO", level: 1 },
  { row: 594, name: "PDDF - RT Atacado", level: 1 },
  { row: 618, name: "PROVISÃO para Perdas - Fianças Não Honradas", level: 0 },
  { row: 653, name: "Adoção Inicial - Reversão Impairment", level: 1 },
  { row: 660, name: "Adoção Inicial - Adição Temporária", level: 1 },
  { row: 667, name: "Adoção Inicial - Exclusão Permanente", level: 1 },
  { row: 715, name: "PROVISÃO - Perdas com TVM", level: 0 },
  { row: 729, name: "Adoção Inicial - Reversão Impairment", level: 1 },
  { row: 753, name: "Perda Incorrida - Resol. 4.966 - ATACADO", level: 0 },
  { row: 765, name: "Adoção Inicial - Perda Incorrida - RT", level: 1 },
  { row: 767, name: "Perda Incorrida Ad. Inicial (Temporária)", level: 2 },
  { row: 780, name: "Transf. Incorrida Ad.Inicial (permanente)", level: 2 },
  { row: 798, name: "Provisão - Créditos de Liquidação Duvidosa - VAREJO", level: 0 },
  { row: 834, name: "Adoção Inicial - Perda Esperada - RN", level: 1 },
  { row: 837, name: "Perda Esperada (Temporária) - A.I.", level: 2 },
  { row: 846, name: "Transf. Esperada Ad.Inicial (permanente) - A.I.", level: 2 },
  { row: 857, name: "Reversão 2.682 - Adoção Inicial", level: 2 },
  { row: 866, name: "Perda Esperada - RN", level: 1 },
  { row: 905, name: "PDDF - RN", level: 1 },
  { row: 928, name: "BAIXA W.O. - REGISTRO DE CONTRATOS - CARTEIRA PREJUÍZO - VAREJO", level: 1 },
  { row: 948, name: "PDDF - RT Varejo", level: 1 },
  { row: 963, name: "PDDF - RT Excedente", level: 1 },
  { row: 980, name: "Perda Incorrida - Resol. 4.966 - VAREJO", level: 0 },
  { row: 991, name: "Adoção Inicial - Perda Incorrida - RT", level: 1 },
  { row: 993, name: "Perda Incorrida Ad. Inicial (Temporária)", level: 2 },
  { row: 1002, name: "Transf. Incorrida Ad.Inicial (permanente)", level: 2 },
  { row: 1019, name: "PROVISÃO - Perdas com Cessão de Crédito", level: 0 },
  { row: 1040, name: "Provisão - Programa Bônus e Milhagens", level: 0 },
  { row: 1058, name: "Provisão - Contingências Cíveis", level: 0 },
  { row: 1080, name: "Provisão - Contingências Trabalhistas", level: 0 },
  { row: 1107, name: "Provisão - Contingências Tributárias", level: 0 },
  { row: 1109, name: "IRPJ/CSLL + PDD", level: 1 },
  { row: 1120, name: "Adição permanente - Principal de IR/CS", level: 2 },
  { row: 1139, name: "ISS", level: 1 },
  { row: 1158, name: "IPVA", level: 1 },
  { row: 1176, name: "INSS", level: 1 },
  { row: 1190, name: "Rec. Fiscais Outros / PIS-PASEP / COFINS", level: 1 },
  { row: 1218, name: "Provisão - Obrigação Legal", level: 0 },
  { row: 1220, name: "PIS/COFINS - Obrigação Legal", level: 1 },
  { row: 1239, name: "ISS - Obrigação Legal", level: 1 },
  { row: 1253, name: "INSS - Obrigação Legal", level: 1 },
  { row: 1273, name: "Provisão - Outras Contingências", level: 0 },
  { row: 1292, name: "PROVISÃO - Gratificação / Retenção - Administradores", level: 0 },
  { row: 1310, name: "PROVISÃO - Gratificação / Retenção - Empregados", level: 0 },
  { row: 1329, name: "PROVISÃO - Honorários Advocatícios Cíveis", level: 0 },
  { row: 1344, name: "PROVISÃO - Honorários Advocatícios Fiscais", level: 0 },
  { row: 1359, name: "PROVISÃO - Honorários Advocatícios Proc. Trabalhista", level: 0 },
  { row: 1373, name: "PROVISÃO - Incentivo Variável Condicionado", level: 0 },
  { row: 1392, name: "PROVISÃO - Incentivo de Longo Prazo - EMP", level: 0 },
  { row: 1417, name: "PROVISÃO - Incentivo de Longo Prazo - ADM", level: 0 },
  { row: 1447, name: "PROVISÃO - Matching Ações Virtuais - EMP", level: 0 },
  { row: 1461, name: "PROVISÃO - Matching Ações Virtuais - ADM", level: 0 },
  { row: 1477, name: "PROVISÃO Para Pagamentos", level: 0 },
  { row: 1524, name: "Leasing - Rochaverá", level: 1 },
  { row: 1607, name: "Leasing - Rochaverá", level: 1 },
  { row: 1619, name: "PROVISÃO - Reestruturação", level: 0 },
  { row: 1637, name: "Provisão para Desvalorização Bens e Afins", level: 0 },
  { row: 1680, name: "Provisão - Redução Investimento (Goodwill)", level: 0 },
  { row: 1701, name: "Provisão - Amortização Investimento (Mais Valia)", level: 0 },
  { row: 1725, name: "Provisão - Redução no valor do investimento", level: 0 },
  { row: 1742, name: "Provisão - Despesas Permanentes (sem CT)", level: 0 },
  { row: 1758, name: "Amortização mais-valia de investida (sem CT)", level: 0 },
];

function norm(s: string) {
  return s
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

function rowValues(row: Record<string, unknown>) {
  return Object.values(row).map(plainText).filter(Boolean);
}

function useful(text: string) {
  return !!text && text !== "—" && text !== "-";
}

function rowText(row: Record<string, unknown>) {
  return rowValues(row).join(" ");
}

function cellAddress(v: unknown) {
  if (!isCellObject(v)) return "";
  return String((v as any).address ?? "");
}

function excelRowNumber(row: Record<string, unknown>) {
  for (const value of Object.values(row)) {
    const match = cellAddress(value).match(/\$?[A-Z]+\$?(\d+)/i);
    if (match) return Number(match[1]);
  }
  return null;
}

function isCodeLike(text: string) {
  return /^\d[\d.\s-]{7,}$/.test(text.trim());
}

function isUpperTitle(text: string) {
  const t = text.trim();
  return t.length >= 4 && /[A-Za-zÀ-Ý]/.test(t) && t === t.toUpperCase();
}

function hasFormula(row: Record<string, unknown>) {
  return Object.values(row).some((v) => {
    if (!isCellObject(v)) return false;
    const cell = v as any;
    return !!(cell.formula ?? cell.formula_text);
  });
}

function looksNumeric(text: string) {
  return /^-?\(?\s*[\d.,]+\)?$/.test(text.replace(/\s+/g, ""));
}

function numericTexts(row: Record<string, unknown>) {
  return rowValues(row).filter((text) => looksNumeric(text) && !isCodeLike(text));
}

function excelColumnNumber(value: unknown) {
  const match = cellAddress(value).match(/\$?([A-Z]+)\$?\d+/i);
  if (!match) return null;
  return match[1]
    .toUpperCase()
    .split("")
    .reduce((acc, ch) => acc * 26 + ch.charCodeAt(0) - 64, 0);
}

function cellsInRow(row: Record<string, unknown>) {
  return Object.entries(row)
    .map(([key, value], fallbackIndex) => ({
      key,
      value,
      text: plainText(value),
      display: cellDisplay(value).text,
      column: excelColumnNumber(value) ?? fallbackIndex + 1,
    }))
    .filter((cell) => useful(cell.text));
}

function isAuxiliaryBoxLabel(text: string) {
  const n = norm(text);
  return /irpj|csll|check|ct\s*x\s*cosif|pat\.?\s*x\s*res|ad\/?ex|temporaria|temporaria/.test(n);
}

function isYearText(text: string) {
  return /^(19|20)\d{2}$/.test(text.trim());
}

function numericCellValue(row: Record<string, unknown>, column: number, direction: "same-or-right" | "same") {
  const candidates = cellsInRow(row).filter((cell) => {
    if (!looksNumeric(cell.display) || isCodeLike(cell.display) || isYearText(cell.display)) return false;
    return direction === "same" ? cell.column === column : cell.column >= column && cell.column <= column + 4;
  });
  return candidates[0]?.value;
}

function nextValueInColumn(lines: LalurLine[], fromRow: number, column: number) {
  for (const line of lines) {
    const rowNumber = excelRowNumber(line.row);
    if (rowNumber == null || rowNumber <= fromRow || rowNumber > fromRow + 3) continue;
    const value = numericCellValue(line.row, column, "same");
    if (value != null) return value;
  }
  return undefined;
}

function normalizeAuxiliaryBoxLabel(label: string) {
  const n = norm(label);
  if (/irpj/.test(n) && /ad|ex|tempor/.test(n)) return "IRPJ - AD/EX Temporária";
  if (/csll/.test(n) && /ad|ex|tempor/.test(n)) return "CSLL - AD/EX Temporária";
  if (/ct\s*x\s*cosif/.test(n)) return "CHECK - CT x COSIF";
  if (/pat\.?\s*x\s*res/.test(n)) return "CHECK - PAT. x RES";
  return label.replace(/\s+/g, " ").trim();
}

function auxiliaryBoxesForQuadro(parentLines: LalurLine[], active: LalurSubgroup): AuxiliaryBox[] {
  const rowStart = active.rowStart ?? Math.min(...active.lines.map((line) => excelRowNumber(line.row) ?? Number.MAX_SAFE_INTEGER));
  const rowEnd = active.rowEnd ?? Math.max(...active.lines.map((line) => excelRowNumber(line.row) ?? 0));
  const context = parentLines.filter((line) => {
    const rowNumber = excelRowNumber(line.row);
    return rowNumber != null && rowNumber >= rowStart - 8 && rowNumber <= rowEnd + 14;
  });
  const boxes: AuxiliaryBox[] = [];
  const seen = new Set<string>();

  for (const line of context) {
    const rowNumber = excelRowNumber(line.row) ?? 0;
    const rowCells = cellsInRow(line.row);

    for (const cell of rowCells) {
      if (!isAuxiliaryBoxLabel(cell.text) || looksNumeric(cell.text)) continue;

      const label = normalizeAuxiliaryBoxLabel(cell.text);
      const value =
        /check/i.test(label)
          ? numericCellValue(line.row, cell.column, "same-or-right") ?? nextValueInColumn(context, rowNumber, cell.column)
          : nextValueInColumn(context, rowNumber, cell.column) ?? numericCellValue(line.row, cell.column, "same-or-right");
      const key = `${label}:${cell.column}`;
      if (seen.has(key)) continue;
      seen.add(key);
      boxes.push({ id: `${rowNumber}-${cell.column}-${boxes.length}`, label, value });
      if (boxes.length >= 4) return boxes;
    }
  }

  return boxes;
}

function metricFromLines(lines: LalurLine[], kind: "irpj" | "csll") {
  const matcher = kind === "irpj" ? /irpj/i : /csll/i;
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const text = rowText(line.row);
    if (!matcher.test(text)) continue;
    const nums = numericTexts(line.row);
    if (nums.length > 0) return nums[0];
    const nextNums = lines[i + 1] ? numericTexts(lines[i + 1].row) : [];
    if (nextNums.length > 0) return kind === "csll" && nextNums.length > 1 ? nextNums[1] : nextNums[0];
  }

  const totalLine = [...lines].reverse().find((line) => line.kind === "total" && numericTexts(line.row).length > 0);
  const nums = totalLine ? numericTexts(totalLine.row) : [];
  if (nums.length === 0) return "—";
  return kind === "csll" && nums.length > 1 ? nums[1] : nums[0];
}

function metricFromRows(group: LalurGroup, kind: "irpj" | "csll") {
  return metricFromLines(group.lines, kind);
}

function lineCalcCount(lines: LalurLine[]) {
  return lines.filter((line) => hasFormula(line.row)).length;
}

function lineNokCount(lines: LalurLine[]) {
  return lines.filter((line) => rowKind(line.row) === "divergent" || /nok|diverg/i.test(rowText(line.row))).length;
}

function descriptiveText(row: Record<string, unknown>) {
  return rowValues(row).find((text) => useful(text) && !looksNumeric(text) && !isCodeLike(text)) ?? firstMeaningfulText(row);
}

function isPeriodHeader(text: string) {
  return /1[ºo°]?\s*semestre|2[ºo°]?\s*semestre|acumulado|ano atual|ano anterior/i.test(text);
}

function isTemporaryProvisionGroup(group: LalurGroup) {
  const n = norm(group.name);
  return /tempor/.test(n) && /provis/.test(n);
}

function summarizeSubgroup(raw: Omit<LalurSubgroup, "calcCount" | "nokCount" | "auxCount">): LalurSubgroup {
  return {
    ...raw,
    calcCount: lineCalcCount(raw.lines),
    nokCount: lineNokCount(raw.lines),
    auxCount: raw.lines.filter((line) => line.kind === "aux" || /check|concilia|patrim|resultado|diferen/i.test(rowText(line.row))).length,
  };
}

function buildProvisionBlueprintSubgroups(group: LalurGroup): LalurSubgroup[] {
  const linesWithRows = group.lines
    .map((line) => ({ line, rowNumber: excelRowNumber(line.row) }))
    .filter((entry): entry is { line: LalurLine; rowNumber: number } => entry.rowNumber != null);

  if (linesWithRows.length === 0) return [];

  const groupStart = Math.min(...linesWithRows.map((entry) => entry.rowNumber));
  const groupEnd = Math.max(...linesWithRows.map((entry) => entry.rowNumber));
  const blueprint = TEMP_PROVISION_BLUEPRINT.filter((item) => item.row >= groupStart - 3 && item.row <= groupEnd + 3);

  if (blueprint.length === 0) return [];

  return blueprint
    .map((item, index) => {
      const nextBlueprintItem = blueprint[index + 1];
      const rowEnd = (nextBlueprintItem?.row ?? groupEnd + 1) - 1;
      const lines = linesWithRows
        .filter((entry) => entry.rowNumber >= item.row && entry.rowNumber <= rowEnd)
        .map((entry) => entry.line);

      if (lines.length === 0) return null;

      return summarizeSubgroup({
        id: `${group.id}-bp-${item.row}`,
        name: item.name,
        rowStart: item.row,
        rowEnd,
        level: item.level,
        lines,
      });
    })
    .filter((subgroup): subgroup is LalurSubgroup => !!subgroup);
}

function isBlueprintHeaderLine(line: LalurLine) {
  const rowNumber = excelRowNumber(line.row);
  return rowNumber != null && TEMP_PROVISION_BLUEPRINT.some((item) => item.row === rowNumber);
}

function buildSubgroups(group: LalurGroup): LalurSubgroup[] {
  if (isTemporaryProvisionGroup(group)) {
    const mapped = buildProvisionBlueprintSubgroups(group);
    if (mapped.length > 0) return mapped;
  }

  const subgroups: LalurSubgroup[] = [];
  let current: LalurSubgroup | null = null;

  function ensure(name = "Resumo do bloco") {
    if (current) return current;
    current = {
      id: `${group.id}-s-${subgroups.length}`,
      name,
      level: 0,
      lines: [],
      calcCount: 0,
      nokCount: 0,
      auxCount: 0,
    };
    subgroups.push(current);
    return current;
  }

  function start(name: string) {
    current = {
      id: `${group.id}-s-${subgroups.length}`,
      name: name || `Subgrupo ${subgroups.length + 1}`,
      level: 0,
      lines: [],
      calcCount: 0,
      nokCount: 0,
      auxCount: 0,
    };
    subgroups.push(current);
    return current;
  }

  for (const line of group.lines) {
    const label = descriptiveText(line.row).replace(/\s+/g, " ").trim();
    const startsSubgroup =
      line.kind === "title" &&
      label &&
      !isAuxiliaryLabel(label) &&
      !isPeriodHeader(label) &&
      !/^total\b|total a adicionar|total a excluir/i.test(label);

    const target = startsSubgroup ? start(label) : ensure();
    target.lines.push(line);
    if (hasFormula(line.row)) target.calcCount += 1;
    if (line.kind === "aux") target.auxCount += 1;
    if (rowKind(line.row) === "divergent" || /nok|diverg/i.test(rowText(line.row))) target.nokCount += 1;
  }

  return subgroups.filter((s) => s.lines.length > 0);
}

function hasNumericValue(row: Record<string, unknown>) {
  return rowValues(row).some(looksNumeric);
}

function firstMeaningfulText(row: Record<string, unknown>) {
  return rowValues(row).find((text) => useful(text)) ?? "";
}

function mainLabel(row: Record<string, unknown>, columns: SheetColumn[]) {
  const preferred = columns.find((c) => /descri|natureza|grupo|bloco|col\s*3|^c2$/i.test(String(c.label ?? c.key)));
  const text = preferred ? plainText(row[preferred.key]) : "";
  return useful(text) ? text : firstMeaningfulText(row);
}

function isAuxiliaryLabel(text: string) {
  return /check|concilia|arred|pddf|ct\s*x\s*cosif|patrim[oô]nio\s*x\s*res|pat\.?\s*x\s*res/i.test(norm(text));
}

function isMajorGroupLabel(text: string) {
  const t = norm(text);
  return (
    /adicoes permanentes|adições permanentes|exclusoes permanentes|exclusões permanentes/.test(t) ||
    /temporarias|temporárias|compensacao|compensação|prejuizo fiscal|prejuízo fiscal/.test(t)
  );
}

function classifyLine(row: Record<string, unknown>, columns: SheetColumn[]): LalurLineKind {
  const kind = rowKind(row);
  const texts = rowValues(row);
  const label = mainLabel(row, columns);
  const joined = texts.join(" ");

  if (kind === "section") return "section";
  if (/total\b|subtotal\b|total a adicionar|total a excluir/i.test(joined)) return "total";
  if (isMajorGroupLabel(label) && texts.length <= 4 && !hasNumericValue(row)) return "section";
  if (!hasNumericValue(row) && texts.length <= 4 && texts.some((t) => !isCodeLike(t))) return "title";
  if (isUpperTitle(label)) return "title";
  return "data";
}

function groupCode(name: string, index: number, aux: boolean) {
  if (aux) return "AUX";
  const n = norm(name);
  if (/adicoes permanentes|adições permanentes/.test(n)) return "AD-PERM";
  if (/exclusoes permanentes|exclusões permanentes/.test(n)) return "EX-PERM";
  if (/tempor/.test(n)) return "TEMP";
  if (/compens|prejuizo|prejuízo/.test(n)) return "COMP";
  return `G${index + 1}`;
}

function groupHint(name: string, aux: boolean) {
  const n = norm(name);
  if (aux) return "Checks, conciliações e quadros auxiliares preservados";
  if (/adicoes permanentes|adições permanentes/.test(n)) return "Ajustes permanentes a adicionar";
  if (/exclusoes permanentes|exclusões permanentes/.test(n)) return "Ajustes permanentes a excluir";
  if (/tempor/.test(n)) return "Ajustes temporários e reversões";
  if (/compens|prejuizo|prejuízo/.test(n)) return "Compensações e bases negativas";
  return "Bloco de ajuste";
}

function buildModel(payload: SheetPayload): LalurModel {
  const { columns, rows } = normalizeSheet(payload);
  const groups: LalurGroup[] = [];
  let current: LalurGroup | null = null;

  function ensureGroup(label: string, auxiliary = false) {
    const clean = label.replace(/\s+/g, " ").trim() || "Ajustes LALUR";
    const existingAux = auxiliary || isAuxiliaryLabel(clean);
    const group: LalurGroup = {
      id: `g-${groups.length}`,
      name: clean,
      code: groupCode(clean, groups.length, existingAux),
      hint: groupHint(clean, existingAux),
      auxiliary: existingAux,
      lines: [],
      calcCount: 0,
      nokCount: 0,
      auxCount: 0,
    };
    groups.push(group);
    current = group;
    return group;
  }

  for (const row of rows) {
    const text = rowText(row);
    if (!text) continue;
    if (/banco votorantim|cnpj|apura[cç][aã]o do resultado e ajustes|movimenta[cç][aã]o - ad/i.test(text)) {
      continue;
    }

    const label = mainLabel(row, columns);
    const kind = classifyLine(row, columns);
    const major = kind === "section" && isMajorGroupLabel(label);
    const aux = isAuxiliaryLabel(text);

    const active = current;
    if (!active || major) {
      current = ensureGroup(label || text, aux);
      if (major) continue;
    }

    if (!current) continue;
    const line: LalurLine = { row, kind: aux ? "aux" : kind };
    current.lines.push(line);
    if (hasFormula(row)) current.calcCount += 1;
    if (rowKind(row) === "divergent" || /nok|diverg/i.test(text)) current.nokCount += 1;
    if (aux) current.auxCount += 1;
  }

  const nonEmpty = groups.filter((g) => g.lines.length > 0);
  const totals = nonEmpty.reduce(
    (acc, g) => {
      acc.linhas += g.lines.filter((l) => l.kind !== "section").length;
      acc.calc += g.calcCount;
      acc.nok += g.nokCount;
      acc.auxiliares += g.auxCount;
      return acc;
    },
    { linhas: 0, calc: 0, nok: 0, auxiliares: 0 },
  );
  return { columns, groups: nonEmpty, totals };
}

function columnsForGroup(columns: SheetColumn[], group: LalurGroup) {
  return columns.filter((c) => group.lines.some((line) => useful(plainText(line.row[c.key]))));
}

function prettyHeader(col: SheetColumn, index: number) {
  const raw = String(col.label ?? col.key);
  if (/^(c?\d+|col\s*\d+)$/i.test(raw)) {
    if (index === 0) return "Conta";
    if (index === 1) return "Descrição";
    return `Col ${index + 1}`;
  }
  return raw
    .replace(/ano anterior\s*·\s*/i, "")
    .replace(/\s+/g, " ")
    .trim();
}

function widthFor(label: string) {
  const l = norm(label);
  if (/conta|cosif|codigo|código/.test(l)) return 210;
  if (/descri|grupo|natureza|bloco/.test(l)) return 330;
  if (/check/.test(l)) return 90;
  if (/irpj|csll|base|valor|sem|acumulado|total|resultado|patrim|diferen/.test(l)) return 170;
  return 150;
}

export function LalurRealView({ payload }: { payload: SheetPayload }) {
  const period = usePeriod();
  const [q, setQ] = useState("");
  const model = useMemo(() => buildModel(payload), [payload]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedQuadroId, setSelectedQuadroId] = useState<string | null>(null);

  const filteredGroups = useMemo(() => {
    const s = q.trim().toLowerCase();
    if (!s) return model.groups;
    return model.groups.filter((g) => {
      if (`${g.name} ${g.hint}`.toLowerCase().includes(s)) return true;
      return g.lines.some((line) => rowText(line.row).toLowerCase().includes(s));
    });
  }, [model.groups, q]);

  const selected = filteredGroups.find((g) => g.id === selectedId) ?? filteredGroups[0] ?? model.groups[0];
  const isTemporaryBlock = !!selected && /tempor/.test(norm(selected.name));
  const subgroups = useMemo(() => selected && isTemporaryBlock ? buildSubgroups(selected) : [], [selected, isTemporaryBlock]);

  return (
    <AppShell>
      <CorporateHeader
        subtitle="Adições, exclusões e compensações — LALUR"
        fechamento={period.fechamento}
        back={{ to: "/dashboard", label: "Fechar sheet" }}
      />
      <PageBody>
        <div className="mb-4 grid grid-cols-2 divide-x divide-slate-200 rounded-lg border border-slate-200 bg-white md:grid-cols-4">
          <Kpi label="Linhas" value={model.totals.linhas.toLocaleString("pt-BR")} hint="linhas organizadas em grupos" />
          <Kpi label="Cálculos" value={model.totals.calc.toLocaleString("pt-BR")} hint="linhas com fórmula no backend" />
          <Kpi label="Checks auxiliares" value={model.totals.auxiliares.toString()} hint="mantidos dentro do grupo" />
          <Kpi label="Export" value="Bloqueado" hint="write_validated não liberado" tone="lock" icon={<Lock className="h-3 w-3" />} />
        </div>

        <section className="mb-4 rounded-lg border border-slate-200 bg-white p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.22em] text-slate-500">
                Blocos de ajuste da LALUR
              </p>
              <h2 className="mt-1 text-lg font-semibold text-slate-950">Escolha um bloco para analisar</h2>
            </div>
            <div className="relative">
              <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <input
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Buscar grupo, conta ou descrição"
                className="h-9 w-80 rounded-lg border border-slate-200 bg-white pl-9 pr-3 text-[13px] outline-none focus:border-primary"
              />
            </div>
          </div>
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
            {filteredGroups.map((group) => (
              <button
                key={group.id}
                type="button"
                onClick={() => {
                  setSelectedId(group.id);
                  setSelectedQuadroId(null);
                }}
                className={cn(
                  "min-h-[154px] rounded-lg border bg-white p-4 text-left transition-all hover:border-slate-300 hover:bg-slate-50",
                  selected?.id === group.id
                    ? "border-slate-950 bg-blue-50/70 shadow-sm ring-1 ring-slate-950"
                    : "border-slate-200",
                )}
              >
                <div className="flex items-start justify-between gap-3">
                  <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.16em] text-primary-deep">
                    {group.code}
                  </span>
                  <span
                    className={cn(
                      "rounded px-2 py-1 font-mono text-[10px] font-semibold uppercase tracking-wider ring-1",
                      group.nokCount > 0
                        ? "bg-rose-50 text-rose-700 ring-rose-200"
                        : "bg-emerald-50 text-emerald-700 ring-emerald-200",
                    )}
                  >
                    {group.nokCount > 0 ? `${group.nokCount} NOK` : "OK"}
                  </span>
                </div>
                <div className="mt-3">
                  <p className="text-[14px] font-bold leading-snug text-slate-950">
                    {group.name}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">{group.hint}</p>
                </div>
                <GroupMoneySummary group={group} />
                <div className="mt-3 flex items-center justify-between gap-2 font-mono text-[10px] uppercase tracking-[0.12em] text-slate-400">
                  <span>{group.lines.length.toLocaleString("pt-BR")} linhas</span>
                  <span>{group.calcCount.toLocaleString("pt-BR")} calc</span>
                  <span>{group.auxCount.toLocaleString("pt-BR")} checks</span>
                </div>
              </button>
            ))}
          </div>
        </section>

        {selected && (
          <SectionCard
            icon={<FileSpreadsheet className="h-4 w-4" />}
            title={selected.name}
            description={
              isTemporaryBlock
                ? `${selected.name} · quadros exibidos em sequência, seguindo a lógica visual do Excel.`
                : selected.hint
            }
            actions={
              <span className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                <Lock className="h-3 w-3" />
                Export bloqueado
              </span>
            }
            noPadding
          >
            <div className="grid grid-cols-2 divide-x divide-slate-200 border-b border-slate-200 bg-slate-50/60 md:grid-cols-5">
              <BlockMetric label="IRPJ" value={metricFromRows(selected, "irpj")} />
              <BlockMetric label="CSLL" value={metricFromRows(selected, "csll")} />
              <BlockMetric label="Linhas" value={selected.lines.length.toLocaleString("pt-BR")} />
              <BlockMetric label="Checks auxiliares" value={selected.auxCount.toString()} tone={selected.auxCount ? "info" : undefined} />
              <BlockMetric label="Divergências" value={selected.nokCount.toString()} tone={selected.nokCount ? "warn" : undefined} />
            </div>
            {isTemporaryBlock ? (
              <TemporaryExcelStack
                activeId={selectedQuadroId}
                columns={model.columns}
                onSelect={setSelectedQuadroId}
                parent={selected}
                subgroups={subgroups}
              />
            ) : (
              <LalurGroupTable columns={columnsForGroup(model.columns, selected)} group={selected} />
            )}
          </SectionCard>
        )}
      </PageBody>
    </AppShell>
  );
}

function LalurGroupTable({ columns, group }: { columns: SheetColumn[]; group: LalurGroup }) {
  const visible = columns.length ? columns : [];
  const minWidth = visible.reduce((sum, c, i) => sum + widthFor(prettyHeader(c, i)), 0);
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-[12px]" style={{ tableLayout: "fixed", minWidth: `${Math.max(minWidth, 900)}px` }}>
        <colgroup>
          {visible.map((c, i) => (
            <col key={c.key} style={{ width: `${widthFor(prettyHeader(c, i))}px` }} />
          ))}
        </colgroup>
        <thead>
          <tr className="border-b border-slate-300 bg-slate-50 font-mono text-[10px] uppercase tracking-[0.16em] text-slate-600">
            {visible.map((c, i) => (
              <th key={c.key} className={cn("px-3 py-3", i <= 1 ? "text-left" : "text-center")}>
                {prettyHeader(c, i)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {group.lines.map((line, rowIndex) => (
            <LalurRow key={rowIndex} line={line} columns={visible} />
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ExcelQuadroTable({ columns, group }: { columns: SheetColumn[]; group: LalurGroup }) {
  const visible = columns.length ? columns : [];
  const minWidth = 68 + visible.reduce((sum, c, i) => sum + widthFor(prettyHeader(c, i)), 0);

  return (
    <div className="overflow-x-auto border-t border-[#9fb8d6] bg-white">
      <table
        className="w-full border-collapse text-[12px]"
        style={{ tableLayout: "fixed", minWidth: `${Math.max(minWidth, 1120)}px` }}
      >
        <colgroup>
          <col style={{ width: "68px" }} />
          {visible.map((c, i) => (
            <col key={c.key} style={{ width: `${widthFor(prettyHeader(c, i))}px` }} />
          ))}
        </colgroup>
        <thead>
          <tr className="border-b border-[#9fb8d6] bg-[#dbe7f3] font-mono text-[10px] uppercase tracking-[0.16em] text-primary-deep">
            <th className="sticky left-0 z-30 bg-[#dbe7f3] px-3 py-3 text-left">
              Linha
            </th>
            {visible.map((c, i) => (
              <th
                key={c.key}
                className={cn(
                  "px-3 py-3",
                  i <= 1 ? "text-left" : "text-center",
                  i === 0 && "sticky left-[68px] z-20 bg-[#dbe7f3]",
                  i === 1 && "sticky left-[278px] z-20 bg-[#dbe7f3]",
                )}
              >
                {prettyHeader(c, i)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {group.lines.map((line, rowIndex) => (
            <ExcelQuadroRow key={rowIndex} line={line} columns={visible} />
          ))}
        </tbody>
      </table>
    </div>
  );
}

function TemporaryExcelStack({
  activeId,
  columns,
  onSelect,
  parent,
  subgroups,
}: {
  activeId: string | null;
  columns: SheetColumn[];
  onSelect: (id: string) => void;
  parent: LalurGroup;
  subgroups: LalurSubgroup[];
}) {
  const quadros = subgroups.length
    ? subgroups
    : [{
        id: `${parent.id}-all`,
        name: parent.name,
        lines: parent.lines,
        calcCount: parent.calcCount,
        nokCount: parent.nokCount,
        auxCount: parent.auxCount,
      }];
  const activeIndex = Math.max(0, quadros.findIndex((subgroup) => subgroup.id === activeId));
  const active = quadros[activeIndex] ?? quadros[0];
  const activeGroup: LalurGroup = {
    ...parent,
    id: active.id,
    name: active.name,
    lines: active.lines,
    calcCount: active.calcCount,
    nokCount: active.nokCount,
    auxCount: active.auxCount,
  };
  const activeColumns = columnsForGroup(columns, activeGroup);
  const activeBoxes = auxiliaryBoxesForQuadro(parent.lines, active);

  return (
    <div className="bg-slate-100/70 p-4">
      <div className="mb-4 rounded-lg border border-blue-100 bg-blue-50/70 px-4 py-3">
        <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.18em] text-primary-deep">
          Quadros do bloco temporário
        </p>
        <p className="mt-1 text-sm text-slate-700">
          Escolha um quadro. A tabela abre só aquele trecho da LALUR, preservando as colunas reais com informação, inclusive checks e auxiliares no mesmo contexto.
        </p>
      </div>

      <div className="grid gap-4 xl:grid-cols-[360px_minmax(0,1fr)]">
        <aside className="overflow-hidden rounded-lg border border-slate-200 bg-white">
          <div className="border-b border-slate-200 bg-slate-50 px-4 py-3">
            <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500">
              {quadros.length} quadro(s)
            </p>
          </div>
          <div className="max-h-[620px] overflow-y-auto p-2">
            {quadros.map((subgroup, index) => (
              <button
                key={subgroup.id}
                type="button"
                onClick={() => onSelect(subgroup.id)}
                className={cn(
                  "mb-2 w-full rounded-lg border px-3 py-3 text-left transition-colors",
                  active.id === subgroup.id
                    ? "border-primary bg-blue-50 shadow-sm"
                    : "border-slate-200 bg-white hover:bg-slate-50",
                )}
                style={{ paddingLeft: `${12 + (subgroup.level ?? 0) * 18}px` }}
              >
                <div className="flex items-start gap-3">
                  <span className={cn(
                    "mt-0.5 flex h-6 min-w-6 items-center justify-center rounded-full font-mono text-[10px] font-bold",
                    active.id === subgroup.id ? "bg-primary text-white" : "bg-slate-100 text-slate-500",
                  )}>
                    {index + 1}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="line-clamp-2 block text-[13px] font-bold leading-snug text-slate-950">
                      {subgroup.name}
                    </span>
                    <span className="mt-2 flex flex-wrap gap-2 font-mono text-[9.5px] uppercase tracking-[0.12em] text-slate-400">
                      {subgroup.rowStart && (
                        <span>
                          {subgroup.rowStart}{subgroup.rowEnd && subgroup.rowEnd !== subgroup.rowStart ? `-${subgroup.rowEnd}` : ""}
                        </span>
                      )}
                      <span>{subgroup.lines.length} linhas</span>
                      <span>{subgroup.calcCount} calc</span>
                      <span className={subgroup.auxCount ? "text-amber-700" : ""}>
                        {subgroup.auxCount} checks
                      </span>
                    </span>
                  </span>
                </div>
              </button>
            ))}
          </div>
        </aside>

        <section className="min-w-0 overflow-hidden rounded-lg border border-[#b7cce4] bg-white shadow-sm">
          <header className="border-b border-[#b7cce4] bg-[#eef4fb] px-4 py-3">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="min-w-0">
                <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.18em] text-primary-deep">
                  Quadro {activeIndex + 1} de {quadros.length}
                  {active.rowStart ? ` · linhas ${active.rowStart}${active.rowEnd && active.rowEnd !== active.rowStart ? `-${active.rowEnd}` : ""}` : ""}
                </p>
                <h3 className="mt-1 text-[17px] font-bold leading-tight text-slate-950">
                  {active.name}
                </h3>
              </div>
              <AuxiliaryBoxStrip boxes={activeBoxes} />
            </div>
          </header>
          <ExcelQuadroTable columns={activeColumns} group={activeGroup} />
        </section>
      </div>
    </div>
  );
}

function GroupMoneySummary({ group }: { group: LalurGroup }) {
  return (
    <span className="mt-3 grid grid-cols-2 gap-3 text-left font-mono text-[10px] uppercase tracking-[0.14em] text-slate-400">
      <span>
        <span className="block text-[9px] font-semibold text-slate-400">IRPJ</span>
        <span className="block text-[12px] font-semibold normal-case tracking-normal text-slate-950">{metricFromRows(group, "irpj")}</span>
      </span>
      <span>
        <span className="block text-[9px] font-semibold text-slate-400">CSLL</span>
        <span className="block text-[12px] font-semibold normal-case tracking-normal text-slate-950">{metricFromRows(group, "csll")}</span>
      </span>
    </span>
  );
}

function TemporaryProvisionNavigator({
  subgroups,
  activeId,
  onSelect,
}: {
  subgroups: LalurSubgroup[];
  activeId?: string;
  onSelect: (id: string) => void;
}) {
  const activeIndex = Math.max(0, subgroups.findIndex((s) => s.id === activeId));
  const active = subgroups[activeIndex] ?? subgroups[0];
  const previous = subgroups[Math.max(0, activeIndex - 1)];
  const next = subgroups[Math.min(subgroups.length - 1, activeIndex + 1)];

  return (
    <div className="border-b border-slate-200 bg-white px-4 py-3">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="font-mono text-[9.5px] font-semibold uppercase tracking-[0.18em] text-slate-500">
            Quadros de provisões temporárias
          </p>
          <p className="text-xs text-slate-600">
            Este trecho da planilha tem muitos quadros. Escolha um quadro por vez para ver valores, linhas e checks juntos.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => onSelect(previous.id)}
            disabled={activeIndex === 0}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Anterior
          </button>
          <select
            value={active?.id}
            onChange={(e) => onSelect(e.target.value)}
            className="h-9 min-w-[420px] rounded-lg border border-slate-200 bg-white px-3 text-[13px] font-medium text-slate-900 outline-none focus:border-primary"
          >
            {subgroups.map((subgroup, index) => (
              <option key={subgroup.id} value={subgroup.id}>
                {index + 1}. {subgroup.name}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => onSelect(next.id)}
            disabled={activeIndex === subgroups.length - 1}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Próximo
          </button>
        </div>
      </div>

      {active && (
        <div className="grid gap-2 rounded-lg border border-blue-100 bg-blue-50/60 p-3 md:grid-cols-5">
          <MiniMetric label="Quadro" value={`${activeIndex + 1} de ${subgroups.length}`} />
          <MiniMetric label="IRPJ" value={metricFromLines(active.lines, "irpj")} />
          <MiniMetric label="CSLL" value={metricFromLines(active.lines, "csll")} />
          <MiniMetric label="Linhas" value={active.lines.length.toString()} />
          <MiniMetric label="Checks" value={active.auxCount ? active.auxCount.toString() : "0"} tone={active.auxCount ? "warn" : undefined} />
        </div>
      )}
    </div>
  );
}

function MiniMetric({ label, value, tone }: { label: string; value: string; tone?: "warn" }) {
  return (
    <div>
      <p className="font-mono text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-500">{label}</p>
      <p className={cn("mt-1 font-mono text-[12px] font-semibold tabular-nums", tone === "warn" ? "text-amber-700" : "text-slate-950")}>
        {value}
      </p>
    </div>
  );
}

function AuxiliaryBoxStrip({ boxes }: { boxes: AuxiliaryBox[] }) {
  if (boxes.length === 0) {
    return (
      <div className="min-w-[260px] rounded-sm border border-[#b7cce4] bg-white px-3 py-2 text-right">
        <p className="font-mono text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-400">
          Sem caixa auxiliar neste quadro
        </p>
      </div>
    );
  }

  return (
    <div className="grid min-w-[420px] max-w-[620px] flex-1 grid-cols-1 gap-2 sm:grid-cols-2 xl:grid-cols-3">
      {boxes.map((box) => (
        <div key={box.id} className="overflow-hidden rounded-sm border border-[#9fb8d6] bg-white shadow-[0_1px_0_rgba(15,23,42,0.04)]">
          <div className="bg-[#2f5f93] px-2 py-1 font-mono text-[9.5px] font-bold uppercase tracking-[0.08em] text-white">
            {box.label}
          </div>
          <div className="min-h-8 bg-[#eef4fb] px-2 py-1.5 text-right font-mono text-[12px] font-bold tabular-nums text-slate-950">
            {box.value == null ? "—" : <LalurCell value={box.value} />}
          </div>
        </div>
      ))}
    </div>
  );
}

function AuxiliaryChecksPanel({ group }: { group: LalurGroup }) {
  const lines = group.lines.filter((line) => line.kind === "aux");
  return (
    <div className="border-b border-slate-200 bg-amber-50/40 px-4 py-3">
      <div className="mb-2 flex items-center justify-between gap-3">
        <div>
          <p className="font-mono text-[9.5px] font-semibold uppercase tracking-[0.18em] text-amber-700">
            Checks auxiliares deste bloco
          </p>
          <p className="text-xs text-slate-600">Esses checks permanecem junto do bloco ao qual se referem.</p>
        </div>
        <span className="rounded-full bg-white px-2 py-1 font-mono text-[10px] font-semibold text-amber-700 ring-1 ring-amber-200">
          {lines.length} item(ns)
        </span>
      </div>
      <div className="grid gap-2 md:grid-cols-2">
        {lines.slice(0, 6).map((line, index) => (
          <div key={index} className="rounded-md border border-amber-200 bg-white px-3 py-2">
            <p className="truncate font-mono text-[10px] font-semibold uppercase tracking-[0.14em] text-primary-deep" title={rowText(line.row)}>
              {firstMeaningfulText(line.row)}
            </p>
            <p className="mt-1 truncate font-mono text-[11px] text-slate-700" title={numericTexts(line.row).join(" · ")}>
              {numericTexts(line.row).join(" · ") || "Sem valor numérico exibido pelo motor"}
            </p>
          </div>
        ))}
      </div>
      {lines.length > 6 && (
        <p className="mt-2 text-xs text-slate-500">Mais {lines.length - 6} check(s) aparecem na tabela do bloco.</p>
      )}
    </div>
  );
}

function LalurRow({ line, columns }: { line: LalurLine; columns: SheetColumn[] }) {
  if (line.kind === "section") {
    const label = firstMeaningfulText(line.row);
    return (
      <tr>
        <td colSpan={columns.length} className="border-b border-primary bg-slate-100 px-3 py-3 font-mono text-[11px] font-semibold uppercase tracking-[0.22em] text-primary-deep">
          {label}
        </td>
      </tr>
    );
  }

  const isTitle = line.kind === "title";
  const isTotal = line.kind === "total";
  const isAux = line.kind === "aux";

  return (
    <tr className={cn("border-b border-slate-100", isTitle && "bg-blue-50/80 font-semibold", isTotal && "bg-slate-100 font-bold", isAux && "bg-sky-50/70 font-semibold text-primary-deep")}>
      {columns.map((col, index) => (
        <td key={col.key} className={cn("px-3 py-3", index <= 1 ? "text-left" : "text-center")}>
          <LalurCell value={line.row[col.key]} code={index === 0} />
        </td>
      ))}
    </tr>
  );
}

function ExcelQuadroRow({ line, columns }: { line: LalurLine; columns: SheetColumn[] }) {
  const rowNumber = excelRowNumber(line.row);

  if (line.kind === "section") {
    const label = firstMeaningfulText(line.row);
    return (
      <tr>
        <td className="sticky left-0 z-20 border-b border-primary bg-blue-50 px-3 py-3 font-mono text-[10px] font-semibold text-primary-deep">
          {rowNumber ?? "—"}
        </td>
        <td
          colSpan={columns.length}
          className="border-b border-primary bg-blue-50 px-3 py-3 font-mono text-[11px] font-bold uppercase tracking-[0.2em] text-primary-deep"
        >
          {label}
        </td>
      </tr>
    );
  }

  const isTitle = line.kind === "title";
  const isTotal = line.kind === "total";
  const isAux = line.kind === "aux";
  const isBlueprintHeader = isBlueprintHeaderLine(line);
  const rowBg = isAux
    ? "bg-[#eef7ff]"
    : isBlueprintHeader
      ? "bg-[#dbe7f3]"
      : isTitle
        ? "bg-[#eaf2fb]"
        : isTotal
          ? "bg-[#d7e5f5]"
          : "bg-white";

  return (
    <tr
      className={cn(
        "border-b border-[#e2ebf5]",
        rowBg,
        (isTitle || isBlueprintHeader) && "font-bold text-primary-deep",
        isTotal && "border-t border-primary font-bold",
        isAux && "font-semibold text-primary-deep",
      )}
    >
      <td className={cn("sticky left-0 z-20 px-3 py-3.5 align-middle font-mono text-[10px] font-semibold tabular-nums text-slate-500", rowBg)}>
        {rowNumber ?? "—"}
      </td>
      {columns.map((col, index) => (
        <td
          key={col.key}
          className={cn(
            "px-3 py-3.5 align-middle",
            index <= 1 ? "text-left" : "text-center",
            index === 0 && "sticky left-[68px] z-10",
            index === 1 && "sticky left-[278px] z-10",
            rowBg,
          )}
        >
          <LalurCell value={line.row[col.key]} code={index === 0} />
        </td>
      ))}
    </tr>
  );
}

function LalurCell({ value, code }: { value: unknown; code?: boolean }) {
  const d = cellDisplay(value);
  return (
    <span className={cn("inline-flex max-w-full items-baseline justify-center gap-1 whitespace-nowrap", code && "font-mono tabular-nums text-slate-600")} title={d.tooltip ?? d.text}>
      <span className={cn("min-w-0", code ? "truncate" : "font-mono tabular-nums text-slate-950")}>{d.text}</span>
      <span className="shrink-0 scale-75 origin-left">
        <AltCalcBadge alt={d.isAltered} calc={d.isFormula} />
      </span>
    </span>
  );
}

function BlockMetric({ label, value, tone }: { label: string; value: string; tone?: "info" | "warn" }) {
  return (
    <div className="px-4 py-3">
      <p className="font-mono text-[9.5px] font-semibold uppercase tracking-[0.18em] text-slate-500">{label}</p>
      <p className={cn("mt-1 font-mono text-base font-semibold tabular-nums", tone === "warn" ? "text-rose-700" : tone === "info" ? "text-primary-deep" : "text-slate-950")}>
        {value}
      </p>
    </div>
  );
}

function Kpi({
  label,
  value,
  hint,
  tone,
  icon,
}: {
  label: string;
  value: string;
  hint?: string;
  tone?: "warn" | "lock";
  icon?: React.ReactNode;
}) {
  const accent =
    tone === "warn" ? "text-rose-700" : tone === "lock" ? "text-slate-500" : "text-slate-900";
  return (
    <div className="px-4 py-3">
      <p className="flex items-center gap-1 font-mono text-[9px] font-semibold uppercase tracking-[0.18em] text-slate-500">
        {icon} {label}
      </p>
      <p className={`mt-1 font-mono text-lg font-semibold tabular-nums ${accent}`}>{value}</p>
      {hint && <p className="mt-0.5 font-mono text-[9.5px] uppercase tracking-[0.12em] text-slate-400">{hint}</p>}
    </div>
  );
}
