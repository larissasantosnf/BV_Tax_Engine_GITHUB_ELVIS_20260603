// Viewer institucional padrão para qualquer sheet do Flask. Compacto, denso,
// table-layout fixed, usa blueprints para reordenar/renomear colunas sem
// jamais esconder dados reais. Slots não casados ficam no final.
//
// Regras invioláveis:
//  - display_value ?? value como texto visível;
//  - fórmula só em tooltip;
//  - ALT/CALC só por metadado real do backend;
//  - sem cálculo no frontend;
//  - check ✓/✗ apenas por metadado, nunca inferido por diferença.

import { useMemo } from "react";
import { Check, X, Minus } from "lucide-react";
import { AltCalcBadge } from "@/components/bv/Badges";
import { cellDisplay, normalizeSheet, plainText, rowKind } from "@/lib/sheet-shape";
import {
  DEFAULT_WIDTH,
  findBlueprint,
  type SheetBlueprint,
  type SlotDef,
} from "@/lib/sheet-blueprints";
import type { SheetColumn, SheetPayload } from "@/lib/flask-api";
import { cn } from "@/lib/utils";

interface ResolvedColumn {
  key: string;            // chave real do payload normalizado
  label: string;          // header curto
  long?: string;          // tooltip do header
  kind: SlotDef["kind"];
  width?: number;
  align: "left" | "right" | "center";
  fromBlueprint: boolean; // veio de um slot definido?
}

function matchSlot(slot: SlotDef, columns: SheetColumn[], used: Set<string>): SheetColumn | null {
  for (const c of columns) {
    if (used.has(c.key)) continue;
    const lbl = String(c.label ?? c.key);
    if (slot.match.some((re) => re.test(lbl))) return c;
  }
  return null;
}

function resolveColumns(
  columns: SheetColumn[],
  blueprint: SheetBlueprint | null,
  rows: Record<string, unknown>[],
): ResolvedColumn[] {
  const used = new Set<string>();
  const out: ResolvedColumn[] = [];

  if (blueprint) {
    for (const slot of blueprint.slots) {
      const real = matchSlot(slot, columns, used);
      if (!real) continue;
      used.add(real.key);
      // Check/status só aparece como coluna principal quando o backend manda
      // um status explícito. Não inferimos OK/NOK a partir de diferença.
      if (slot.kind === "check" && !rows.some((r) => checkFromCell(r[real.key]) !== "neutral")) {
        continue;
      }
      out.push({
        key: real.key,
        label: slot.label,
        long: slot.long ?? String(real.label ?? real.key),
        kind: slot.kind,
        width: slot.width ?? DEFAULT_WIDTH[slot.kind],
        align: slot.kind === "num" ? "right" : slot.kind === "check" ? "center" : "left",
        fromBlueprint: true,
      });
    }
  }

  // Colunas que sobraram (reais do backend que não casaram nenhum slot) — vão ao final.
  for (const c of columns) {
    if (used.has(c.key)) continue;
    const lbl = String(c.label ?? c.key);
    // Heurística: detecta numérica olhando o align declarado.
    const isNum = c.align === "right";
    out.push({
      key: c.key,
      label: lbl.length > 22 ? lbl.slice(0, 20) + "…" : lbl,
      long: lbl,
      kind: isNum ? "num" : "text",
      width: isNum ? DEFAULT_WIDTH.num : undefined,
      align: isNum ? "right" : "left",
      fromBlueprint: false,
    });
  }
  return out;
}

function checkFromCell(raw: unknown): "ok" | "nok" | "neutral" {
  if (raw == null) return "neutral";
  const d = cellDisplay(raw);
  if (typeof d.value === "boolean") return d.value ? "ok" : "nok";
  const t = d.text.trim().toLowerCase();
  if (!t || t === "—") return "neutral";
  if (/^(ok|true|sim|✓|✔|match|conforme)$/.test(t)) return "ok";
  if (/^(nok|false|n[ãa]o|✗|✘|x|diverg|fail)/.test(t)) return "nok";
  return "neutral";
}

export interface SheetTableProps {
  /** Nome da sheet (usado para casar blueprint). */
  name?: string;
  payload: SheetPayload;
  /** Permite forçar densidade. Default vem do blueprint ou "compact". */
  density?: "compact" | "dense";
  /** Texto opcional de busca a aplicar nas linhas (filter client-side). */
  filter?: string;
  /** Mostrar aviso quando colunas extras (não mapeadas) aparecerem. */
  showExtraColumnsNotice?: boolean;
}

