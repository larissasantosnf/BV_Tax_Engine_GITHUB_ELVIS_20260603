// LEAD — casca visual da planilha Dani, alimentada por /sheets/LEAD.
// Não calcula diferença/check no frontend; só reposiciona células reais.

import { useMemo, useState } from "react";
import { Check, ListChecks, Minus, Search, X } from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { AltCalcBadge } from "@/components/bv/Badges";
import { usePeriod } from "@/lib/period-context";
import { cellDisplay, normalizeSheet, plainText, rowKind } from "@/lib/sheet-shape";
import type { SheetColumn, SheetPayload } from "@/lib/flask-api";
import { cn } from "@/lib/utils";

type LeadRow =
  | { kind: "section"; label: string }
  | {
      kind: "row";
      conta?: unknown;
      descricao?: unknown;
      balancete?: unknown;
      apurado?: unknown;
      diferenca?: unknown;
      check?: unknown;
      emphasis?: boolean;
      titleRow?: boolean;
    };

type LeadModel = {
  rows: LeadRow[];
  headers: {
    conta: string;
    descricao: string;
    balancete: string;
    apurado: string;
    diferenca: string;
    check: string;
  };
};

function norm(s: string) {
  return s
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

function findCol(columns: SheetColumn[], patterns: RegExp[]) {
  return columns.find((c) => patterns.some((p) => p.test(norm(String(c.label ?? c.key))))) ?? null;
}

function findText(row: Record<string, unknown>, pattern: RegExp) {
  for (const value of Object.values(row)) {
    const text = plainText(value);
    if (pattern.test(text)) return value;
  }
  return null;
}

function hasUseful(v: unknown) {
  const text = plainText(v);
  return !!text && text !== "—" && text !== "-";
}

function isCodeLike(text: string) {
  return /^\d[\d.\s-]{8,}$/.test(text);
}

function isUpperTitle(text: string) {
  const t = text.trim();
  if (t.length < 4) return false;
  if (!/[A-Za-zÀ-Ý]/.test(t)) return false;
  return t === t.toUpperCase();
}

function headerLabel(col: SheetColumn | null, fallback: string) {
  const label = String(col?.label ?? "").trim();
  if (!label || /^c?\d+$/i.test(label) || /^col\s*\d+$/i.test(label)) return fallback;
  return label;
}

function buildLeadModel(payload: SheetPayload): LeadModel {
  const { columns, rows } = normalizeSheet(payload);
  const contaCol = findCol(columns, [/^conta$/, /codigo/, /c[oó]digo/, /n[ºo]?\s*conta/]) ?? columns[0] ?? null;
  const descCol = findCol(columns, [/descri/, /natureza/, /nome/]) ?? columns[1] ?? null;
  const balCol = findCol(columns, [/saldo.*balancete/, /balancete/]);
  const apuradoCol = findCol(columns, [/apurado/, /apura/]);
  const diffCol = findCol(columns, [/diferen/, /delta/, /varia/]);
  const checkCol = findCol(columns, [/^check$/, /status/, /ok\?/]);

  const out: LeadRow[] = [];
  let dataCount = 0;

  for (const row of rows) {
    const section = rowKind(row) === "section" ? findText(row, /ativo|passivo|resultado|patrim|compensa/i) : null;
    if (section) {
      out.push({ kind: "section", label: plainText(section) });
      continue;
    }

    const conta = contaCol ? row[contaCol.key] : undefined;
    const descricao = descCol ? row[descCol.key] : undefined;
    const values = [conta, descricao, balCol && row[balCol.key], apuradoCol && row[apuradoCol.key], diffCol && row[diffCol.key]];
    if (!values.some(hasUseful)) continue;

    const contaText = plainText(conta);
    const descText = plainText(descricao);
    const balText = balCol ? plainText(row[balCol.key]) : "";
    const apText = apuradoCol ? plainText(row[apuradoCol.key]) : "";
    const diffText = diffCol ? plainText(row[diffCol.key]) : "";
    const isHeaderNoise = /conta|descri|saldo|apurado|diferen|check/i.test(`${contaText} ${descText}`) && !/\d{4,}/.test(contaText);
    if (isHeaderNoise) continue;

    const hasNumbers = [balText, apText, diffText].some((t) => hasUseful(t));
    const sectionOnlyText = !isCodeLike(contaText) && isUpperTitle(contaText) && !hasNumbers && (!hasUseful(descText) || descText === "—" || descText === "-");
    if (sectionOnlyText) {
      out.push({ kind: "section", label: contaText });
      continue;
    }

    const titleRow =
      isUpperTitle(descText) ||
      /^total\b/i.test(descText) ||
      /cr[eé]ditos tribut[aá]rios/i.test(descText) ||
      (!isCodeLike(contaText) && isUpperTitle(contaText));

    out.push({
      kind: "row",
      conta,
      descricao,
      balancete: balCol ? row[balCol.key] : undefined,
      apurado: apuradoCol ? row[apuradoCol.key] : undefined,
      diferenca: diffCol ? row[diffCol.key] : undefined,
      check: checkCol ? row[checkCol.key] : undefined,
      emphasis: dataCount === 0 || /cr[eé]ditos tribut[aá]rios/i.test(descText),
      titleRow,
    });
    dataCount += 1;
  }

  return {
    rows: out,
    headers: {
      conta: headerLabel(contaCol, "Conta"),
      descricao: headerLabel(descCol, "Descrição"),
      balancete: headerLabel(balCol, "Saldo do Balancete"),
      apurado: headerLabel(apuradoCol, "Apurado"),
      diferenca: headerLabel(diffCol, "Diferença"),
      check: headerLabel(checkCol, "Check"),
    },
  };
}

export function LeadRealView({ payload }: { payload: SheetPayload }) {
  const period = usePeriod();
  const [q, setQ] = useState("");
  const model = useMemo(() => buildLeadModel(payload), [payload]);
  const rows = model.rows;
  const filtered = useMemo(() => {
    const s = q.trim().toLowerCase();
    if (!s) return rows;
    return rows.filter((row) => row.kind === "section" || Object.values(row).some((value) => plainText(value).toLowerCase().includes(s)));
  }, [q, rows]);

  return (
    <AppShell>
      <CorporateHeader
        subtitle="Validação das contas de impostos × Apurações (LEAD)"
        fechamento={period.fechamento}
        back={{ to: "/dashboard", label: "Fechar sheet" }}
      />
      <PageBody>
        <SectionCard
          icon={<ListChecks className="h-4 w-4" />}
          title="VALIDAÇÃO DAS CONTAS"
          description="Saldo do balancete vs apurado. Check vem do backend; nada calculado no frontend."
          actions={
            <div className="relative">
              <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <input
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Pesquisar conta ou descrição"
                className="h-9 w-80 rounded-lg border border-slate-200 bg-white pl-9 pr-3 text-[13px] text-slate-900 outline-none transition-colors focus:border-primary placeholder:text-slate-400"
              />
            </div>
          }
          noPadding
        >
          <div className="overflow-x-auto">
            <table className="min-w-[1210px] w-full border-collapse text-[12px]" style={{ tableLayout: "fixed" }}>
              <colgroup>
                <col style={{ width: "230px" }} />
                <col style={{ width: "260px" }} />
                <col style={{ width: "205px" }} />
                <col style={{ width: "190px" }} />
                <col style={{ width: "180px" }} />
                <col style={{ width: "75px" }} />
              </colgroup>
              <thead>
                <tr className="border-b border-slate-300 bg-slate-50 font-mono text-[10.5px] uppercase tracking-[0.18em] text-slate-600">
                  <th className="px-3 py-3 text-left">{model.headers.conta}</th>
                  <th className="px-3 py-3 text-left">{model.headers.descricao}</th>
                  <th className="px-3 py-3 text-center">{model.headers.balancete}</th>
                  <th className="px-3 py-3 text-center">{model.headers.apurado}</th>
                  <th className="px-3 py-3 text-center">{model.headers.diferenca}</th>
                  <th className="px-3 py-3 text-center">{model.headers.check}</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((row, index) =>
                  row.kind === "section" ? (
                    <tr key={`s-${index}`}>
                      <td colSpan={6} className="border-b border-primary bg-slate-100 px-3 py-3 font-mono text-[11px] font-semibold uppercase tracking-[0.22em] text-primary-deep">
                        {row.label || "—"}
                      </td>
                    </tr>
                  ) : (
                    <LeadDataRow key={`r-${index}`} row={row} />
                  ),
                )}
              </tbody>
            </table>
          </div>
        </SectionCard>
      </PageBody>
    </AppShell>
  );
}

