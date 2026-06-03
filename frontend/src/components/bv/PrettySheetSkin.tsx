// Skin "bonita" parametrizável para sheets com layout próprio (LAIR/LEAD/LALUR).
// Recebe um payload real do Flask + a definição de slots de coluna e renderiza
// a tabela com os badges e a estética corporativa. Nada é calculado aqui:
// o que aparece é exatamente o que o backend mandou em display_value/value.
//
// Slot detection é por keyword no label do header (depois do promote do
// normalizeSheet). Se um slot não é encontrado → célula vira "—" e o slot
// aparece no header em itálico ("não mapeado").

import { useMemo, useState, type ReactNode } from "react";
import { Search, ChevronDown } from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { AltCalcBadge, StatusChip } from "@/components/bv/Badges";
import { cn } from "@/lib/utils";
import {
  cellDisplay,
  normalizeSheet,
  pickColumn,
  plainText,
  rowKind,
  type RowKind,
} from "@/lib/sheet-shape";
import type { SheetColumn, SheetPayload } from "@/lib/flask-api";

export interface SlotDef {
  label: string;
  keywords: (string | RegExp)[];
  align?: "left" | "right" | "center";
  width?: string;            // ex.: "w-[140px]"
  mono?: boolean;            // monospace + tabular nums
  bold?: boolean;            // negrito (descrição em totais)
  asLabel?: boolean;         // este slot é o "label" da linha (negrito)
  kind?: "check";            // render especial (✓ / ✗) baseado no valor
}

export interface PrettySheetSkinProps {
  payload: SheetPayload;
  title: string;
  description?: string;
  subtitle?: string;
  icon?: ReactNode;
  slots: SlotDef[];
  searchableSlots?: string[]; // labels dos slots que entram no filtro de busca
  back?: { to: string; label: string };
  legend?: boolean;
  actions?: ReactNode;
  periodo?: string;
}

// Classifica linha quando o backend não manda `kind` explicit (matriz crua).
function inferRowKind(row: Record<string, unknown>, columns: SheetColumn[], labelCol: SheetColumn | null): RowKind {
  const explicit = rowKind(row);
  if (explicit !== "row") return explicit;
  if (!labelCol) return "row";
  const lbl = plainText(row[labelCol.key]);
  const isUpper = lbl.length > 2 && lbl === lbl.toUpperCase() && /[A-ZÀ-Ý]/.test(lbl);
  const otherFilled = columns.some((c) => c.key !== labelCol.key && plainText(row[c.key]).length > 0);
  if (/^total\b|^total /i.test(lbl)) return "total";
  if (/^subtotal\b/i.test(lbl)) return "subtotal";
  if (isUpper && !otherFilled) return "section";
  return "row";
}