export function SheetTable({
  name,
  payload,
  density,
  filter,
  showExtraColumnsNotice = false,
}: SheetTableProps) {
  const blueprint = useMemo(() => findBlueprint(name ?? payload.name), [name, payload.name]);
  const { columns, rows } = useMemo(() => normalizeSheet(payload), [payload]);
  const resolved = useMemo(() => resolveColumns(columns, blueprint, rows), [columns, blueprint, rows]);

  const mainColumns = useMemo(() => {
    if (!blueprint) return resolved;
    const primary = resolved.filter((c) => c.fromBlueprint);
    return primary.length > 0 ? primary : resolved;
  }, [blueprint, resolved]);

  const extraColumns = useMemo(() => {
    if (!blueprint || mainColumns.length === resolved.length) return [];
    return resolved.filter((c) => !c.fromBlueprint);
  }, [blueprint, mainColumns.length, resolved]);

  const dens = density ?? blueprint?.density ?? "compact";
  const padY = dens === "dense" ? "py-1" : "py-1.5";
  const padX = dens === "dense" ? "px-1.5" : "px-2";
  const fontSize = dens === "dense" ? "text-[11px]" : "text-[11.5px]";

  const filtered = useMemo(() => {
    if (!filter) return rows;
    const s = filter.toLowerCase();
    return rows.filter((r) =>
      resolved.some((c) => plainText(r[c.key]).toLowerCase().includes(s)),
    );
  }, [rows, filter, resolved]);

  const extrasCount = extraColumns.length;

  const widthFor = (c: ResolvedColumn): number => {
    if (c.width) return c.width;
    if (c.kind === "label") return dens === "dense" ? 260 : 320;
    if (c.kind === "text") return 180;
    return DEFAULT_WIDTH[c.kind] ?? 120;
  };
  const minTableWidth = mainColumns.reduce((sum, c) => sum + widthFor(c), 0);

  if (mainColumns.length === 0) {
    return (
      <div className="px-5 py-10 text-center text-xs text-muted-foreground">
        Nenhuma coluna retornada pelo backend.
      </div>
    );
  }

  return (
    <div className="w-full">
      {showExtraColumnsNotice && blueprint && extrasCount > 0 && (
        <div className="border-b border-amber-200 bg-amber-50 px-3 py-1 text-[10.5px] text-amber-900">
          {extrasCount} coluna(s) extra do backend foram preservadas no detalhe para não quebrar a tabela principal.
        </div>
      )}
      <div className="w-full overflow-x-auto">
        <table
          className={cn("w-full border-collapse", fontSize)}
          style={{ tableLayout: "fixed", minWidth: `${minTableWidth}px` }}
        >
          <colgroup>
            {mainColumns.map((c) => (
              <col key={c.key} style={{ width: `${widthFor(c)}px` }} />
            ))}
          </colgroup>
          <thead className="sticky top-0 z-10">
            <tr className="border-b border-slate-300 bg-slate-50 text-[10px] uppercase tracking-[0.08em] text-slate-600">
              {mainColumns.map((c) => (
                <th
                  key={c.key}
                  title={c.long}
                  className={cn(
                    "font-mono font-semibold",
                    padX,
                    "py-1.5",
                    c.align === "right" && "text-right",
                    c.align === "center" && "text-center",
                    c.align === "left" && "text-left",
                  )}
                >
                  <span className="truncate inline-block max-w-full align-middle">{c.label}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={mainColumns.length} className="px-3 py-10 text-center text-xs text-muted-foreground">
                  Nenhuma linha retornada pelo backend.
                </td>
              </tr>
            ) : (
              filtered.map((r, i) => {
                const kind = rowKind(r);
                if (kind === "section") {
                  const firstLabelCol = resolved.find((c) => c.kind === "label") ?? resolved[0];
                  const lbl = firstLabelCol ? plainText(r[firstLabelCol.key]) : "";
                  return (
                    <tr key={i}>
                      <td
                        colSpan={mainColumns.length}
                        className="bg-info-soft/70 px-2 py-1 font-mono text-[10px] font-semibold uppercase tracking-[0.16em] text-primary-deep"
                      >
                        {lbl || "—"}
                      </td>
                    </tr>
                  );
                }
                const isTotal = kind === "total" || kind === "subtotal";
                const isDiv = kind === "divergent";
                return (
                  <tr
                    key={i}
                    className={cn(
                      "border-b border-slate-100 transition-colors hover:bg-slate-50/70",
                      i % 2 === 1 && !isTotal && !isDiv && "bg-slate-50/40",
                      isTotal && "bg-slate-100 font-semibold",
                      isDiv && "bg-rose-50/40",
                    )}
                  >
                    {mainColumns.map((c) => (
                      <SheetCellRender
                        key={c.key}
                        col={c}
                        raw={r[c.key]}
                        padX={padX}
                        padY={padY}
                        isTotal={isTotal}
                        isDiv={isDiv}
                      />
                    ))}
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
      {showExtraColumnsNotice && extraColumns.length > 0 && (
        <ExtraColumnsDetails
          rows={filtered}
          columns={extraColumns}
          padX={padX}
          padY={padY}
          widthFor={widthFor}
        />
      )}
    </div>
  );
}

function ExtraColumnsDetails({
  rows,
  columns,
  padX,
  padY,
  widthFor,
}: {
  rows: Record<string, unknown>[];
  columns: ResolvedColumn[];
  padX: string;
  padY: string;
  widthFor: (c: ResolvedColumn) => number;
}) {
  const minWidth = columns.reduce((sum, c) => sum + widthFor(c), 0);
  return (
    <details className="border-t border-slate-200 bg-slate-50/60">
      <summary className="cursor-pointer px-3 py-2 font-mono text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-500 hover:text-slate-800">
        Mostrar {columns.length} coluna(s) extra do backend
      </summary>
      <div className="overflow-x-auto border-t border-slate-200 bg-white">
        <table className="w-full border-collapse text-[11px]" style={{ tableLayout: "fixed", minWidth: `${minWidth}px` }}>
          <colgroup>
            {columns.map((c) => (
              <col key={c.key} style={{ width: `${widthFor(c)}px` }} />
            ))}
          </colgroup>
          <thead>
            <tr className="border-b border-slate-200 bg-slate-50 text-[9.5px] uppercase tracking-[0.08em] text-slate-500">
              {columns.map((c) => (
                <th key={c.key} title={c.long} className={cn("px-2 py-1.5 font-mono font-semibold", c.align === "right" && "text-right")}>
                  <span className="inline-block max-w-full truncate align-middle">{c.label}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i} className="border-b border-slate-100">
                {columns.map((c) => (
                  <SheetCellRender
                    key={c.key}
                    col={c}
                    raw={r[c.key]}
                    padX={padX}
                    padY={padY}
                    isTotal={false}
                    isDiv={false}
                  />
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

function SheetCellRender({
  col,
  raw,
  padX,
  padY,
  isTotal,
  isDiv,
}: {
  col: ResolvedColumn;
  raw: unknown;
  padX: string;
  padY: string;
  isTotal: boolean;
  isDiv: boolean;
}) {
  // check column: ✓/✗/— vindo só de metadado (boolean ou string OK/NOK).
  if (col.kind === "check") {
    const c = checkFromCell(raw);
    return (
      <td className={cn(padX, padY, "text-center")} title={cellDisplay(raw).tooltip}>
        {c === "ok" ? (
          <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200">
            <Check className="h-3 w-3" strokeWidth={2.5} />
          </span>
        ) : c === "nok" ? (
          <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-rose-50 text-rose-700 ring-1 ring-rose-200">
            <X className="h-3 w-3" strokeWidth={2.5} />
          </span>
        ) : (
          <Minus className="inline h-3 w-3 text-slate-300" />
        )}
      </td>
    );
  }

  const d = cellDisplay(raw);

  if (col.kind === "cosif" || col.kind === "code") {
    const t = d.text === "—" ? "—" : d.text;
    const short = col.kind === "cosif" && t.length > 12 ? t.slice(0, 12) : t;
    return (
      <td className={cn(padX, padY, "min-w-0 overflow-hidden font-mono text-[10.5px] tabular-nums text-slate-500")} title={d.tooltip ?? t}>
        <span className="truncate inline-block max-w-full align-middle">{short}</span>
      </td>
    );
  }

  if (col.kind === "num") {
    return (
      <td className={cn(padX, padY, "min-w-0 overflow-hidden text-right")} title={d.tooltip}>
        <span className="flex min-w-0 items-center justify-end gap-1 whitespace-nowrap">
          <span
            className={cn(
              "min-w-0 truncate font-mono tabular-nums text-[11px]",
              isTotal ? "text-slate-900" : "text-slate-700",
              isDiv && "font-semibold text-rose-800",
            )}
          >
            {d.text}
          </span>
          <span className="flex shrink-0 scale-90 items-center gap-0.5 origin-right">
            <AltCalcBadge alt={d.isAltered} calc={d.isFormula} />
          </span>
        </span>
      </td>
    );
  }

  // label / text
  return (
    <td
      className={cn(
        padX,
        padY,
        col.align === "right" && "text-right",
        col.kind === "label" && "font-medium text-slate-900",
        col.kind === "text" && "text-slate-700",
      )}
      title={d.tooltip ?? d.text}
    >
      <span className="truncate inline-block max-w-full align-middle">{d.text}</span>
    </td>
  );
}
