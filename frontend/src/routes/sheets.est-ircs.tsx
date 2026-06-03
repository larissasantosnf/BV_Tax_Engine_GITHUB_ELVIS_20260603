import { createFileRoute } from "@tanstack/react-router";
import { withRealSheet } from "@/components/bv/RealSheetView";
import {
  Banknote,
  CalendarDays,
  ChevronDown,
  ChevronRight,
  Columns3,
  Database,
  Eye,
  EyeOff,
  Filter,
  Grid2X2,
  Maximize2,
  MinusCircle,
  ReceiptText,
  Rows3,
  Search,
  Sigma,
  Table2,
  WalletCards,
  X,
  type LucideIcon,
} from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { AltCalcBadge } from "@/components/bv/Badges";
import {
  EST_IRCS_SHEET,
  type EstIrcsColumn,
  type EstIrcsRow,
  type EstIrcsTotal,
} from "@/lib/est-ircs-sheet-data";
import { cn } from "@/lib/utils";
import { useMemo, useState, type ReactNode } from "react";

export const Route = createFileRoute("/sheets/est-ircs")({
  head: () => ({ meta: [{ title: "EST-IRCS — BV Tax Engine" }] }),
  component: withRealSheet("EST-IRCS", EST, { technical: true }),
});

const DASH = "—";

const SUMMARY_ORDER: Array<{ key: keyof typeof EST_IRCS_SHEET.totals; label: string; Icon: LucideIcon }> = [
  { key: "totalReceitas", label: "Total das Receitas", Icon: WalletCards },
  { key: "totalExclusoes", label: "Total das Exclusões", Icon: MinusCircle },
  { key: "totalDeducoes", label: "Total das Deduções", Icon: ReceiptText },
  { key: "baseReceitaAtividade", label: "Base Receita Atividade", Icon: Table2 },
  { key: "baseTotalIrpj", label: "Base Total IRPJ", Icon: Sigma },
  { key: "totalRecolherIrpj", label: "A Recolher IRPJ", Icon: Banknote },
  { key: "baseTotalCsll", label: "Base Total CSLL", Icon: Database },
  { key: "totalRecolherCsll", label: "A Recolher CSLL", Icon: Banknote },
];

const TABLE_BLOCKS = [
  { id: "receitas", title: "RECEITAS OPERACIONAIS / RECEITAS NÃO OPERACIONAIS", start: 7, end: 32 },
  { id: "exclusoes", title: "EXCLUSÕES DA BASE DE CÁLCULO", start: 34, end: 82 },
  { id: "deducoes", title: "DEDUÇÕES (SOMENTE AS DESPESAS DEDUTÍVEIS)", start: 85, end: 153 },
  { id: "outras-exclusoes", title: "OUTRAS EXCLUSÕES (sem cosif específico)", start: 156, end: 228 },
  { id: "outras-adicoes", title: "OUTRAS ADIÇÕES / (EXCLUSÕES) (sem cosif específico)", start: 231, end: 268 },
  { id: "base-atividade", title: "BASE DE CÁLCULO - RECEITA DA ATIVIDADE", start: 271, end: 271 },
  { id: "irpj-base", title: "IRPJ - BASE PRESUMIDA E OUTRAS RECEITAS OPERACIONAIS", start: 273, end: 306 },
  { id: "irpj-apuracao", title: "IRPJ - APURAÇÃO", start: 308, end: 321 },
  { id: "csll-base", title: "CSLL - BASE PRESUMIDA E ACRÉSCIMOS", start: 325, end: 357 },
  { id: "csll-apuracao", title: "CSLL - APURAÇÃO", start: 359, end: 362 },
] as const;

type EstIrcsAuxRow = {
  sourceRow: number;
  marker?: string;
  value?: string;
  label?: string;
  note?: string;
  formula?: string;
  emphasis?: "title" | "subtotal" | "highlight" | "final";
};

