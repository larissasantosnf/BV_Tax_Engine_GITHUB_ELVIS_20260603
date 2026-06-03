// LAIR — casca visual fiel à planilha Dani, alimentada por /sheets/LAIR.
// Não calcula nada: apenas reposiciona células reais do backend em colunas
// operacionais conhecidas da aba LAIR.

import { useMemo } from "react";
import {
  Calculator,
  Diamond,
  Equal,
  FileText,
  TrendingDown,
  TrendingUp,
  type LucideIcon,
} from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { AltCalcBadge } from "@/components/bv/Badges";
import { usePeriod } from "@/lib/period-context";
import { cellDisplay, normalizeSheet, plainText } from "@/lib/sheet-shape";
import type { SheetColumn, SheetPayload } from "@/lib/flask-api";
import { cn } from "@/lib/utils";

type LairRow = {
  label: unknown;
  cosif?: unknown;
  sem1?: unknown;
  sem2?: unknown;
  acumulado?: unknown;
  anterior?: unknown;
  variacao?: unknown;
  total?: boolean;
  apuracao?: boolean;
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

function colByLabel(columns: SheetColumn[], label: string) {
  const target = norm(label);
  return columns.find((c) => norm(String(c.label ?? c.key)) === target) ?? null;
}

function iconFor(label: string): LucideIcon | null {
  const l = norm(label);
  if (/lucro liquido antes/.test(l)) return Diamond;
  if (/despesa.*(irpj|csll)/.test(l)) return FileText;
  if (/^lucro liquido/.test(l)) return Equal;
  if (/receita/.test(l)) return TrendingUp;
  if (/despesa/.test(l)) return TrendingDown;
  return null;
}

function isUseful(v: unknown) {
  const t = plainText(v);
  return !!t && t !== "—" && t !== "-";
}

function findText(row: Record<string, unknown>, pattern: RegExp) {
  for (const value of Object.values(row)) {
    const text = plainText(value);
    if (pattern.test(text)) return value;
  }
  return null;
}

function isTitleLike(text: string) {
  const t = norm(text);
  return (
    !t ||
    t === "-" ||
    t === "apuracao do resultado" ||
    t.includes("banco votorantim") ||
    t.includes("antes do irpj")
  );
}

function buildRows(payload: SheetPayload) {
  const { columns, rows } = normalizeSheet(payload);

  const labelCol =
    findCol(columns, [/apuracao do resultado/, /apuração do resultado/, /descri/, /natureza/]) ??
    columns[0] ??
    null;
  const cosifCol = findCol(columns, [/cosif/]) ?? colByLabel(columns, "Col 2");
  const apuracaoLabelCol = colByLabel(columns, "Col 3");
  const sem1Col =
    findCol(columns, [/1.*sem/]) ??
    colByLabel(columns, "Col 4");
  const sem2Col =
    findCol(columns, [/2.*sem/]) ??
    colByLabel(columns, "Col 5");
  const acumuladoCol = findCol(columns, [/v\.?\s*atual/, /acum.*atual/, /^atual$/]);
  const anteriorCol = findCol(columns, [/v\.?\s*anterior/, /acum.*anterior/, /^anterior$/]);
  const variacaoCol = findCol(columns, [/atual.*anterior/, /variacao/, /variação/, /diferen/, /^delta$/]);

  const apuracoes: LairRow[] = [];
  const resultado: LairRow[] = [];

  for (const r of rows) {
    const mainLabel = labelCol ? plainText(r[labelCol.key]) : "";
    const totalLabel = findText(r, /lucro l[ií]quido antes do irpj\s*\/\s*csll/i);
    const apLabel = apuracaoLabelCol ? plainText(r[apuracaoLabelCol.key]) : "";
    const sem1Text = sem1Col ? plainText(r[sem1Col.key]) : "";
    const sem2Text = sem2Col ? plainText(r[sem2Col.key]) : "";

    // Linhas-subheader ("1º Semestre", "2º Semestre", "Acumulado 2026")
    // fazem parte do layout da planilha, mas não são linhas de dado.
    if (/semestre|acumulado/i.test(`${mainLabel} ${apLabel} ${sem1Text} ${sem2Text}`) && !/apura|receita|despesa|lucro/i.test(`${mainLabel} ${apLabel}`)) {
      continue;
    }

    if (/^apura[çc][ãa]o\s*-/i.test(apLabel)) {
      apuracoes.push({
        label: r[apuracaoLabelCol!.key],
        sem1: sem1Col ? r[sem1Col.key] : undefined,
        sem2: sem2Col ? r[sem2Col.key] : undefined,
        acumulado: acumuladoCol ? r[acumuladoCol.key] : undefined,
        anterior: anteriorCol ? r[anteriorCol.key] : undefined,
        variacao: variacaoCol ? r[variacaoCol.key] : undefined,
        apuracao: true,
      });
      continue;
    }

    if (labelCol && (!isTitleLike(mainLabel) || totalLabel)) {
      const hasValue = [cosifCol, sem1Col, sem2Col, acumuladoCol, anteriorCol, variacaoCol]
        .some((c) => c && isUseful(r[c.key]));
      if (!hasValue && !/receita|despesa|lucro/i.test(mainLabel) && !totalLabel) continue;
      resultado.push({
        label: totalLabel ?? r[labelCol.key],
        cosif: cosifCol ? r[cosifCol.key] : undefined,
        sem1: sem1Col ? r[sem1Col.key] : undefined,
        sem2: sem2Col ? r[sem2Col.key] : undefined,
        acumulado: acumuladoCol ? r[acumuladoCol.key] : undefined,
        anterior: anteriorCol ? r[anteriorCol.key] : undefined,
        variacao: variacaoCol ? r[variacaoCol.key] : undefined,
        total: !!totalLabel || /lucro l[ií]quido antes/i.test(mainLabel),
      });
    }
  }

  return { apuracoes, resultado };
}

export function LairRealView({ payload }: { payload: SheetPayload }) {
  const period = usePeriod();
  const { apuracoes, resultado } = useMemo(() => buildRows(payload), [payload]);

  return (
    <AppShell>
      <CorporateHeader
        subtitle="Apuração do Resultado antes do IRPJ e CSLL (LAIR)"
        fechamento={period.fechamento}
        back={{ to: "/dashboard", label: "Fechar sheet" }}
      />
      <PageBody>
        <SectionCard
          icon={<Calculator className="h-4 w-4" />}
          title="APURAÇÃO DO RESULTADO"
          description="Estrutura preservada da sheet — colunas v.Atual, v.Anterior e variação. Dados reais de /sheets/LAIR."
          actions={<LegendBadges />}
          noPadding
        >
          <div className="overflow-x-auto overflow-y-visible">
            <table className="min-w-[1480px] w-full border-collapse text-[12px]" style={{ tableLayout: "fixed" }}>
              <colgroup>
                <col style={{ width: "44px" }} />
                <col style={{ width: "315px" }} />
                <col style={{ width: "150px" }} />
                <col style={{ width: "185px" }} />
                <col style={{ width: "125px" }} />
                <col style={{ width: "205px" }} />
                <col style={{ width: "185px" }} />
                <col style={{ width: "191px" }} />
              </colgroup>
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 font-mono text-[11px] uppercase tracking-[0.18em] text-slate-600">
                  <th className="px-1 py-3" />
                  <th className="px-2 py-3 text-left">Apuração do Resultado</th>
                  <th className="px-2 py-3 text-left">COSIF</th>
                  <th className="px-2 py-3 text-center">1º Sem</th>
                  <th className="px-2 py-3 text-center">2º Sem</th>
                  <th className="px-2 py-3 text-center">Acumulado</th>
                  <th className="px-2 py-3 text-center">Anterior</th>
                  <th className="px-2 py-3 text-center">Variação</th>
                </tr>
              </thead>
              <tbody>
                {apuracoes.length > 0 && <SectionRow label="APURAÇÕES (PIS / COFINS)" />}
                {apuracoes.map((r, i) => <DataRow key={`a-${i}`} row={r} />)}
                <SectionRow label="APURAÇÃO DO RESULTADO" />
                {resultado.map((r, i) => <DataRow key={`r-${i}`} row={r} />)}
              </tbody>
            </table>
          </div>
        </SectionCard>
      </PageBody>
    </AppShell>
  );
}

function SectionRow({ label }: { label: string }) {
  return (
    <tr>
      <td colSpan={8} className="bg-info-soft/70 px-4 py-3 font-mono text-[12px] font-semibold uppercase tracking-[0.22em] text-primary-deep">
        {label}
      </td>
    </tr>
  );
}

function DataRow({ row }: { row: LairRow }) {
  const label = cellDisplay(row.label);
  const labelText = cleanLairLabel(label.text);
  const Icon = row.total ? Diamond : iconFor(labelText);
  return (
    <tr
      className={cn(
        "border-b border-slate-100",
        row.apuracao && "bg-rose-50/65 text-rose-800",
        row.total && "border-b-0 border-t border-black bg-blue-50/80 font-semibold",
      )}
    >
      <td className="px-2 py-3 text-center align-middle">
        {Icon && (
          <span className={cn("inline-flex h-5 w-5 items-center justify-center rounded-full", row.total ? "bg-primary text-white" : "bg-slate-100 text-slate-500")}>
            <Icon className="h-3 w-3" />
          </span>
        )}
      </td>
      <td className={cn("px-2 py-3 font-medium", row.apuracao && "pl-10 text-rose-700", row.total && "font-bold text-primary-deep")} title={label.tooltip ?? labelText}>
        <span className={cn("block whitespace-nowrap", row.apuracao && "text-rose-700")}>
          {labelText}
        </span>
      </td>
      <td className="px-2 py-3 font-mono text-[12px] tabular-nums text-slate-500">
        <Cell value={row.cosif} variant="code" />
      </td>
      <td className="px-2 py-3 text-center"><Cell value={row.sem1} numeric /></td>
      <td className="px-2 py-3 text-center"><Cell value={row.sem2} numeric /></td>
      <td className="px-2 py-3 text-center"><Cell value={row.acumulado} numeric /></td>
      <td className="px-2 py-3 text-center"><Cell value={row.anterior} numeric /></td>
      <td className="px-2 py-3 text-center"><Cell value={row.variacao} numeric /></td>
    </tr>
  );
}

function Cell({ value, numeric, variant }: { value: unknown; numeric?: boolean; variant?: "code" }) {
  const d = cellDisplay(value);
  const rawText = value == null ? "—" : plainText(value);
  const text = variant === "code"
    ? compactCode(rawText && rawText !== "—" ? rawText : d.text)
    : d.text;
  return (
    <span className={cn("inline-flex w-full max-w-full items-baseline gap-0.5 align-baseline", numeric && "justify-center")}>
      <span className={cn("min-w-0", numeric && "whitespace-nowrap font-mono text-[12px] tabular-nums text-slate-900", variant === "code" && "truncate text-slate-500")} title={d.tooltip ?? d.text}>
        {text}
      </span>
      <span className="shrink-0 scale-75 origin-left">
        <AltCalcBadge alt={d.isAltered} calc={d.isFormula} />
      </span>
    </span>
  );
}

function compactCode(text: string) {
  const clean = text.replace(/\.00$/, "");
  if (clean.length <= 20) return clean;
  if (/^\d+$/.test(clean)) return clean.slice(0, 18);
  return clean.slice(0, 20);
}

function cleanLairLabel(text: string) {
  return text
    .replace(/\.{2,}/g, "")
    .replace(/\s{2,}/g, " ")
    .trim();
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
