import { createFileRoute } from "@tanstack/react-router";
import { withRealSheet } from "@/components/bv/RealSheetView";
import {
  CalendarDays,
  ChevronRight,
  Eye,
  EyeOff,
  Filter,
  Landmark,
  Search,
  Sigma,
  X,
} from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { PeriodPill } from "@/components/bv/Badges";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { OFD_SHEET, type OfdFormulaKey, type OfdGroup, type OfdLine } from "@/lib/ofd-sheet-data";
import { cn } from "@/lib/utils";
import { useMemo, useState, type ReactNode } from "react";

export const Route = createFileRoute("/sheets/ofd")({
  head: () => ({ meta: [{ title: "OFD — BV Tax Engine" }] }),
  component: withRealSheet("OFD", OFD, { technical: true }),
});

const HEADS: { key: OfdFormulaKey | "status"; label: string; align?: "left" | "center" | "right"; className?: string }[] = [
  { key: "cosif", label: "COSIF", className: "w-[220px]" },
  { key: "desc", label: "Descrição", className: "min-w-[360px]" },
  { key: "check", label: "Check", align: "center", className: "w-[74px]" },
  { key: "si2025", label: "S.I. 2025 (=BAL.?)", align: "right" },
  { key: "saldo2025", label: "Saldo 2025", align: "right" },
  { key: "ajConstBaixa", label: "Aj. Const./Baixa", align: "right" },
  { key: "ajMajCsll", label: "Aj. Maj. CSLL", align: "right" },
  { key: "entradas2026", label: "Entradas 2026", align: "right" },
  { key: "saidas2026", label: "Saídas 2026", align: "right" },
  { key: "saldo2026", label: "Saldo 2026", align: "right" },
  { key: "aliq", label: "Alíq.", align: "center", className: "w-[80px]" },
  { key: "aContabilizar", label: "A contabilizar", align: "right" },
  { key: "obs", label: "Obs.", className: "min-w-[190px]" },
];

type GroupView = OfdGroup & {
  visibleLines: OfdLine[];
  visibleTotals: ReturnType<typeof computeVisibleTotals>;
  rateSections: RateSection[];
};

type RateSection = {
  marker: OfdLine;
  rows: OfdLine[];
};