const AUXILIARY_BLOCKS = [
  {
    id: "conciliacao",
    title: "CONCILIAÇÃO",
    subtitle: "Quadro auxiliar da aba EST-IRCS!V270:W306",
    rows: [
      { sourceRow: 270, label: "Conciliação", emphasis: "title" },
      { sourceRow: 271, marker: "S1", value: "744.378.939,80", label: "Base de Cálculo de IRPJ/CSLL", formula: "=SUM(Q271,Q274)" },
      { sourceRow: 272, value: "(15.817.015,09)", label: "Base de Cálculo de PIS/COFINS", formula: "=IF(('P&C'!R255)<=0,...)" },
      { sourceRow: 273, value: "760.195.954,89", label: "L", emphasis: "subtotal", formula: "=V271-V272" },
      { sourceRow: 274, label: "Prejuízo Tit. Renda Var.", emphasis: "highlight" },
      { sourceRow: 275, value: "0,00", label: "ISS na base PIS/COFINS", emphasis: "highlight", formula: "=-SUM('P&C'!R242,'P&C'!R250)" },
      { sourceRow: 276, value: "0,00", label: "Receita de JCP", formula: "='P&C'!R220" },
      { sourceRow: 277, value: "(574.943.219,36)", label: "(-) Perda com Cessão - WO", formula: "=-Cessão!I4" },
      { sourceRow: 278, value: "(34.194.423,31)", label: "7192000000000000000000000", formula: "=-'P&C'!R36" },
      { sourceRow: 279, value: "(78.406,70)", label: "7193000000001000008000000", formula: "=-'P&C'!R207" },
      { sourceRow: 280, value: "0,00", label: "7199900000002020018000000", formula: "=-'P&C'!R208" },
      { sourceRow: 281, value: "(0,03)", label: "7199900000002010006000000", formula: "=-Q293" },
      { sourceRow: 282, value: "(1.592.890,07)", label: "7199900000002020030000000", formula: "=-Q290" },
      { sourceRow: 283, value: "0,00", label: "7199900000002020022000000", formula: "=-'P&C'!$R$203" },
      { sourceRow: 284, label: "7199900000004000002000000" },
      { sourceRow: 285, value: "(1.359.213,06)", label: "7199900000005000001000000", formula: "=-Q280" },
      { sourceRow: 286, value: "(8.007.481,27)", label: "7199900000005000002000000", formula: "=-Q277" },
      { sourceRow: 287, value: "(475.277,33)", label: "7199900000005000003000000", formula: "=-Q279" },
      { sourceRow: 288, value: "(412.994,08)", label: "7199900000005000004000000", formula: "=-Q278" },
      { sourceRow: 289, value: "0,00", label: "7199900000005000005000000", formula: "=-'P&C'!R182" },
      { sourceRow: 290, value: "(36.677,87)", label: "7199900000005000006000000", formula: "=-Q276" },
      { sourceRow: 291, value: "0,00", label: "Ações de companhias fechadas", formula: "='P&C'!R67" },
      { sourceRow: 292, value: "0,00", label: "7315090000001000001000000", formula: "='P&C'!R222" },
      { sourceRow: 293, value: "0,00", label: "7315090000002000002000000", formula: "=-Q301" },
      { sourceRow: 294, value: "(1.162.260,13)", label: "7199900000005000008000000", formula: "=-Q281" },
      { sourceRow: 295, value: "0,00", label: "7399900000001000005000000", formula: "=-Q296" },
      { sourceRow: 296, value: "0,00", label: "8153000000000000001000000", formula: "='P&C'!R65" },
      { sourceRow: 297, value: "0,00", label: "8153000000001000001000000", formula: "='P&C'!R66" },
      { sourceRow: 298, value: "0,00", label: "7199900000001000014000000", formula: "=-IFERROR(VLOOKUP(W298,'P&C'!$F:$R,13,0),0)" },
      { sourceRow: 299, value: "(1.084.290,50)", label: "7399900000001000005000000", formula: "=-Q303" },
      { sourceRow: 300, value: "(132.309.964,60)", label: "8195200000000000000000000", note: "Desconto Conc.", formula: "=-IFERROR(VLOOKUP(W300,'P&C'!$F:$R,13,0),0)" },
      { sourceRow: 301, value: "(673.259,33)", label: "7193000000001000003000000", formula: "=-Q299" },
      { sourceRow: 302, value: "0,00", label: "7199900000002010028000000", formula: "=-'P&C'!R179" },
      { sourceRow: 303, value: "(3.865.597,25)", label: "7179900000003000013000000", formula: "=-'P&C'!R213" },
      { sourceRow: 306, value: "(0,00)", label: "Conciliar com EW", emphasis: "final", formula: "=SUM(V273:V305)" },
    ],
  },
] as const;

const SELECTABLE_BLOCKS = [
  ...TABLE_BLOCKS.map((block) => ({ ...block, type: "principal" as const })),
  ...AUXILIARY_BLOCKS.map((block) => ({ ...block, type: "auxiliar" as const })),
];