function LeadDataRow({ row }: { row: Extract<LeadRow, { kind: "row" }> }) {
  return (
    <tr
      className={cn(
        "border-b border-slate-100",
        row.titleRow && "bg-blue-50/90 font-bold",
        row.emphasis && "bg-blue-50/90 font-bold",
      )}
    >
      <td className={cn("px-3 py-3 font-mono text-[11.5px] tabular-nums", row.titleRow ? "text-slate-950" : "text-slate-700")}>
        <TextCell value={row.conta} code />
      </td>
      <td className={cn("px-3 py-3 text-slate-950", row.titleRow ? "font-bold" : "font-medium")}>
        <TextCell value={row.descricao} />
      </td>
      <td className="px-3 py-3 text-center">
        <ValueCell value={row.balancete} />
      </td>
      <td className="px-3 py-3 text-center">
        <ValueCell value={row.apurado} />
      </td>
      <td className={cn("px-3 py-3 text-center", isNok(row.check) && "font-semibold")}>
        <ValueCell value={row.diferenca} />
      </td>
      <td className="px-3 py-3 text-center">
        <CheckCell value={row.check} fallback={row.diferenca} />
      </td>
    </tr>
  );
}

function TextCell({ value, code }: { value: unknown; code?: boolean }) {
  const d = cellDisplay(value);
  return (
    <span className={cn("block whitespace-nowrap", code && "font-mono tabular-nums text-slate-600")} title={d.tooltip ?? d.text}>
      {d.text}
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

function CheckCell({ value, fallback }: { value: unknown; fallback?: unknown }) {
  const status = checkStatus(value) === "neutral" ? checkStatusFromDifference(fallback) : checkStatus(value);
  const d = cellDisplay(value);
  if (status === "ok") {
    return (
      <span title={d.tooltip ?? d.text} className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-emerald-100 text-emerald-700 ring-1 ring-emerald-300">
        <Check className="h-3.5 w-3.5" strokeWidth={2.5} />
      </span>
    );
  }
  if (status === "nok") {
    return (
      <span title={d.tooltip ?? d.text} className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-rose-100 text-rose-700 ring-1 ring-rose-300">
        <X className="h-3.5 w-3.5" strokeWidth={2.5} />
      </span>
    );
  }
  return <Minus className="inline h-3.5 w-3.5 text-slate-300" />;
}

function checkStatus(value: unknown): "ok" | "nok" | "neutral" {
  if (value == null) return "neutral";
  const d = cellDisplay(value);
  if (typeof d.value === "boolean") return d.value ? "ok" : "nok";
  if (typeof d.value === "number") return Math.abs(d.value) < 0.005 ? "ok" : "nok";
  const t = d.text.trim().toLowerCase();
  if (!t || t === "—" || t === "-") return "neutral";
  const numeric = parseLocaleNumber(t);
  if (Number.isFinite(numeric)) return Math.abs(numeric) < 0.005 ? "ok" : "nok";
  if (/^(ok|true|sim|✓|✔|match|conforme)$/.test(t)) return "ok";
  if (/^(nok|false|n[ãa]o|nao|✗|✘|x|diverg|fail|erro)$/.test(t)) return "nok";
  return "neutral";
}

function checkStatusFromDifference(value: unknown): "ok" | "nok" | "neutral" {
  if (value == null) return "neutral";
  const d = cellDisplay(value);
  if (typeof d.value === "number") return Math.abs(d.value) < 0.005 ? "ok" : "nok";
  const t = d.text.trim();
  if (!t) return "neutral";
  if (t === "—" || t === "-") return "ok";
  const numeric = parseLocaleNumber(t);
  if (!Number.isFinite(numeric)) return "neutral";
  return Math.abs(numeric) < 0.005 ? "ok" : "nok";
}

function parseLocaleNumber(text: string) {
  const trimmed = text.trim();
  if (!trimmed) return Number.NaN;
  const negative = /^\(.*\)$/.test(trimmed) || /^-/.test(trimmed);
  const clean = trimmed
    .replace(/[()]/g, "")
    .replace(/[^\d,.-]/g, "")
    .replace(/^-/, "");
  if (!/\d/.test(clean)) return Number.NaN;
  const normalized = clean.includes(",")
    ? clean.replace(/\./g, "").replace(",", ".")
    : clean;
  const n = Number(normalized);
  return negative ? -Math.abs(n) : n;
}

function isNok(value: unknown) {
  return checkStatus(value) === "nok";
}