function OFD() {
  const [q, setQ] = useState("");
  const [checkOnly, setCheckOnly] = useState(false);
  const [modalGroupId, setModalGroupId] = useState<string | null>(null);
  const [showRates, setShowRates] = useState(true);

  const groups = useMemo<GroupView[]>(() => {
    return OFD_SHEET.groups.map((group) => {
      const visibleLines = getVisibleLines(group.lines);
      return {
        ...group,
        visibleLines,
        visibleTotals: computeVisibleTotals(visibleLines),
        rateSections: getRateSections(group.lines),
      };
    });
  }, []);

  const filteredGroups = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return groups.filter((group) => {
      const searchable = [
        group.code,
        group.title,
        group.status,
        group.visibleTotals.irAContabilizar,
        group.visibleTotals.csAContabilizar,
        group.visibleLines.map((line) => `${line.cosif} ${line.desc} ${line.check} ${line.obs}`).join(" "),
        group.rateSections.map((section) => `${section.marker.cosif} ${section.marker.desc} ${section.rows.map((row) => row.desc).join(" ")}`).join(" "),
      ].join(" ").toLowerCase();
      const matchesSearch = !needle || searchable.includes(needle);
      const matchesCheck = !checkOnly || group.visibleLines.some((line) => line.check.toUpperCase() === "NÃO");
      return matchesSearch && matchesCheck;
    });
  }, [checkOnly, groups, q]);

  const modalGroup = groups.find((group) => group.id === modalGroupId) ?? null;
  const totalGeral = OFD_SHEET.totals.find((row) => row.desc === "Total Obrigações Diferidas");
  const totalIr = OFD_SHEET.totals.find((row) => row.desc === "Total Obrigações Diferidas - IR");
  const totalCs = OFD_SHEET.totals.find((row) => row.desc === "Total Obrigações Diferidas - CS");
  const finalCheck = OFD_SHEET.totals.find((row) => row.aContabilizar === "Check");

  return (
    <AppShell>
      <CorporateHeader
        subtitle="Obrigações Fiscais Diferidas — IRPJ e CSLL diferidos passivos"
        back={{ to: "/dashboard", label: "Fechar sheet" }}
      />
      <PageBody>
        <div className="mb-5">
          <SectionCard
            icon={<Landmark className="h-4 w-4" />}
            title={OFD_SHEET.title}
            description={`${OFD_SHEET.subtitle}. A grade principal mostra os grupos consolidados; os percentuais 21% / 20% ficam no detalhe.`}
          >
            <div className="grid gap-3 md:grid-cols-4">
              <TotalTile label="Total OFD" value={totalGeral?.saldo2026 || "0,00"} />
              <TotalTile label="IR a contabilizar" value={totalIr?.aContabilizar || "0,00"} />
              <TotalTile label="CS a contabilizar" value={totalCs?.aContabilizar || "0,00"} />
              <TotalTile label="Check final" value={finalCheck?.obs || "0"} tone={isNegative(finalCheck?.obs) ? "warn" : "ok"} />
            </div>
          </SectionCard>
        </div>

        <section className="overflow-hidden rounded-lg border border-border bg-white shadow-sm">
          <div className="sticky top-0 z-40 border-b border-border bg-white px-4 py-3 shadow-sm">
            <div className="flex flex-wrap items-center gap-2">
              <label className="relative min-w-[260px] flex-1">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <input
                  value={q}
                  onChange={(event) => setQ(event.target.value)}
                  placeholder="Buscar por grupo, COSIF, descrição ou observação"
                  className="h-9 w-full rounded-md border border-border bg-white pl-9 pr-3 text-sm outline-none transition focus:border-primary focus:ring-2 focus:ring-primary/10"
                />
              </label>
              <ToolbarButton active={checkOnly} onClick={() => setCheckOnly(!checkOnly)}>
                <Filter className="h-3.5 w-3.5" />
                CHECK NÃO
              </ToolbarButton>
              <PeriodPill icon={CalendarDays}>{OFD_SHEET.period}</PeriodPill>
            </div>
          </div>

          <div className="max-h-[calc(100vh-355px)] overflow-auto bg-white">
            <table className="w-full min-w-[1120px] border-separate border-spacing-0 text-[12px]">
              <thead className="sticky top-0 z-30 bg-white shadow-md [&_th]:bg-inherit">
                <tr>
                  <Th className="w-[48%]">Grupo</Th>
                  <Th align="right">Saldo 2026</Th>
                  <Th align="right">IR a contabilizar</Th>
                  <Th align="right">CS a contabilizar</Th>
                  <Th align="center">Status</Th>
                  <Th align="right" className="w-24" />
                </tr>
              </thead>
              <tbody>
                {filteredGroups.map((group) => (
                  <IndexRow
                    key={group.id}
                    group={group}
                    onOpen={() => {
                      setModalGroupId(group.id);
                      setShowRates(true);
                    }}
                  />
                ))}
              </tbody>
            </table>
          </div>

          <div className="border-t-[18px] border-[#e8eef6] bg-[#f8fbff] p-6">
            <div className="overflow-hidden rounded-lg border border-blue-100 bg-white p-4">
            <div className="mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-[0.22em] text-primary-deep">
              <Sigma className="h-4 w-4" />
              Fechamento da OFD — linhas 314 a 331
            </div>
            <FechamentoTable rows={OFD_SHEET.totals} />
            </div>
          </div>
        </section>

        {modalGroup && (
          <OfdDetailModal
            group={modalGroup}
            showRates={showRates}
            setShowRates={setShowRates}
            onClose={() => setModalGroupId(null)}
          />
        )}
      </PageBody>
    </AppShell>
  );
}