export function PrettySheetSkin({
  payload,
  title,
  description,
  subtitle,
  icon,
  slots,
  searchableSlots,
  back,
  legend,
  actions,
  periodo,
}: PrettySheetSkinProps) {
  const { columns, rows, status } = useMemo(() => normalizeSheet(payload), [payload]);

  // Mapeia cada slot → coluna real (pode ser null se não achou).
  const slotColumns = useMemo(
    () => slots.map((s) => pickColumn(columns, s.keywords)),
    [columns, slots],
  );
  const labelSlotIdx = slots.findIndex((s) => s.asLabel);
  const labelCol = labelSlotIdx >= 0 ? slotColumns[labelSlotIdx] : columns[0] ?? null;

  // Search opcional: filtra por texto em qualquer dos slots indicados.
  const [q, setQ] = useState("");
  const searchableIdx = useMemo(() => {
    if (!searchableSlots?.length) return [] as number[];
    return slots
      .map((s, i) => (searchableSlots.includes(s.label) ? i : -1))
      .filter((i) => i >= 0);
  }, [slots, searchableSlots]);

  const filteredRows = useMemo(() => {
    if (!q || searchableIdx.length === 0) return rows;
    const s = q.toLowerCase();
    return rows.filter((r) =>
      searchableIdx.some((i) => {
        const col = slotColumns[i];
        if (!col) return false;
        return plainText(r[col.key]).toLowerCase().includes(s);
      }),
    );
  }, [rows, q, searchableIdx, slotColumns]);

  const tone =
    status === "SIMULATED" || status === "OK"
      ? "success"
      : status === "PARTIAL" || status === "ALERT" || status === "NOK"
        ? "danger"
        : "neutral";

  const unmappedCount = slotColumns.filter((c) => !c).length;

  return (
    <AppShell>
      <CorporateHeader
        subtitle={subtitle ?? payload.subtitle ?? `Dados reais — ${title}`}
        periodo={periodo}
        back={back ?? { to: "/dashboard", label: "Fechar sheet" }}
      />
      <PageBody>
        <SectionCard
          icon={icon}
          title={title}
          description={description}
          actions={
            <div className="flex items-center gap-2">
              {searchableIdx.length > 0 && (
                <div className="relative">
                  <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                  <input
                    value={q}
                    onChange={(e) => setQ(e.target.value)}
                    placeholder="Buscar"
                    className="h-9 w-60 rounded-sm border border-slate-200 bg-white pl-8 pr-3 text-xs text-slate-900 outline-none transition-colors focus:border-slate-900 placeholder:text-slate-400"
                  />
                </div>
              )}
              {legend && (
                <div className="hidden items-center gap-3 text-[10px] font-medium uppercase tracking-widest text-ink-5 md:flex">
                  <span className="inline-flex items-center gap-1">
                    <span className="rounded-sm bg-warning-soft px-1.5 py-0.5 text-[9px] font-bold tracking-wider text-warning-foreground/80">
                      ALT
                    </span>
                    Alterado
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <span className="rounded-sm bg-info-soft px-1.5 py-0.5 text-[9px] font-bold tracking-wider text-primary-deep">
                      CALC
                    </span>
                    Calculado
                  </span>
                </div>
              )}
              {actions}
              <StatusChip tone={tone}>{status || "—"}</StatusChip>
            </div>
          }
          noPadding
        >
          {(() => {
            const mappedCount = slots.length - unmappedCount;
            // Fallback workbook-like: quando os slots não casam com o backend,
            // renderiza as colunas REAIS detectadas (sem inventar campos vazios).
            const useFallback = mappedCount < 2 && columns.length > 0;
            if (useFallback) {
              return (
                <>
                  <div className="border-b border-amber-200 bg-amber-50 px-4 py-1.5 text-[11px] text-amber-900">
                    Layout esperado não casou com os headers do backend ({mappedCount}/{slots.length}).
                    Mostrando as {columns.length} colunas reais detectadas em /sheets.
                  </div>
                  <div className="w-full overflow-x-auto">
                    <table className="bv-table w-full min-w-[960px]">
                      <thead>
                        <tr>
                          {columns.map((c) => (
                            <th key={c.key} data-align={c.align ?? "left"} className="whitespace-nowrap">
                              {c.label ?? c.key}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {filteredRows.length === 0 ? (
                          <tr>
                            <td colSpan={columns.length} className="px-5 py-12 text-center text-xs text-muted-foreground">
                              Nenhuma linha retornada pelo backend.
                            </td>
                          </tr>
                        ) : (
                          filteredRows.map((r, i) => {
                            const kind = inferRowKind(r, columns, columns[0] ?? null);
                            if (kind === "section") {
                              const lbl = plainText(r[(columns[0] ?? { key: "" }).key]);
                              return (
                                <tr key={i} className="is-section">
                                  <td colSpan={columns.length} className="is-section">{lbl || "—"}</td>
                                </tr>
                              );
                            }
                            const trClass = cn(
                              (kind === "total" || kind === "subtotal") && "is-total",
                              kind === "divergent" && "is-divergence",
                            );
                            return (
                              <tr key={i} className={trClass}>
                                {columns.map((c, j) => {
                                  const { text, tooltip, isFormula, isAltered, isNumeric } = cellDisplay(r[c.key]);
                                  const isNum = c.align === "right" || isNumeric;
                                  const isFirst = j === 0;
                                  return (
                                    <td key={c.key} data-align={c.align} className={cn(isNum && "num", isAltered && "bg-amber-50/40")} title={tooltip}>
                                      <span className={cn("inline-flex items-center gap-1", isNum ? "justify-end" : "justify-start")}>
                                        <span className={cn(isNum ? "font-mono tabular-nums text-[11.5px]" : "text-[12px]", (kind === "total" || kind === "subtotal" || isFirst) && "font-semibold")}>
                                          {text}
                                        </span>
                                        <AltCalcBadge alt={isAltered} calc={isFormula} />
                                      </span>
                                    </td>
                                  );
                                })}
                              </tr>
                            );
                          })
                        )}
                      </tbody>
                    </table>
                  </div>
                </>
              );
            }
            return (
              <>
                {unmappedCount > 0 && (
                  <div className="border-b border-amber-200 bg-amber-50 px-4 py-1.5 text-[11px] text-amber-900">
                    {unmappedCount} de {slots.length} colunas esperadas não vieram com esse nome no backend.
                    Mostrando "—" nelas. Headers detectados: {columns.map((c) => c.label).join(" · ")}
                  </div>
                )}
                <div className="w-full overflow-x-auto">
                  <table className="bv-table w-full min-w-[960px]">
                    <thead>
                      <tr>
                        {slots.map((s, i) => (
                          <th key={i} data-align={s.align ?? "left"} className={cn("whitespace-nowrap", s.width)}>
                            <span className={cn("inline-flex items-center gap-1", !slotColumns[i] && "italic text-muted-foreground")}>
                              {s.label}
                              {searchableIdx.includes(i) && <ChevronDown className="h-3 w-3 opacity-50" />}
                            </span>
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {filteredRows.length === 0 ? (
                        <tr>
                          <td colSpan={slots.length} className="px-5 py-12 text-center text-xs text-muted-foreground">
                            Nenhuma linha após filtro.
                          </td>
                        </tr>
                      ) : (
                        filteredRows.map((r, i) => {
                          const kind = inferRowKind(r, columns, labelCol);
                          if (kind === "section") {
                            const lbl = labelCol ? plainText(r[labelCol.key]) : "";
                            return (
                              <tr key={i} className="is-section">
                                <td colSpan={slots.length} className="is-section">{lbl || "—"}</td>
                              </tr>
                            );
                          }
                          const trClass = cn(
                            (kind === "total" || kind === "subtotal") && "is-total",
                            kind === "divergent" && "is-divergence",
                          );
                          return (
                            <tr key={i} className={trClass}>
                              {slots.map((s, j) => {
                                const col = slotColumns[j];
                                const raw = col ? r[col.key] : null;
                                const { text, tooltip, isFormula, isAltered, isNumeric, value } = cellDisplay(raw);
                                const isNum = s.align === "right" || isNumeric || s.mono;
                                if (s.kind === "check") {
                                  // Renderização "OK/NOK" baseada no valor real.
                                  // truthy diferente de zero → ✓; zero/igual → ✓ (match); falsy/string vazia → "—"
                                  let mark: string = "—";
                                  let tone: "ok" | "bad" | "muted" = "muted";
                                  if (raw != null) {
                                    if (typeof value === "boolean") { mark = value ? "✓" : "✗"; tone = value ? "ok" : "bad"; }
                                    else if (typeof value === "number") { mark = Math.abs(value) < 0.005 ? "✓" : "✗"; tone = Math.abs(value) < 0.005 ? "ok" : "bad"; }
                                    else if (typeof text === "string" && text !== "—") {
                                      if (/^(ok|true|sim|✓|match)$/i.test(text.trim())) { mark = "✓"; tone = "ok"; }
                                      else if (/^(nok|false|n[ãa]o|✗|x|diverg)/i.test(text.trim())) { mark = "✗"; tone = "bad"; }
                                      else { mark = text; tone = "muted"; }
                                    }
                                  }
                                  return (
                                    <td key={j} data-align="center" title={tooltip} className={cn(isAltered && "bg-amber-50/40")}>
                                      <span className={cn(
                                        "inline-flex h-5 min-w-5 items-center justify-center rounded-full px-1 text-[11px] font-bold",
                                        tone === "ok" && "bg-emerald-100 text-emerald-700",
                                        tone === "bad" && "bg-rose-100 text-rose-700",
                                        tone === "muted" && "text-muted-foreground",
                                      )}>{mark}</span>
                                    </td>
                                  );
                                }
                                if (s.asLabel) {
                                  return (
                                    <td key={j} className={cn("text-foreground", (kind === "total" || kind === "subtotal" || s.bold) && "font-semibold")} title={tooltip}>
                                      {text}
                                    </td>
                                  );
                                }
                                return (
                                  <td key={j} data-align={s.align} className={cn(isNum && "num", isAltered && "bg-amber-50/40")} title={tooltip}>
                                    <span className={cn("inline-flex items-center gap-1", s.align === "right" ? "justify-end" : s.align === "center" ? "justify-center" : "justify-start")}>
                                      <span className={cn(s.mono || isNum ? "font-mono tabular-nums text-[11.5px]" : "text-[12px]", (kind === "total" || kind === "subtotal" || s.bold) && "font-semibold")}>
                                        {text}
                                      </span>
                                      <AltCalcBadge alt={isAltered} calc={isFormula} />
                                    </span>
                                  </td>
                                );
                              })}
                            </tr>
                          );
                        })
                      )}
                    </tbody>
                  </table>
                </div>
              </>
            );
          })()}
        </SectionCard>
      </PageBody>
    </AppShell>
  );
}