function EST() {
  const [q, setQ] = useState("");
  const [historyOpen, setHistoryOpen] = useState(false);
  const [onlyVariation, setOnlyVariation] = useState(false);
  const [onlyWithValue, setOnlyWithValue] = useState(false);
  const [sectionsOpen, setSectionsOpen] = useState(true);
  const [layoutColumns, setLayoutColumns] = useState<1 | 2 | 3>(1);
  const [selectedBlocks, setSelectedBlocks] = useState<ReadonlySet<string>>(() => new Set(SELECTABLE_BLOCKS.map((block) => block.id)));
  const [selectedModalOpen, setSelectedModalOpen] = useState(false);

  const valueColumns = useMemo<readonly EstIrcsColumn[]>(() => {
    return historyOpen
      ? [...EST_IRCS_SHEET.historyColumns, EST_IRCS_SHEET.currentColumn, ...EST_IRCS_SHEET.comparisonColumns]
      : [EST_IRCS_SHEET.currentColumn, ...EST_IRCS_SHEET.comparisonColumns];
  }, [historyOpen]);

  const blocks = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return TABLE_BLOCKS.filter((block) => selectedBlocks.has(block.id)).map((block) => {
      const blockRows = EST_IRCS_SHEET.rows.filter((row) => {
      if (row.kind === "section") return false;
      if (row.sourceRow < block.start || row.sourceRow > block.end) return false;
      const haystack = `${row.desc} ${row.cosif} ${row.sourceRow}`.toLowerCase();
      if (needle && !haystack.includes(needle)) return false;
      if (!sectionsOpen && !needle && !isMainLine(row) && row.kind !== "total" && row.kind !== "calc") return false;
      if (onlyVariation && !hasVariation(row)) return false;
      if (onlyWithValue && !hasVisibleValue(row, valueColumns)) return false;
      return true;
      });
      return { ...block, rows: blockRows };
    }).filter((block) => block.rows.length > 0);
  }, [onlyVariation, onlyWithValue, q, sectionsOpen, selectedBlocks, valueColumns]);

  const auxiliaryBlocks = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return AUXILIARY_BLOCKS.filter((block) => selectedBlocks.has(block.id)).map((block) => {
      const rows = block.rows.filter((row) => {
        const haystack = `${row.marker || ""} ${row.value || ""} ${row.label || ""} ${row.note || ""} ${row.sourceRow}`.toLowerCase();
        return !needle || haystack.includes(needle);
      });
      return { ...block, rows };
    }).filter((block) => block.rows.length > 0);
  }, [q, selectedBlocks]);

  return (
    <AppShell>
      <CorporateHeader
        subtitle="Base de Cálculo do IRPJ e CSLL — Estimativa Mensal"
        back={{ to: "/dashboard", label: "Fechar sheet" }}
      />
      <PageBody>
        <div className="mb-5">
          <SectionCard
            icon={<Sigma className="h-4 w-4" />}
            title={EST_IRCS_SHEET.title}
            description={`${EST_IRCS_SHEET.subtitle} Dados extraidos da aba EST-IRCS; formulas preservadas para o motor fiscal.`}
          >
            <div className="grid gap-0 overflow-hidden rounded-lg border border-border bg-white shadow-sm md:grid-cols-4 xl:grid-cols-8">
              {SUMMARY_ORDER.map(({ key, label, Icon }) => (
                <SummaryCell key={key} label={label} total={EST_IRCS_SHEET.totals[key]} Icon={Icon} />
              ))}
            </div>
          </SectionCard>
        </div>

        <section className="overflow-hidden rounded-lg border border-border bg-white shadow-sm">
          <Toolbar
            q={q}
            setQ={setQ}
            historyOpen={historyOpen}
            setHistoryOpen={setHistoryOpen}
            onlyVariation={onlyVariation}
            setOnlyVariation={setOnlyVariation}
            onlyWithValue={onlyWithValue}
            setOnlyWithValue={setOnlyWithValue}
            sectionsOpen={sectionsOpen}
            setSectionsOpen={setSectionsOpen}
            layoutColumns={layoutColumns}
            setLayoutColumns={setLayoutColumns}
            onOpenSelected={() => setSelectedModalOpen(true)}
            selectedCount={blocks.length + auxiliaryBlocks.length}
          />

          <div className="max-h-[calc(100vh-330px)] overflow-auto bg-[#f4f8fc] p-4">
            <BlockChooser selectedBlocks={selectedBlocks} setSelectedBlocks={setSelectedBlocks} />
            <div className={cn("mt-4 gap-4", gridClass(layoutColumns))}>
              {blocks.map((block) => (
                <ExcelBlock
                  key={block.id}
                  title={block.title}
                  rows={block.rows}
                  columns={valueColumns}
                  historyOpen={historyOpen}
                  onOpenFull={() => setSelectedModalOpen(true)}
                />
              ))}
              {auxiliaryBlocks.map((block) => (
                <AuxiliaryExcelBlock
                  key={block.id}
                  title={block.title}
                  subtitle={block.subtitle}
                  rows={block.rows}
                  onOpenFull={() => setSelectedModalOpen(true)}
                />
              ))}
            </div>
          </div>
        </section>
        {selectedModalOpen && (
          <FullScreenSelectedModal
            blocks={blocks}
            auxiliaryBlocks={auxiliaryBlocks}
            columns={valueColumns}
            historyOpen={historyOpen}
            layoutColumns={layoutColumns}
            onClose={() => setSelectedModalOpen(false)}
          />
        )}
      </PageBody>
    </AppShell>
  );
}