function IndexRow({ group, onOpen }: { group: GroupView; onOpen: () => void }) {
  return (
    <tr className="group bg-white hover:bg-blue-50/60">
      <td className="border-b border-border px-4 py-3">
        <button type="button" onClick={onOpen} className="inline-flex min-w-0 items-start gap-2 text-left font-semibold text-primary">
          <ChevronRight className="mt-0.5 h-4 w-4 shrink-0" />
          <span className="min-w-0">
            <span className="block text-primary">{group.code}. {group.title}</span>
            <span className="mt-1 block text-[11px] text-slate-500">
              OFD!{group.sourceRow} · {group.visibleLines.length} linhas visíveis · fórmulas preservadas
            </span>
          </span>
        </button>
      </td>
      <td className={valueClass("border-b border-border px-4 py-3 text-right font-mono font-semibold tabular-nums", group.visibleTotals.saldo2026)}>
        {display(group.visibleTotals.saldo2026)}
      </td>
      <td className={valueClass("border-b border-border px-4 py-3 text-right font-mono font-semibold tabular-nums", group.visibleTotals.irAContabilizar)}>
        {display(group.visibleTotals.irAContabilizar)}
      </td>
      <td className={valueClass("border-b border-border px-4 py-3 text-right font-mono font-semibold tabular-nums", group.visibleTotals.csAContabilizar)}>
        {display(group.visibleTotals.csAContabilizar)}
      </td>
      <td className="border-b border-border px-4 py-3 text-center">
        <StatusBadge status={group.status} />
      </td>
      <td className="border-b border-border px-4 py-3 text-right">
        <button
          type="button"
          onClick={onOpen}
          className="rounded-full border border-border px-3 py-1 text-[11px] font-semibold text-primary hover:border-primary/40"
        >
          Ver detalhes
        </button>
      </td>
    </tr>
  );
}

function OfdDetailModal({
  group,
  showRates,
  setShowRates,
  onClose,
}: {
  group: GroupView;
  showRates: boolean;
  setShowRates: (value: boolean) => void;
  onClose: () => void;
}) {
  const hasRates = group.rateSections.length > 0;
  return (
    <div className="fixed inset-0 z-50 bg-slate-950/45 p-4 backdrop-blur-sm">
      <section className="mx-auto flex h-[calc(100vh-32px)] max-w-[1780px] flex-col overflow-hidden rounded-lg border border-border bg-white shadow-2xl">
        <div className="flex items-start gap-4 border-b border-border bg-white px-5 py-4">
          <button
            type="button"
            onClick={onClose}
            className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-border bg-white text-slate-600 hover:border-primary/40 hover:text-primary"
            title="Fechar detalhe"
          >
            <X className="h-4 w-4" />
          </button>
          <div className="min-w-0 flex-1">
            <div className="font-mono text-[10px] font-bold uppercase tracking-[0.22em] text-slate-500">Detalhe OFD!{group.sourceRow}</div>
            <h2 className="mt-1 truncate text-xl font-bold text-slate-950">{group.code} · {group.title}</h2>
            <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-600">
              <StatusBadge status={group.status} />
              <span className="rounded border border-amber-200 bg-amber-50 px-2 py-1 font-semibold text-amber-700">fórmulas preservadas</span>
              <span>{group.visibleLines.length} linhas consolidadas visíveis</span>
              {hasRates && <span>{group.rateSections.length} blocos de percentual preservados</span>}
            </div>
          </div>
          <div className="flex flex-wrap justify-end gap-2">
            <ModalActionButton disabled={!hasRates} onClick={() => hasRates && setShowRates(!showRates)}>
              {showRates ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
              {showRates ? "Ocultar composição" : "Mostrar composição"}
            </ModalActionButton>
          </div>
        </div>

        <div className="min-h-0 flex-1 overflow-hidden bg-white p-4">
          <div className="flex h-full min-h-0 flex-col overflow-hidden rounded-lg border border-blue-100 bg-white">
            <div className="min-h-0 flex-1 overflow-auto">
              <table className="w-full min-w-[1680px] border-separate border-spacing-0 text-[12px]">
                <thead className="sticky top-0 z-20 bg-white shadow-sm [&_th]:bg-inherit">
                  <tr>
                    {HEADS.map((head) => (
                      <Th key={head.key} align={head.align} className={head.className}>
                        {head.label}
                      </Th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {group.visibleLines.map((line) => <OfdTableRow key={`${line.sourceRow}-${line.desc}`} line={line} />)}
                  {showRates && hasRates && (
                    <>
                      <tr>
                        <td colSpan={HEADS.length} className="border-b border-blue-100 bg-[#eef6ff] px-4 py-2">
                          <div className="font-mono text-[10px] font-bold uppercase tracking-[0.22em] text-primary-deep">
                            % Split de alíquota preservado
                          </div>
                        </td>
                      </tr>
                      {group.rateSections.flatMap((section) => [
                        <RateMarkerTableRow key={`${section.marker.sourceRow}-marker`} line={section.marker} />,
                        ...section.rows.map((line) => (
                          <RateTableRow key={`${section.marker.sourceRow}-${line.sourceRow}-${line.desc}`} line={line} />
                        )),
                      ])}
                    </>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <div className="border-t border-border bg-white px-5 py-3 text-[11px] text-slate-600">
          <span className="font-semibold text-slate-700">Motor OFD:</span>{" "}
          {group.engineStatus === "preserved_formula_pending_engine" ? "fórmula preservada, cálculo pendente no motor" : "valor de origem da workbook"}
        </div>
      </section>
    </div>
  );
}

function OfdTableRow({ line }: { line: OfdLine }) {
  const memory = isMemoryLine(line);
  const consolidated = isConsolidatedLine(line);
  const child = !memory && !consolidated;
  const ir = isIrLine(line);
  const cs = isCsLine(line);
  return (
    <tr
      className={cn(
        "bg-white hover:bg-[#f8fbff]",
        memory && "bg-[#f0f4f8] italic text-[#4a5568]",
        consolidated && "font-semibold text-foreground",
        consolidated && ir && "border-l-[3px] border-l-[#3182ce]",
        consolidated && cs && "border-l-[3px] border-l-[#805ad5]",
      )}
    >
      <Td mono value={displayCosif(line)} formula={line.formulas.cosif} muted={memory} />
      <td className="border-b border-border/70 px-3 py-2">
        <div className={cn("flex items-center gap-2", child && "pl-6", memory && "pl-3")}>
          {child && <span className="h-px w-4 bg-border" />}
          <span>{display(line.desc)}</span>
        </div>
      </td>
      <td className="border-b border-border/70 px-3 py-2 text-center">
        {memory ? <span /> : <CheckBadge value={line.check} />}
      </td>
      <Td right value={line.si2025} formula={line.formulas.si2025} />
      <Td right value={line.saldo2025} formula={line.formulas.saldo2025} />
      <Td right value={line.ajConstBaixa} formula={line.formulas.ajConstBaixa} />
      <Td right value={line.ajMajCsll} formula={line.formulas.ajMajCsll} />
      <Td right value={line.entradas2026} formula={line.formulas.entradas2026} />
      <Td right value={line.saidas2026} formula={line.formulas.saidas2026} />
      <Td right strong={consolidated} value={line.saldo2026} formula={line.formulas.saldo2026} />
      <Td center value={memory ? "" : nominalAliq(line)} formula={line.formulas.aliq} />
      <Td right strong={consolidated} value={memory ? "" : line.aContabilizar} formula={line.formulas.aContabilizar} />
      <Td value={memory ? "" : line.obs} formula={line.formulas.obs} />
    </tr>
  );
}

function FechamentoTable({ rows }: { rows: readonly OfdLine[] }) {
  const visibleRows = rows.filter((row) => row.kind === "total" || row.kind === "check");
  const sections = [
    { id: "ir", title: "Total Obrigações Diferidas — IR", rows: visibleRows.filter((row) => row.sourceRow >= 314 && row.sourceRow <= 316) },
    { id: "cs", title: "Total Obrigações Diferidas — CS", rows: visibleRows.filter((row) => row.sourceRow >= 318 && row.sourceRow <= 320) },
    { id: "geral", title: "Total Obrigações Diferidas", rows: visibleRows.filter((row) => row.sourceRow >= 322 && row.sourceRow <= 324) },
    { id: "checks", title: "Conta contábil e check final", rows: visibleRows.filter((row) => row.sourceRow >= 327) },
  ].filter((section) => section.rows.length);

  return (
    <div className="overflow-hidden bg-white">
      <div className="border-b border-blue-100 bg-white px-4 py-3">
        <div className="font-mono text-[10px] font-bold uppercase tracking-[0.22em] text-primary-deep">
          Totais finais, conta contábil e checks preservados da planilha
        </div>
        <div className="mt-1 text-xs text-slate-500">
          Mesmo bloco das linhas 314-331 do Excel: totais IR/CS, Resultado, PL e Check Final = 0.
        </div>
      </div>
      <div className="max-h-[420px] space-y-3 overflow-auto bg-[#f8fbff] p-3">
        {sections.map((section) => (
          <div key={section.id} className="overflow-hidden rounded-md border border-blue-100 bg-white">
            <div className="border-b border-blue-100 bg-[#edf5ff] px-3 py-2 font-mono text-[10px] font-bold uppercase tracking-[0.22em] text-primary-deep">
              {section.title}
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[1180px] border-separate border-spacing-0 text-[12px]">
                <thead className="bg-white">
                  <tr>
                    <Th>Linha</Th>
                    <Th>COSIF / ref.</Th>
                    <Th>Descrição</Th>
                    <Th align="right">S.I. 2025</Th>
                    <Th align="right">Entradas 2026</Th>
                    <Th align="right">Saídas 2026</Th>
                    <Th align="right">Saldo 2026</Th>
                    <Th align="right">A contabilizar</Th>
                    <Th>Obs.</Th>
                  </tr>
                </thead>
                <tbody>
                  {section.rows.map((row, index) => {
                    const checkRow = row.kind === "check";
                    const sectionTotal = index === 0 && !checkRow;
                    return (
                      <tr
                        key={row.sourceRow}
                        className={cn(
                          checkRow ? "bg-slate-50" : "bg-white",
                          sectionTotal && "bg-[#eaf2fb] font-bold text-primary-deep",
                        )}
                      >
                        <td className="border-b border-dashed border-blue-100 px-3 py-2 font-mono text-[11px] text-slate-500">{row.sourceRow}</td>
                        <td className="border-b border-dashed border-blue-100 px-3 py-2 font-mono text-[11px] text-primary-deep">
                          {closingCosif(row)}
                        </td>
                        <td className="border-b border-dashed border-blue-100 px-3 py-2 font-semibold text-slate-800">
                          {closingDescription(row)}
                        </td>
                        <Td right value={row.si2025} formula={row.formulas.si2025} />
                        <Td right value={row.entradas2026} formula={row.formulas.entradas2026} />
                        <Td right value={row.saidas2026} formula={row.formulas.saidas2026} />
                        <Td right strong value={row.saldo2026} formula={row.formulas.saldo2026} />
                        <Td right value={closingAContabilizar(row)} formula={row.formulas.aContabilizar} />
                        <Td value={closingObs(row)} formula={row.formulas.obs} />
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function RateMarkerTableRow({ line }: { line: OfdLine }) {
  return (
    <tr className={cn("font-semibold", rateRowClass(line.cosif))}>
      <td className="border-b border-border/70 px-3 py-2 align-middle">
        <PercentBadge value={line.cosif} large />
      </td>
      <td className="border-b border-border/70 px-3 py-2 italic text-slate-700">{display(line.desc)}</td>
      <td className="border-b border-border/70 px-3 py-2 text-center text-slate-400">-</td>
      <Td right value={line.si2025} formula={line.formulas.si2025} />
      <Td right value={line.saldo2025} formula={line.formulas.saldo2025} />
      <Td right value={line.ajConstBaixa} formula={line.formulas.ajConstBaixa} />
      <Td right value={line.ajMajCsll} formula={line.formulas.ajMajCsll} />
      <Td right value={line.entradas2026} formula={line.formulas.entradas2026} />
      <Td right value={line.saidas2026} formula={line.formulas.saidas2026} />
      <Td right strong value={line.saldo2026} formula={line.formulas.saldo2026} />
      <Td center value={line.cosif} />
      <Td right value={line.aContabilizar} formula={line.formulas.aContabilizar} />
      <Td value={line.obs} formula={line.formulas.obs} />
    </tr>
  );
}

function RateTableRow({ line }: { line: OfdLine }) {
  return (
    <tr className="bg-white hover:bg-[#f8fbff]">
      <Td mono value={displayCosif(line)} formula={line.formulas.cosif} muted={!isRealCosif(line.cosif)} />
      <td className="border-b border-border/70 px-3 py-2">
        <div className="flex items-center gap-2 pl-6 text-slate-700">
          <span className="h-px w-4 bg-border" />
          <span>{display(line.desc)}</span>
        </div>
      </td>
      <td className="border-b border-border/70 px-3 py-2 text-center">
        {line.check ? <CheckBadge value={line.check} /> : <span className="text-slate-400">-</span>}
      </td>
      <Td right value={line.si2025} formula={line.formulas.si2025} />
      <Td right value={line.saldo2025} formula={line.formulas.saldo2025} />
      <Td right value={line.ajConstBaixa} formula={line.formulas.ajConstBaixa} />
      <Td right value={line.ajMajCsll} formula={line.formulas.ajMajCsll} />
      <Td right value={line.entradas2026} formula={line.formulas.entradas2026} />
      <Td right value={line.saidas2026} formula={line.formulas.saidas2026} />
      <Td right value={line.saldo2026} formula={line.formulas.saldo2026} />
      <Td center value={nominalAliq(line)} formula={line.formulas.aliq} />
      <Td right value={line.aContabilizar} formula={line.formulas.aContabilizar} />
      <Td value={line.obs} formula={line.formulas.obs} />
    </tr>
  );
}

function Td({
  value,
  formula,
  right,
  center,
  mono,
  strong,
  muted,
}: {
  value: string;
  formula?: string;
  right?: boolean;
  center?: boolean;
  mono?: boolean;
  strong?: boolean;
  muted?: boolean;
}) {
  return (
    <td
      title={formula ? `Fórmula preservada: ${formula}` : undefined}
      className={cn(
        "border-b border-border/70 px-3 py-2 align-middle",
        right && "text-right",
        center && "text-center",
        mono && "font-mono text-[11px] text-primary-deep",
        strong && "font-semibold",
        muted && "text-muted-foreground",
        isNegative(value) && "text-destructive",
      )}
    >
      <span className={cn(right && "font-mono tabular-nums")}>{display(value)}</span>
    </td>
  );
}

function Th({
  children,
  align = "left",
  className,
}: {
  children: ReactNode;
  align?: "left" | "center" | "right";
  className?: string;
}) {
  return (
    <th
      className={cn(
        "border-b border-border px-3 py-3 text-[10px] font-bold uppercase tracking-[0.22em] text-muted-foreground",
        align === "center" && "text-center",
        align === "right" && "text-right",
        className,
      )}
    >
      {children}
    </th>
  );
}

function ToolbarButton({
  active,
  onClick,
  children,
}: {
  active?: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        "inline-flex h-9 items-center gap-2 rounded-full border px-3 text-xs font-semibold transition",
        active ? "border-primary bg-primary text-primary-foreground" : "border-border bg-white text-foreground hover:border-primary/40 hover:bg-info-soft",
      )}
    >
      {children}
    </button>
  );
}

function ModalActionButton({
  disabled,
  onClick,
  children,
}: {
  disabled?: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={onClick}
      className={cn(
        "inline-flex h-9 items-center gap-2 rounded-full border px-3 text-xs font-semibold transition",
        disabled
          ? "cursor-not-allowed border-border bg-slate-50 text-slate-400"
          : "border-slate-950 bg-white text-slate-950 hover:bg-slate-50",
      )}
    >
      {children}
    </button>
  );
}

function CheckBadge({ value }: { value: string }) {
  if (!value) return <span className="text-muted-foreground">—</span>;
  const ok = value.toUpperCase() === "OK";
  const neutral = value === "-";
  return (
    <span
      className={cn(
        "inline-flex rounded border px-1.5 py-0.5 font-mono text-[10px] font-bold",
        ok && "border-success/40 bg-success-soft text-success",
        neutral && "border-border bg-muted text-muted-foreground",
        !ok && !neutral && "border-destructive/30 bg-destructive-soft text-destructive",
      )}
    >
      {value}
    </span>
  );
}

function StatusBadge({ status }: { status: string }) {
  return (
    <span
      className={cn(
        "inline-flex rounded-md border px-2 py-1 text-[11px] font-semibold",
        status === "OK" && "border-emerald-200 bg-emerald-50 text-emerald-700",
        status === "Atenção" && "border-amber-200 bg-amber-50 text-amber-700",
        status === "Diferença" && "border-rose-200 bg-rose-50 text-rose-700",
        status !== "OK" && status !== "Atenção" && status !== "Diferença" && "border-slate-200 bg-slate-50 text-slate-600",
      )}
    >
      {status}
    </span>
  );
}

function PercentBadge({ value, large }: { value: string; large?: boolean }) {
  const trimmed = value.trim();
  return (
    <span
      className={cn(
        "inline-flex justify-center rounded-sm px-2 font-mono font-bold tracking-normal",
        large ? "min-w-14 text-sm" : "min-w-10 text-[11px]",
        large ? "py-1" : "py-0.5",
        trimmed === "21%" && "bg-rose-50 text-rose-600",
        trimmed === "20%" && "bg-blue-50 text-blue-700",
        trimmed !== "21%" && trimmed !== "20%" && "bg-slate-50 text-slate-600",
      )}
    >
      {trimmed}
    </span>
  );
}

function TotalTile({ label, value, tone }: { label: string; value: string; tone?: "ok" | "warn" }) {
  return (
    <div className="rounded-md border border-border bg-white px-4 py-3">
      <div className="text-[10px] font-bold uppercase tracking-[0.18em] text-muted-foreground">{label}</div>
      <div className={cn("mt-1 font-mono text-lg font-bold text-primary-deep", (tone === "warn" || isNegative(value)) && "text-destructive", tone === "ok" && !isNegative(value) && "text-success")}>
        {display(value)}
      </div>
    </div>
  );
}

function closingCosif(row: OfdLine) {
  if (row.cosif) return row.cosif;
  if (row.sourceRow === 327) return cleanCosifLike(row.aContabilizar);
  return "";
}

function closingDescription(row: OfdLine) {
  if (row.desc) return row.desc;
  if (row.sourceRow === 327) return "Conta contábil OFD";
  if (row.aContabilizar === "Check") return "Check final";
  return row.aContabilizar || "Check";
}

function closingAContabilizar(row: OfdLine) {
  return row.kind === "check" ? "" : row.aContabilizar;
}

function closingObs(row: OfdLine) {
  return formatLooseNumber(row.obs);
}

function display(value: string | undefined) {
  return value && value.trim() ? value : "—";
}

function isNegative(value: string | undefined) {
  return Boolean(value && value.trim().startsWith("("));
}

function valueClass(base: string, value: string | undefined) {
  return cn(base, isNegative(value) && "text-destructive");
}

function rateRowClass(value: string) {
  const trimmed = value.trim();
  if (trimmed === "21%") return "bg-rose-50";
  if (trimmed === "20%") return "bg-blue-50";
  return "bg-slate-50";
}

function cleanCosifLike(value: string | undefined) {
  const digits = (value || "").replace(/\D/g, "");
  if (!digits) return "";
  return digits.endsWith("00") ? digits.slice(0, -2) : digits;
}

function formatLooseNumber(value: string | undefined) {
  const trimmed = value?.trim() || "";
  if (!trimmed) return "";
  if (/^-?0+$/.test(trimmed)) return "0";
  if (/^-?\d+(\.\d+)?$/.test(trimmed)) return formatBrNumber(Number(trimmed));
  return trimmed;
}

const OFD_VISIBLE_ROW_RANGES: Record<string, [number, number][]> = {
  ofd_01: [[8, 14]],
  ofd_02: [
    [27, 97],
    [171, 175],
    [178, 179],
    [182, 194],
  ],
  ofd_03: [[200, 216]],
  ofd_04: [[239, 243]],
  ofd_05: [[255, 259]],
  ofd_06: [[271, 275]],
  ofd_07: [[284, 288]],
  ofd_08: [[300, 304]],
};

function getVisibleLines(lines: readonly OfdLine[]) {
  const groupId = lines[0]?.groupId;
  const ranges = groupId ? OFD_VISIBLE_ROW_RANGES[groupId] : undefined;
  const deduped: OfdLine[] = [];
  const byCosif = new Map<string, number>();

  for (const line of lines) {
    if (!shouldDisplayLine(line, ranges)) continue;

    if (!isRealCosif(line.cosif)) {
      deduped.push(line);
      continue;
    }

    const existingIndex = byCosif.get(line.cosif);
    if (existingIndex === undefined) {
      byCosif.set(line.cosif, deduped.length);
      deduped.push(line);
      continue;
    }

    const existing = deduped[existingIndex];
    if (lineRank(line) > lineRank(existing)) deduped[existingIndex] = line;
  }

  return deduped;
}

function getRateSections(lines: readonly OfdLine[]) {
  const sections: RateSection[] = [];
  let current: RateSection | null = null;

  for (const line of lines) {
    if (isRateMarker(line.cosif)) {
      if (current && current.rows.length) sections.push(current);
      current = { marker: line, rows: [] };
      continue;
    }

    if (!current) continue;
    if (!line.desc.trim() && !line.obs.trim()) continue;
    current.rows.push(line);
  }

  if (current && current.rows.length) sections.push(current);
  return sections.filter((section) => section.rows.some((line) => hasRelevantValue(line) || isRealCosif(line.cosif) || line.obs.trim()));
}

function shouldDisplayLine(line: OfdLine, ranges?: [number, number][]) {
  const cosif = line.cosif.trim();
  const hasText = line.desc.trim() || line.obs.trim();
  if (!hasText) return false;
  if (isRateMarker(cosif)) return false;
  if (ranges) return ranges.some(([start, end]) => line.sourceRow >= start && line.sourceRow <= end);
  if (/base ct realiz/i.test(`${line.desc} ${line.obs} ${line.aContabilizar}`)) return false;
  return !cosif || isRealCosif(cosif);
}

function isRateMarker(value: string) {
  return /^\d+(,\d+)?%$/.test(value.trim());
}

function isRealCosif(cosif: string) {
  return /^\d{13,}$/.test(cosif.trim());
}

function isMemoryLine(line: OfdLine) {
  return !isRealCosif(line.cosif) && !line.check.trim() && !line.obs.trim();
}

function isIrLine(line: OfdLine) {
  const desc = line.desc.toLowerCase();
  return desc.startsWith("ir -") || line.cosif.startsWith("4943099000001") || line.cosif.startsWith("494309982") || line.cosif.startsWith("894102");
}

function isCsLine(line: OfdLine) {
  const desc = line.desc.toLowerCase();
  return desc.startsWith("cs -") || line.cosif.startsWith("4943099000002") || line.cosif.startsWith("494309983") || line.cosif.startsWith("894202");
}

function isConsolidatedLine(line: OfdLine) {
  return line.cosif.startsWith("49430990") || (isRealCosif(line.cosif) && (isIrLine(line) || isCsLine(line)) && line.check.toUpperCase() === "OK");
}

function displayCosif(line: OfdLine) {
  return isRealCosif(line.cosif) ? line.cosif : "";
}

function lineRank(line: OfdLine) {
  let rank = 0;
  if (line.check.toUpperCase() === "OK") rank += 10;
  if (line.obs === "Saldo Contábil (OFD)") rank += 5;
  if (hasRelevantValue(line)) rank += 2;
  return rank;
}

function hasRelevantValue(line: OfdLine) {
  return [line.entradas2026, line.saidas2026, line.saldo2026, line.aContabilizar].some((value) => parseBrNumber(value) !== 0);
}

function nominalAliq(line: OfdLine) {
  const desc = line.desc.toLowerCase();
  const group = line.groupTitle.toLowerCase();
  const isDerivative = group.includes("derivativos");
  const cs = isCsLine(line);
  const ir = isIrLine(line);

  if (isDerivative && line.aliq && line.aliq !== "0%") return normalizePercent(line.aliq);
  if (ir) return "25,00%";
  if (cs) return "20,00%";
  if (line.aliq === "0%" && !hasRelevantValue(line)) return "";
  return line.aliq;
}

function normalizePercent(value: string) {
  if (!value) return value;
  if (value.includes(",")) return value;
  const numeric = Number(value.replace("%", ""));
  if (Number.isNaN(numeric)) return value;
  return `${numeric.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}%`;
}

function computeVisibleTotals(lines: readonly OfdLine[]) {
  const consolidated = lines.filter((line) => line.kind === "consolidated" && line.obs === "Saldo Contábil (OFD)");
  const ir = consolidated.find((line) => isIrLine(line));
  const cs = consolidated.find((line) => isCsLine(line));
  const saldo = consolidated.reduce((sum, line) => sum + parseBrNumber(line.saldo2026), 0);
  const aContabilizar = consolidated.reduce((sum, line) => sum + parseBrNumber(line.aContabilizar), 0);

  return {
    irAContabilizar: ir?.aContabilizar || "0,00",
    csAContabilizar: cs?.aContabilizar || "0,00",
    saldo2026: formatBrNumber(saldo),
    aContabilizar: formatBrNumber(aContabilizar),
  };
}

function parseBrNumber(value: string | undefined) {
  if (!value) return 0;
  const trimmed = value.trim();
  if (!trimmed || trimmed === "—" || /[A-Za-z]/.test(trimmed)) return 0;
  const negative = trimmed.startsWith("(") && trimmed.endsWith(")");
  const normalized = trimmed.replace(/[()]/g, "").replace(/\./g, "").replace(",", ".");
  const parsed = Number(normalized);
  if (Number.isNaN(parsed)) return 0;
  return negative ? -parsed : parsed;
}

function formatBrNumber(value: number) {
  const rounded = Math.round((Math.abs(value) + Number.EPSILON) * 100) / 100;
  const text = rounded.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  if (rounded === 0) return "0,00";
  return value < 0 ? `(${text})` : text;
}