function Toolbar({
  q,
  setQ,
  historyOpen,
  setHistoryOpen,
  onlyVariation,
  setOnlyVariation,
  onlyWithValue,
  setOnlyWithValue,
  sectionsOpen,
  setSectionsOpen,
  layoutColumns,
  setLayoutColumns,
  onOpenSelected,
  selectedCount,
}: {
  q: string;
  setQ: (value: string) => void;
  historyOpen: boolean;
  setHistoryOpen: (value: boolean) => void;
  onlyVariation: boolean;
  setOnlyVariation: (value: boolean) => void;
  onlyWithValue: boolean;
  setOnlyWithValue: (value: boolean) => void;
  sectionsOpen: boolean;
  setSectionsOpen: (value: boolean) => void;
  layoutColumns: 1 | 2 | 3;
  setLayoutColumns: (value: 1 | 2 | 3) => void;
  onOpenSelected: () => void;
  selectedCount: number;
}) {
  return (
    <div className="sticky top-0 z-40 border-b border-border bg-white px-4 py-3 shadow-sm">
      <div className="flex flex-wrap items-center gap-2">
        <label className="relative min-w-[300px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <input
            value={q}
            onChange={(event) => setQ(event.target.value)}
            placeholder="Buscar descrição, COSIF ou linha"
            className="h-9 w-full rounded-md border border-border bg-white pl-9 pr-3 text-sm outline-none transition focus:border-primary focus:ring-2 focus:ring-primary/10"
          />
        </label>

        <ToolbarButton active emphasis onClick={onOpenSelected} title="Abrir os quadros selecionados juntos em tela cheia">
          <Maximize2 className="h-3.5 w-3.5" />
          Expandir ({selectedCount})
        </ToolbarButton>

        <div className="inline-flex h-9 items-center gap-2 rounded-md border border-border bg-white px-3 text-xs font-semibold text-primary-deep">
          <CalendarDays className="h-3.5 w-3.5 text-primary" />
          {EST_IRCS_SHEET.period}
        </div>
      </div>

      <div className="mt-2 flex flex-wrap items-center gap-2">
        <ToolbarGroup label="Visualização">
          <ToolbarButton active={historyOpen} compact onClick={() => setHistoryOpen(!historyOpen)} title="Mostra ou oculta as colunas históricas, como o agrupamento do Excel">
            {historyOpen ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
            {historyOpen ? "Histórico aberto" : "Histórico fechado"}
          </ToolbarButton>
          <ToolbarButton active={!sectionsOpen} compact onClick={() => setSectionsOpen(!sectionsOpen)} title="Recolhe ou expande as linhas de detalhe dos quadros">
            {sectionsOpen ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
            {sectionsOpen ? "Detalhes" : "Resumo"}
          </ToolbarButton>
        </ToolbarGroup>

        <ToolbarGroup label="Filtros">
          <ToolbarButton active={onlyWithValue} compact onClick={() => setOnlyWithValue(!onlyWithValue)} title="Mostra apenas linhas com valor nas colunas visíveis">
            <Database className="h-3.5 w-3.5" />
            Com valor
          </ToolbarButton>
          <ToolbarButton active={onlyVariation} compact onClick={() => setOnlyVariation(!onlyVariation)} title="Mostra apenas linhas com variação diferente de zero">
            <Filter className="h-3.5 w-3.5" />
            Variação
          </ToolbarButton>
        </ToolbarGroup>

        <ToolbarGroup label="Quadros">
          <div className="inline-flex h-8 overflow-hidden rounded-md border border-border bg-white">
            <LayoutButton active={layoutColumns === 1} onClick={() => setLayoutColumns(1)} title="Um quadro por linha">
              <Rows3 className="h-3.5 w-3.5" />
            </LayoutButton>
            <LayoutButton active={layoutColumns === 2} onClick={() => setLayoutColumns(2)} title="Dois quadros lado a lado">
              <Grid2X2 className="h-3.5 w-3.5" />
            </LayoutButton>
            <LayoutButton active={layoutColumns === 3} onClick={() => setLayoutColumns(3)} title="Tres quadros lado a lado">
              <Columns3 className="h-3.5 w-3.5" />
            </LayoutButton>
          </div>
        </ToolbarGroup>

        <LegendBadges />
      </div>
    </div>
  );
}

function BlockChooser({
  selectedBlocks,
  setSelectedBlocks,
}: {
  selectedBlocks: ReadonlySet<string>;
  setSelectedBlocks: (value: ReadonlySet<string>) => void;
}) {
  const allSelected = selectedBlocks.size === SELECTABLE_BLOCKS.length;
  return (
    <div className="rounded-lg border border-border bg-white/95 px-3 py-2 shadow-sm">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2 border-b border-border/70 pb-2">
        <div className="flex min-w-0 items-center gap-2">
          <div className="font-mono text-[10px] font-bold uppercase tracking-[0.2em] text-primary-deep">Quadros</div>
          <span className="rounded-full bg-info-soft px-2 py-0.5 text-[10px] font-semibold text-primary-deep">
            {selectedBlocks.size} selecionado(s)
          </span>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setSelectedBlocks(new Set(SELECTABLE_BLOCKS.map((block) => block.id)))}
            className="h-7 rounded-full border border-border bg-white px-3 text-[11px] font-semibold text-primary-deep hover:border-primary/40 hover:bg-info-soft"
          >
            Todos
          </button>
          <button
            type="button"
            onClick={() => setSelectedBlocks(new Set([TABLE_BLOCKS[0].id]))}
            disabled={!allSelected && selectedBlocks.size === 1}
            className="h-7 rounded-full border border-border bg-white px-3 text-[11px] font-semibold text-primary-deep hover:border-primary/40 hover:bg-info-soft disabled:cursor-not-allowed disabled:opacity-50"
          >
            Limpar
          </button>
        </div>
      </div>
      <div className="grid gap-1.5 sm:grid-cols-2 lg:grid-cols-4 2xl:grid-cols-6">
        {SELECTABLE_BLOCKS.map((block) => {
          const selected = selectedBlocks.has(block.id);
          return (
            <label
              key={block.id}
              className={cn(
                "flex h-8 cursor-pointer items-center gap-2 rounded-md border px-2.5 transition",
                selected ? "border-primary/70 bg-info-soft text-primary-deep" : "border-border bg-white text-slate-700 hover:border-primary/40 hover:bg-slate-50",
              )}
              title={block.title}
            >
              <input
                type="checkbox"
                checked={selected}
                onChange={() => {
                  const next = new Set(selectedBlocks);
                  if (selected) {
                    if (next.size === 1) return;
                    next.delete(block.id);
                  } else {
                    next.add(block.id);
                  }
                  setSelectedBlocks(next);
                }}
                className="h-3.5 w-3.5 shrink-0 accent-primary"
              />
              <span className="min-w-0 flex-1 truncate text-[11px] font-semibold leading-none">{shortBlockTitle(block.id, block.title)}</span>
              {block.type === "auxiliar" && (
                <span className="shrink-0 rounded-full bg-amber-100 px-1.5 py-0.5 font-mono text-[8px] font-bold uppercase tracking-[0.1em] text-amber-800">
                  aux
                </span>
              )}
            </label>
          );
        })}
      </div>
    </div>
  );
}

function shortBlockTitle(id: string, fallback: string) {
  const labels: Record<string, string> = {
    receitas: "Receitas",
    exclusoes: "Exclusões",
    deducoes: "Deduções",
    "outras-exclusoes": "Outras exclusões",
    "outras-adicoes": "Outras adições",
    "base-atividade": "Base atividade",
    "irpj-base": "IRPJ base",
    "irpj-apuracao": "IRPJ apuração",
    "csll-base": "CSLL base",
    "csll-apuracao": "CSLL apuração",
    conciliacao: "Conciliação",
  };
  return labels[id] ?? fallback;
}

function AuxiliaryExcelBlock({
  title,
  subtitle,
  rows,
  onOpenFull,
}: {
  title: string;
  subtitle: string;
  rows: readonly EstIrcsAuxRow[];
  onOpenFull: () => void;
}) {
  return (
    <section className="min-w-0 overflow-hidden rounded-md border border-amber-200 bg-white shadow-sm">
      <div className="flex items-start justify-between gap-3 border-b border-amber-200 bg-white px-3 py-2">
        <div>
          <div className="font-mono text-[10px] font-bold uppercase tracking-[0.2em] text-primary-deep">{title}</div>
          <div className="mt-1 text-[11px] text-muted-foreground">{subtitle}</div>
        </div>
        <button
          type="button"
          onClick={onOpenFull}
          title="Abrir quadros selecionados em tela cheia"
          className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-border bg-white text-primary-deep transition hover:border-primary/40 hover:bg-info-soft"
        >
          <Maximize2 className="h-3.5 w-3.5" />
        </button>
      </div>
      <div className="max-h-[560px] overflow-auto">
        <AuxiliaryTable rows={rows} />
      </div>
    </section>
  );
}

function FullScreenAuxiliaryModal({
  title,
  subtitle,
  rows,
  onClose,
}: {
  title: string;
  subtitle: string;
  rows: readonly EstIrcsAuxRow[];
  onClose: () => void;
}) {
  return (
    <div className="fixed inset-0 z-50 bg-slate-950/50 p-4">
      <div className="flex h-full flex-col overflow-hidden rounded-lg border border-amber-200 bg-white shadow-2xl">
        <div className="flex items-start justify-between gap-4 border-b border-amber-200 bg-white px-5 py-4">
          <div>
            <div className="font-mono text-[10px] font-bold uppercase tracking-[0.24em] text-muted-foreground">EST-IRCS · quadro auxiliar em tela cheia</div>
            <h2 className="mt-1 text-lg font-bold text-foreground">{title}</h2>
            <p className="mt-1 text-xs text-muted-foreground">{subtitle}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            title="Fechar"
            className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-border bg-white text-foreground transition hover:border-primary/40 hover:bg-info-soft"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="min-h-0 flex-1 overflow-auto bg-white p-4">
          <AuxiliaryTable rows={rows} expanded />
        </div>
      </div>
    </div>
  );
}

function FullScreenSelectedModal({
  blocks,
  auxiliaryBlocks,
  columns,
  historyOpen,
  layoutColumns,
  onClose,
}: {
  blocks: ReadonlyArray<(typeof TABLE_BLOCKS)[number] & { rows: EstIrcsRow[] }>;
  auxiliaryBlocks: ReadonlyArray<(typeof AUXILIARY_BLOCKS)[number] & { rows: EstIrcsAuxRow[] }>;
  columns: readonly EstIrcsColumn[];
  historyOpen: boolean;
  layoutColumns: 1 | 2 | 3;
  onClose: () => void;
}) {
  return (
    <div className="fixed inset-0 z-50 bg-slate-950/50 p-4">
      <div className="flex h-full flex-col overflow-hidden rounded-lg border border-blue-200 bg-white shadow-2xl">
        <div className="flex items-start justify-between gap-4 border-b border-blue-200 bg-white px-5 py-4">
          <div>
            <div className="font-mono text-[10px] font-bold uppercase tracking-[0.24em] text-muted-foreground">EST-IRCS · quadros selecionados</div>
            <h2 className="mt-1 text-lg font-bold text-foreground">Comparação em tela cheia</h2>
            <p className="mt-1 text-xs text-muted-foreground">
              {blocks.length + auxiliaryBlocks.length} quadro(s) selecionado(s). Use o seletor da tela anterior para escolher quais comparar.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            title="Fechar"
            className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-border bg-white text-foreground transition hover:border-primary/40 hover:bg-info-soft"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="min-h-0 flex-1 overflow-auto bg-[#f4f8fc] p-4">
          <div className={cn("gap-4", gridClass(layoutColumns))}>
            {blocks.map((block) => (
              <section key={block.id} className="min-w-0 overflow-hidden rounded-md border border-blue-200 bg-white shadow-sm">
                <div className="border-b border-blue-200 bg-white px-3 py-2">
                  <div className="font-mono text-[10px] font-bold uppercase tracking-[0.2em] text-primary-deep">{block.title}</div>
                  <div className="mt-1 text-[11px] text-muted-foreground">
                    Linhas {block.rows[0]?.sourceRow ?? DASH} a {block.rows[block.rows.length - 1]?.sourceRow ?? DASH} da aba EST-IRCS
                  </div>
                </div>
                <div className="max-h-[calc(100vh-220px)] overflow-auto">
                  <BlockTable rows={block.rows} columns={columns} historyOpen={historyOpen} expanded />
                </div>
              </section>
            ))}
            {auxiliaryBlocks.map((block) => (
              <section key={block.id} className="min-w-0 overflow-hidden rounded-md border border-amber-200 bg-white shadow-sm">
                <div className="border-b border-amber-200 bg-white px-3 py-2">
                  <div className="font-mono text-[10px] font-bold uppercase tracking-[0.2em] text-primary-deep">{block.title}</div>
                  <div className="mt-1 text-[11px] text-muted-foreground">{block.subtitle}</div>
                </div>
                <div className="max-h-[calc(100vh-220px)] overflow-auto">
                  <AuxiliaryTable rows={block.rows} expanded />
                </div>
              </section>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

function AuxiliaryTable({ rows, expanded }: { rows: readonly EstIrcsAuxRow[]; expanded?: boolean }) {
  return (
    <table className={cn("w-full border-separate border-spacing-0 text-[11px]", expanded ? "min-w-[860px]" : "min-w-[620px]")}>
      <thead className="sticky top-0 z-20 bg-white shadow-sm [&_th]:bg-inherit">
        <tr>
          <Th className="w-[70px] min-w-[70px]">Linha</Th>
          <Th className="w-[70px] min-w-[70px]">Marc.</Th>
          <Th right className="w-[170px] min-w-[170px]">Valor</Th>
          <Th>Descrição / referência</Th>
          <Th className="w-[150px] min-w-[150px]">Obs.</Th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <AuxiliaryRow key={row.sourceRow} row={row} />
        ))}
      </tbody>
    </table>
  );
}

function AuxiliaryRow({ row }: { row: EstIrcsAuxRow }) {
  const final = row.emphasis === "final";
  const title = row.emphasis === "title";
  const subtotal = row.emphasis === "subtotal";
  const highlight = row.emphasis === "highlight";
  return (
    <tr
      className={cn(
        "bg-white hover:bg-[#f8fbff]",
        title && "font-bold",
        subtotal && "border-t border-blue-300 font-bold",
        highlight && "bg-yellow-100 font-bold",
        final && "bg-yellow-200 font-bold",
      )}
    >
      <td className="border-b border-blue-100/80 px-3 py-1.5 font-mono text-[10px] text-muted-foreground">{title ? DASH : row.sourceRow}</td>
      <td className={cn("border-b border-blue-100/80 px-3 py-1.5 font-mono text-[10px] font-bold", row.marker && "text-destructive")}>{display(row.marker)}</td>
      <td
        title={row.formula ? `Formula preservada (EST-IRCS!V${row.sourceRow}): ${row.formula}` : undefined}
        className={cn("border-b border-blue-100/80 px-3 py-1.5 text-right font-mono tabular-nums", isNegative(row.value) && "text-destructive")}
      >
        <span className="inline-flex items-center justify-end">
          {display(row.value)}
          <AltCalcBadge calc={Boolean(row.formula)} />
        </span>
      </td>
      <td className={cn("border-b border-blue-100/80 px-3 py-1.5", title && "font-mono uppercase tracking-[0.16em] text-primary-deep")}>{display(row.label)}</td>
      <td className="border-b border-blue-100/80 px-3 py-1.5 text-muted-foreground">{display(row.note)}</td>
    </tr>
  );
}

function ExcelBlock({
  title,
  rows,
  columns,
  historyOpen,
  onOpenFull,
}: {
  title: string;
  rows: readonly EstIrcsRow[];
  columns: readonly EstIrcsColumn[];
  historyOpen: boolean;
  onOpenFull: () => void;
}) {
  return (
    <section className="min-w-0 overflow-hidden rounded-md border border-blue-200 bg-white shadow-sm">
      <div className="flex items-start justify-between gap-3 border-b border-blue-200 bg-white px-3 py-2">
        <div>
          <div className="font-mono text-[10px] font-bold uppercase tracking-[0.2em] text-primary-deep">{title}</div>
          <div className="mt-1 text-[11px] text-muted-foreground">
            Linhas {rows[0]?.sourceRow ?? DASH} a {rows[rows.length - 1]?.sourceRow ?? DASH} da aba EST-IRCS
          </div>
        </div>
        <button
          type="button"
          onClick={onOpenFull}
          title="Abrir quadros selecionados em tela cheia"
          className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-border bg-white text-primary-deep transition hover:border-primary/40 hover:bg-info-soft"
        >
          <Maximize2 className="h-3.5 w-3.5" />
        </button>
      </div>
      <div className="max-h-[560px] overflow-auto">
        <BlockTable rows={rows} columns={columns} historyOpen={historyOpen} />
      </div>
    </section>
  );
}

function FullScreenBlockModal({
  title,
  rows,
  columns,
  historyOpen,
  onClose,
}: {
  title: string;
  rows: readonly EstIrcsRow[];
  columns: readonly EstIrcsColumn[];
  historyOpen: boolean;
  onClose: () => void;
}) {
  return (
    <div className="fixed inset-0 z-50 bg-slate-950/50 p-4">
      <div className="flex h-full flex-col overflow-hidden rounded-lg border border-blue-200 bg-white shadow-2xl">
        <div className="flex items-start justify-between gap-4 border-b border-blue-200 bg-white px-5 py-4">
          <div>
            <div className="font-mono text-[10px] font-bold uppercase tracking-[0.24em] text-muted-foreground">EST-IRCS · quadro em tela cheia</div>
            <h2 className="mt-1 text-lg font-bold text-foreground">{title}</h2>
            <p className="mt-1 text-xs text-muted-foreground">
              Linhas {rows[0]?.sourceRow ?? DASH} a {rows[rows.length - 1]?.sourceRow ?? DASH} da aba EST-IRCS.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            title="Fechar"
            className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-border bg-white text-foreground transition hover:border-primary/40 hover:bg-info-soft"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="min-h-0 flex-1 overflow-auto bg-white">
          <BlockTable rows={rows} columns={columns} historyOpen={historyOpen} expanded />
        </div>
      </div>
    </div>
  );
}

function BlockTable({
  rows,
  columns,
  historyOpen,
  expanded,
}: {
  rows: readonly EstIrcsRow[];
  columns: readonly EstIrcsColumn[];
  historyOpen: boolean;
  expanded?: boolean;
}) {
  return (
    <table className={cn("w-full border-separate border-spacing-0 text-[11px]", historyOpen ? "min-w-[2280px]" : expanded ? "min-w-[1240px]" : "min-w-[1040px]")}>
      <thead className="sticky top-0 z-20 bg-white shadow-sm [&_th]:bg-inherit">
        <tr>
          <Th className="sticky left-0 z-30 w-[330px] min-w-[330px]">Razão - descrição da conta</Th>
          <Th className="sticky left-[330px] z-30 w-[210px] min-w-[210px]">Conta COSIF</Th>
          {columns.map((col) => (
            <Th key={col.key} right className={cn("min-w-[124px]", columnTone(col))}>
              <span className="block">{col.superLabel}</span>
              <span className="block text-primary-deep">{col.label}</span>
            </Th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <DataRow key={row.sourceRow} row={row} columns={columns} />
        ))}
      </tbody>
    </table>
  );
}

function LayoutButton({
  active,
  onClick,
  title,
  children,
}: {
  active: boolean;
  onClick: () => void;
  title: string;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      title={title}
      className={cn(
        "inline-flex h-8 w-9 items-center justify-center border-r border-border text-xs transition last:border-r-0",
        active ? "bg-primary text-primary-foreground" : "bg-white text-foreground hover:bg-info-soft",
      )}
    >
      {children}
    </button>
  );
}

function ToolbarGroup({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="inline-flex h-9 items-center gap-1 rounded-md border border-border bg-slate-50/70 px-1.5">
      <span className="px-1.5 font-mono text-[9px] font-bold uppercase tracking-[0.16em] text-muted-foreground">{label}</span>
      {children}
    </div>
  );
}

function LegendBadges() {
  return (
    <div className="inline-flex h-9 items-center gap-3 rounded-md border border-border bg-white px-3 text-[11px] font-semibold text-slate-600">
      <span className="inline-flex items-center gap-1">
        <AltCalcBadge alt />
        Alterado
      </span>
      <span className="inline-flex items-center gap-1">
        <AltCalcBadge calc />
        Calculado
      </span>
    </div>
  );
}

function DataRow({ row, columns }: { row: EstIrcsRow; columns: readonly EstIrcsColumn[] }) {
  const tone = rowTone(row);
  const cellBorder = "border-b border-blue-100/80";
  const bandFill = isMainLine(row) || row.kind === "total" ? "!bg-[#dfeeff]" : row.kind === "calc" ? "!bg-[#eef6ff]" : "";
  return (
    <tr className={cn("group hover:bg-[#f8fbff]", tone.row)}>
      <td className={cn("sticky left-0 z-10 bg-inherit px-3 py-1.5", cellBorder, bandFill, tone.text)}>
        <div style={{ paddingLeft: `${Math.max(0, row.level - 1) * 14}px` }}>
          <span className={cn(row.kind === "line" && row.level > 1 && "text-foreground/90")}>{row.desc}</span>
          <AltCalcBadge alt={row.kind === "line" && hasVariation(row)} />
        </div>
      </td>
      <td className={cn("sticky left-[330px] z-10 bg-inherit px-3 py-1.5 font-mono text-[10px]", cellBorder, bandFill, tone.cosif)}>
        {display(row.cosif)}
      </td>
      {columns.map((col) => {
        const value = row.values[col.key];
        const formula = row.formulae[col.col];
        return (
          <td
            key={col.key}
            title={formula ? `Formula preservada (${col.col}${row.sourceRow}): ${formula}` : undefined}
            className={cn(
              "px-3 py-1.5 text-right font-mono tabular-nums",
              cellBorder,
              columnTone(col),
              bandFill,
              tone.number,
              isNegative(value) && "text-destructive",
              col.kind === "variation" && hasMeaningfulValue(value) && !isZeroValue(value) && "font-bold text-destructive",
            )}
          >
            <span className="inline-flex items-center justify-end">
              {display(value)}
              <AltCalcBadge calc={Boolean(formula)} />
            </span>
          </td>
        );
      })}
    </tr>
  );
}

function Th({
  children,
  right,
  className,
}: {
  children: ReactNode;
  right?: boolean;
  className?: string;
}) {
  return (
    <th
      className={cn(
        "border-b border-blue-300 px-3 py-2 text-left font-mono text-[10px] font-bold uppercase tracking-[0.18em] text-primary-deep",
        right && "text-right",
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
  compact,
  emphasis,
  title,
}: {
  active?: boolean;
  onClick: () => void;
  children: ReactNode;
  compact?: boolean;
  emphasis?: boolean;
  title?: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      title={title}
      className={cn(
        "inline-flex items-center gap-2 rounded-md border font-semibold transition",
        compact ? "h-7 px-2.5 text-[11px]" : "h-9 px-3 text-xs",
        emphasis
          ? "border-primary bg-primary text-primary-foreground hover:bg-primary/90"
          : active
            ? "border-primary/30 bg-info-soft text-primary-deep"
            : "border-transparent bg-white text-foreground hover:border-primary/30 hover:bg-white",
      )}
    >
      {children}
    </button>
  );
}

function SummaryCell({ label, total, Icon }: { label: string; total: EstIrcsTotal; Icon: LucideIcon }) {
  return (
    <div className="min-h-[72px] border-b border-r border-border bg-white px-4 py-3 last:border-r-0 md:[&:nth-child(4n)]:border-r-0 xl:[&:nth-child(4n)]:border-r xl:[&:nth-child(8n)]:border-r-0">
      <div className="flex items-start gap-2">
        <span className="mt-0.5 inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-md border border-primary/20 bg-info-soft text-primary">
          <Icon className="h-3.5 w-3.5" />
        </span>
        <div className="min-w-0">
          <div className="truncate text-[11px] font-bold text-slate-600">{label}</div>
          <div className={cn("mt-1 font-mono text-sm font-bold text-primary-deep", isNegative(total?.value) && "text-destructive")}>
            {display(total?.value)}
          </div>
        </div>
      </div>
    </div>
  );
}

function rowTone(row: EstIrcsRow) {
  if (row.kind === "total") {
    return {
      row: "bg-[#dfeeff] font-bold",
      text: "font-bold text-primary-deep",
      cosif: "font-bold text-primary-deep",
      number: "font-bold",
    };
  }
  if (row.kind === "calc") {
    return {
      row: "bg-[#eef6ff] font-semibold",
      text: "font-semibold text-primary-deep",
      cosif: "font-semibold text-primary-deep",
      number: "font-semibold",
    };
  }
  if (isMainLine(row)) {
    return {
      row: "bg-white font-semibold",
      text: "font-semibold text-primary-deep",
      cosif: "font-semibold text-primary-deep",
      number: "font-semibold",
    };
  }
  return {
    row: "bg-white",
    text: "text-foreground",
    cosif: "text-primary-deep",
    number: "",
  };
}

function columnTone(col: EstIrcsColumn) {
  if (col.kind === "current") return "bg-[#f7fbff]";
  if (col.kind === "comparison") return "bg-[#fbfdff]";
  if (col.kind === "variation") return "bg-white";
  return "bg-white";
}

function isMainLine(row: EstIrcsRow) {
  if (row.kind === "total" || row.kind === "calc") return false;
  return [
    "RECEITAS OPERACIONAIS",
    "RECEITAS NÃO OPERACIONAIS",
    "EXCLUSÕES DA BASE DE CÁLCULO",
    "DEDUÇÕES (SOMENTE AS DESPESAS DEDUTÍVEIS)",
    "OUTRAS EXCLUSÕES (sem cosif específico)",
    "OUTRAS ADIÇÕES / (EXCLUSÕES) (sem cosif específico)",
  ].includes(row.desc);
}

function gridClass(columns: 1 | 2 | 3) {
  if (columns === 3) return "grid xl:grid-cols-3";
  if (columns === 2) return "grid xl:grid-cols-2";
  return "grid grid-cols-1";
}

function hasVariation(row: EstIrcsRow) {
  return hasMeaningfulValue(row.values.variation) && !isZeroValue(row.values.variation);
}

function hasVisibleValue(row: EstIrcsRow, columns: readonly EstIrcsColumn[]) {
  return columns.some((col) => hasMeaningfulValue(row.values[col.key]) && !isZeroValue(row.values[col.key]));
}

function hasMeaningfulValue(value: string | undefined) {
  const normalized = (value || "").trim();
  return Boolean(normalized && normalized !== DASH && normalized !== "-");
}

function isZeroValue(value: string | undefined) {
  const normalized = (value || "").trim();
  return normalized === "0,00" || normalized === "(0,00)" || normalized === "0";
}

function display(value: string | undefined) {
  return value && value.trim() ? value : DASH;
}

function isNegative(value: string | undefined) {
  const trimmed = value?.trim() || "";
  return trimmed.startsWith("(") || trimmed.startsWith("-");
}
