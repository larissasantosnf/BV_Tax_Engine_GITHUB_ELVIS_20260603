import { createFileRoute } from "@tanstack/react-router";
import { withRealSheet } from "@/components/bv/RealSheetView";
import {
  CalendarDays,
  ChevronDown,
  ChevronRight,
  Eye,
  EyeOff,
  Filter,
  Layers,
  Maximize2,
  Minimize2,
  Pin,
  Search,
  Settings,
  X,
} from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import {
  CT_AUX_EXPECTED_BLOCKS,
  CT_BLOCKS,
  CT_HEADERS as HEADS,
  CT_PARAMS,
  type CtBlock,
  type CtRow,
  type Status,
} from "@/lib/ct-sheet-data";
import { cn } from "@/lib/utils";
import { useMemo, useState } from "react";

export const Route = createFileRoute("/sheets/ct")({
  head: () => ({ meta: [{ title: "CT — BV Tax Engine" }] }),
  component: withRealSheet("CT", CT, { technical: true }),
});

const DASH = "-";

function CT() {
  const [q, setQ] = useState("");
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [modalBlockId, setModalBlockId] = useState<string | null>(null);
  const [showComposition, setShowComposition] = useState(false);
  const [onlyDiffs, setOnlyDiffs] = useState(false);
  const [onlyCheckNo, setOnlyCheckNo] = useState(false);
  const [showAux, setShowAux] = useState(false);
  const [auxMax, setAuxMax] = useState(false);
  const [activeBlockId, setActiveBlockId] = useState(CT_BLOCKS[0]?.id ?? "ct_001");

  const activeBlock = CT_BLOCKS.find((block) => block.id === activeBlockId) ?? CT_BLOCKS[0];
  const modalBlock = CT_BLOCKS.find((block) => block.id === modalBlockId) ?? null;

  const filteredBlocks = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return CT_BLOCKS.filter((block) => {
      const text = `${block.no} ${block.title} ${block.status} ${block.irTotal} ${block.csTotal} ${block.rows
        .map((row) => `${row.cosif} ${row.desc} ${row.obs ?? ""}`)
        .join(" ")}`.toLowerCase();
      const matchesSearch = !needle || text.includes(needle);
      const matchesDiff = !onlyDiffs || block.status === "Diferença" || block.status === "Atenção";
      const matchesCheckNo = !onlyCheckNo || block.rows.some((row) => row.check === "NÃO");
      return matchesSearch && matchesDiff && matchesCheckNo;
    });
  }, [onlyCheckNo, onlyDiffs, q]);

  function toggleBlock(block: CtBlock) {
    setActiveBlockId(block.id);
    setExpandedId(null);
    setModalBlockId(block.id);
    setShowComposition(false);
    setShowAux(blockHasAux(block) || blockNeedsAux(block));
    setAuxMax(false);
  }

  return (
    <AppShell>
      <CorporateHeader
        subtitle="IRPJ e CSLL diferidos ativos — movimentação por COSIF, saldo contábil e valor a contabilizar"
        back={{ to: "/dashboard", label: "Fechar sheet" }}
      />
      <PageBody>
        <SectionCard
          icon={<Settings className="h-4 w-4" />}
          title="CT — CRÉDITO TRIBUTÁRIO"
          description="Parâmetros do semestre aplicados à majoração e ao split CSLL 21% / 20%."
        >
          <div className="grid grid-cols-2 gap-0 rounded-md border border-border bg-white md:grid-cols-6">
            <Param l="Majoração?" v={CT_PARAMS.majoracaoFlag} />
            <Param l="Alíquota majorada" v={CT_PARAMS.aliqMajorada} />
            <Param l="Data contabiliz." v={CT_PARAMS.dataMajContab} />
            <Param l="Data início" v={CT_PARAMS.dataMajIni} />
            <Param l="Data fim" v={CT_PARAMS.dataMajFim} />
            <Param l="Semestre" v={CT_PARAMS.semestre} last />
          </div>
        </SectionCard>

        <div className="mt-5 grid grid-cols-1 gap-4">
          <section className="overflow-hidden rounded-lg border border-border bg-white shadow-sm">
            <Toolbar
              q={q}
              setQ={setQ}
              onlyDiffs={onlyDiffs}
              setOnlyDiffs={setOnlyDiffs}
              onlyCheckNo={onlyCheckNo}
              setOnlyCheckNo={setOnlyCheckNo}
              collapseAll={() => {
                setExpandedId(null);
                setModalBlockId(null);
                setShowAux(false);
              }}
            />

            <div className="max-h-[calc(100vh-315px)] overflow-auto">
              <table className="w-full border-separate border-spacing-0 text-[12px]">
                <thead className="sticky top-0 z-30 bg-white shadow-md [&_th]:bg-inherit">
                  <tr>
                    <th className="border-b border-border px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.22em] text-slate-600">
                      Bloco
                    </th>
                    <th className="border-b border-border px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.22em] text-slate-600">
                      IR a contabilizar
                    </th>
                    <th className="border-b border-border px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.22em] text-slate-600">
                      CS a contabilizar
                    </th>
                    <th className="border-b border-border px-4 py-3 text-center font-mono text-[10px] uppercase tracking-[0.22em] text-slate-600">
                      Status
                    </th>
                    <th className="w-24 border-b border-border px-4 py-3" />
                  </tr>
                </thead>
                <tbody>
                  {filteredBlocks.map((block) => {
                    const open = expandedId === block.id;
                    const rows = block.rows.filter((row) => showComposition || !row.composition);
                    return (
                      <>
                        <tr key={`${block.id}-summary`} className={cn("group", activeBlockId === block.id && "bg-blue-50/70")}>
                          <td className="border-b border-border px-4 py-3">
                            <button
                              type="button"
                              onClick={() => toggleBlock(block)}
                              className="inline-flex items-center gap-2 text-left font-semibold text-primary"
                            >
                              {open ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
                              <span>{block.no}. {block.title}</span>
                            </button>
                          </td>
                          <td className="border-b border-border px-4 py-3 text-right font-mono font-bold tabular-nums">{block.irTotal}</td>
                          <td className="border-b border-border px-4 py-3 text-right font-mono font-bold tabular-nums">{block.csTotal}</td>
                          <td className="border-b border-border px-4 py-3 text-center"><StatusBadge status={block.status} /></td>
                          <td className="border-b border-border px-4 py-3 text-right">
                            <button
                              type="button"
                              onClick={() => {
                                toggleBlock(block);
                              }}
                              className="rounded-full border border-border px-3 py-1 text-[11px] font-semibold text-primary hover:border-primary/40"
                            >
                              Ver detalhes
                            </button>
                          </td>
                        </tr>
                        {open && (
                          <tr key={`${block.id}-details`}>
                            <td colSpan={5} className="border-b border-border bg-white px-3 pb-4 pt-0">
                              <div className="flex flex-wrap items-center gap-2 border-x border-t border-blue-100 bg-slate-50 px-3 py-2">
                                <span className="mr-auto font-mono text-[10px] font-bold uppercase tracking-[0.18em] text-slate-600">
                                  Linhas técnicas do bloco {block.no}
                                  <span className="ml-3 rounded border border-blue-100 bg-white px-2 py-1 tracking-normal text-slate-500">
                                    CT!{block.sourceRow}:{block.sourceEndRow}
                                  </span>
                                  {block.formulasPreserved && (
                                    <span className="ml-2 rounded border border-amber-200 bg-amber-50 px-2 py-1 tracking-normal text-amber-700">
                                      fórmulas preservadas
                                    </span>
                                  )}
                                </span>
                                <PlainButton
                                  icon={showComposition ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                                  onClick={() => setShowComposition(!showComposition)}
                                >
                                  {showComposition ? "Ocultar composição" : "Mostrar composição"}
                                </PlainButton>
                                <PlainButton
                                  icon={<Layers className="h-4 w-4" />}
                                  onClick={() => {
                                    setActiveBlockId(block.id);
                                    setShowComposition(true);
                                    setShowAux(true);
                                  }}
                                >
                                  Ver composição
                                </PlainButton>
                              </div>
                              <div className="max-h-[420px] overflow-auto rounded-b-md border border-blue-100">
                                <table className="w-full min-w-[1680px] border-separate border-spacing-0 text-[12px]">
                                  <thead className="sticky top-0 z-20 bg-white shadow-sm [&_th]:bg-inherit">
                                    <tr>{HEADS.map((head, index) => <TechTh key={head} right={index >= 3 && index <= 12}>{head}</TechTh>)}</tr>
                                  </thead>
                                  <tbody>
                                    {rows.map((row, index) => (
                                      <TechRow key={`${block.id}-${index}-${row.desc}`} row={row} />
                                    ))}
                                  </tbody>
                                </table>
                              </div>
                              <div className="flex flex-wrap items-center gap-2 rounded-b-md border-x border-b border-blue-100 bg-white px-3 py-2 text-[11px] text-slate-600">
                                <span className="font-semibold text-slate-700">Motor CT:</span>
                                <span>{block.engineStatus === "preserved_formula_pending_engine" ? "fórmula preservada, cálculo pendente no motor" : "valor de origem da workbook"}</span>
                                <span className="text-slate-300">|</span>
                                <span>Dependências: {block.dependencies.join(", ")}</span>
                              </div>
                            </td>
                          </tr>
                        )}
                      </>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>

        </div>
        {modalBlock && (
          <DetailModal
            block={modalBlock}
            showComposition={showComposition}
            setShowComposition={setShowComposition}
            showAux={showAux}
            setShowAux={setShowAux}
            auxMax={auxMax}
            setAuxMax={setAuxMax}
            onClose={() => {
              setModalBlockId(null);
              setShowAux(false);
            }}
          />
        )}
      </PageBody>
    </AppShell>
  );
}

function DetailModal({
  block,
  showComposition,
  setShowComposition,
  showAux,
  setShowAux,
  auxMax,
  setAuxMax,
  onClose,
}: {
  block: CtBlock;
  showComposition: boolean;
  setShowComposition: (value: boolean) => void;
  showAux: boolean;
  setShowAux: (value: boolean) => void;
  auxMax: boolean;
  setAuxMax: (value: boolean) => void;
  onClose: () => void;
}) {
  const rows = block.rows.filter((row) => showComposition || !row.composition);
  const canShowAux = blockHasAux(block) || blockNeedsAux(block);

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/45 p-4 backdrop-blur-sm">
      <section className="mx-auto flex h-[calc(100vh-32px)] max-w-[1760px] flex-col overflow-hidden rounded-lg border border-border bg-white shadow-2xl">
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
            <div className="font-mono text-[10px] font-bold uppercase tracking-[0.22em] text-slate-500">Detalhe CT!{block.sourceRow}:{block.sourceEndRow}</div>
            <h2 className="mt-1 truncate text-xl font-bold text-slate-950">{block.no}. {block.title}</h2>
            <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-600">
              <StatusBadge status={block.status} />
              {block.formulasPreserved && <span className="rounded border border-amber-200 bg-amber-50 px-2 py-1 font-semibold text-amber-700">fórmulas preservadas</span>}
              <span>Dependências: {block.dependencies.join(", ")}</span>
            </div>
          </div>
          <div className="flex flex-wrap justify-end gap-2">
            <PlainButton
              icon={showComposition ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              onClick={() => setShowComposition(!showComposition)}
            >
              {showComposition ? "Ocultar composição" : "Mostrar composição"}
            </PlainButton>
            {canShowAux && (
              <PlainButton
                icon={showAux ? <EyeOff className="h-4 w-4" /> : <Layers className="h-4 w-4" />}
                onClick={() => setShowAux(!showAux)}
              >
                {showAux ? "Ocultar quadros" : "Mostrar quadros"}
              </PlainButton>
            )}
          </div>
        </div>

        <div className={cn("grid min-h-0 flex-1 gap-4 bg-slate-50 p-4", showAux && canShowAux ? (auxMax ? "xl:grid-cols-[minmax(0,0.9fr)_minmax(460px,0.85fr)]" : "xl:grid-cols-[minmax(0,1fr)_390px]") : "grid-cols-1")}>
          <div className="min-h-0 overflow-hidden rounded-md border border-blue-100 bg-white">
            <div className="max-h-full overflow-auto">
              <table className="w-full min-w-[1680px] border-separate border-spacing-0 text-[12px]">
                <thead className="sticky top-0 z-20 bg-white shadow-sm [&_th]:bg-inherit">
                  <tr>{HEADS.map((head, index) => <TechTh key={head} right={index >= 3 && index <= 12}>{head}</TechTh>)}</tr>
                </thead>
                <tbody>
                  {rows.map((row, index) => (
                    <TechRow key={`${block.id}-${index}-${row.sourceRow}-${row.desc}`} row={row} />
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {showAux && canShowAux && (
            <div className="min-h-0 overflow-hidden">
              <AuxPanel
                block={block}
                maximized={auxMax}
                onToggleMax={() => setAuxMax(!auxMax)}
                onHide={() => setShowAux(false)}
              />
            </div>
          )}
        </div>

        <div className="border-t border-border bg-white px-5 py-3 text-[11px] text-slate-600">
          <span className="font-semibold text-slate-700">Motor CT:</span>{" "}
          {block.engineStatus === "preserved_formula_pending_engine" ? "fórmula preservada, cálculo pendente no motor" : "valor de origem da workbook"}
        </div>
      </section>
    </div>
  );
}

function Toolbar(props: {
  q: string;
  setQ: (value: string) => void;
  onlyDiffs: boolean;
  setOnlyDiffs: (value: boolean) => void;
  onlyCheckNo: boolean;
  setOnlyCheckNo: (value: boolean) => void;
  collapseAll: () => void;
}) {
  return (
    <div className="sticky top-0 z-40 border-b border-border bg-white px-4 py-3 shadow-sm">
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex min-w-[260px] flex-1 items-center gap-2 rounded-md border border-border bg-white px-3 py-2 text-sm">
          <Search className="h-4 w-4 text-muted-foreground" />
          <input
            value={props.q}
            onChange={(event) => props.setQ(event.target.value)}
            placeholder="Buscar por COSIF ou descrição..."
            className="w-full bg-transparent outline-none placeholder:text-muted-foreground"
          />
        </div>
        <PlainButton icon={<Filter className="h-4 w-4" />}>Filtros</PlainButton>
        <ToggleButton active={props.onlyDiffs} onClick={() => props.setOnlyDiffs(!props.onlyDiffs)}>
          Somente diferenças
        </ToggleButton>
        <ToggleButton active={props.onlyCheckNo} onClick={() => props.setOnlyCheckNo(!props.onlyCheckNo)}>
          CHECK NÃO
        </ToggleButton>
        <PlainButton icon={<Minimize2 className="h-4 w-4" />} onClick={props.collapseAll}>Recolher todos</PlainButton>
        <div className="ml-auto inline-flex h-10 items-center gap-2 rounded-full border border-border bg-white px-4 text-sm font-semibold text-foreground">
          <CalendarDays className="h-4 w-4 text-primary" />
          Abril/2026
        </div>
      </div>
    </div>
  );
}

function AuxPanel({ block, maximized, onToggleMax, onHide }: { block: CtBlock; maximized: boolean; onToggleMax: () => void; onHide: () => void }) {
  const hasAux = blockHasAux(block);
  const parserPending = blockNeedsAux(block) && !hasAux;

  return (
    <aside className="rounded-lg border border-border bg-white shadow-sm">
      <div className="flex items-start justify-between gap-3 border-b border-border px-4 py-3">
        <div>
          <div className="font-semibold text-foreground">Quadros auxiliares do bloco</div>
          <div className="mt-1 text-xs font-semibold text-primary">{block.no}. {block.title}</div>
        </div>
        <div className="flex items-center gap-1">
          <IconButton title="Fixar lateral"><Pin className="h-4 w-4" /></IconButton>
          <IconButton title={maximized ? "Minimizar quadro lateral" : "Maximizar quadro lateral"} onClick={onToggleMax}>
            {maximized ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
          </IconButton>
          <IconButton title="Ocultar quadros auxiliares" onClick={onHide}><EyeOff className="h-4 w-4" /></IconButton>
        </div>
      </div>
      <div className="max-h-[calc(100vh-335px)] overflow-auto p-3">
        {hasAux ? (
          <div className="space-y-3">
            {block.aux.map((table) => (
              <div key={table.title} className="overflow-hidden rounded-md border border-blue-100">
                <div className="bg-[#eaf2fb] px-3 py-2 font-mono text-[11px] font-bold uppercase tracking-[0.2em] text-[#002b5c]">
                  {table.title}
                </div>
                <table className="w-full border-separate border-spacing-0 text-[12px]">
                  <thead className="bg-slate-50">
                    <tr>
                      <th className="border-b border-border px-3 py-2 text-left font-mono text-[10px] uppercase tracking-[0.18em] text-slate-600">
                        {table.columns?.[0] ?? "Item"}
                      </th>
                      <th className="border-b border-border px-3 py-2 text-right font-mono text-[10px] uppercase tracking-[0.18em] text-slate-600">
                        {table.columns?.[1] ?? "Valor"}
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {table.rows.map((row) => (
                      <tr key={row.item}>
                        <td className="border-b border-border px-3 py-2 text-slate-700">
                          {row.item}
                          {row.note && <div className="text-[10px] text-muted-foreground">{row.note}</div>}
                        </td>
                        <td className={cn("border-b border-border px-3 py-2 text-right font-mono tabular-nums", row.value.startsWith("(") && "text-rose-600")}>
                          {row.value}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ))}
          </div>
        ) : (
          <div className="rounded-md border border-dashed border-border bg-slate-50 px-4 py-6 text-sm text-muted-foreground">
            {parserPending
              ? "Quadro auxiliar pendente de parser para este bloco."
              : "Este bloco não possui quadro auxiliar específico na planilha."}
          </div>
        )}
      </div>
    </aside>
  );
}

function blockHasAux(block: CtBlock) {
  return Boolean(block.aux?.some((table) => table.rows.length));
}

function blockNeedsAux(block: CtBlock) {
  return (CT_AUX_EXPECTED_BLOCKS as readonly string[]).includes(block.no);
}

function TechRow({ row }: { row: CtRow }) {
  const isSplit = row.kind === "split";
  return (
    <tr
      className={cn(
        row.kind === "main" && "bg-[#eaf2fb] font-semibold text-slate-950",
        row.kind === "account" && "bg-white",
        row.kind === "split" && "bg-slate-50 text-slate-600",
        row.kind === "detail" && "bg-white text-slate-700",
        row.kind === "total" && "bg-[#d7e8fb] font-bold text-slate-950",
      )}
    >
      <Td code>{isSplit ? <PercentMarker value={row.aliq} /> : row.cosif || DASH}</Td>
      <Td className={cn(row.kind === "detail" && "pl-9", row.kind === "split" && "pl-9 italic")}>{row.desc}</Td>
      <Td center>{row.check ? <CheckBadge value={row.check} /> : <span className="text-slate-400">-</span>}</Td>
      <Num>{row.si2025}</Num>
      <Num>{row.saldo2025}</Num>
      <Num>{row.ajCisao}</Num>
      <Num>{row.ajMajCsll}</Num>
      <Num>{row.ajEcf}</Num>
      <Num>{row.entradas}</Num>
      <Num>{row.saidas}</Num>
      <Num strong>{row.saldo2026}</Num>
      <Td center code>{row.aliq || DASH}</Td>
      <Num strong>{row.aContab}</Num>
      <Td className="text-[11px] text-slate-600">{row.obs || DASH}</Td>
    </tr>
  );
}

function PercentMarker({ value }: { value?: string }) {
  if (!value) return <span className="text-slate-400">{DASH}</span>;
  return (
    <span
      className={cn(
        "inline-flex min-w-12 justify-center rounded-sm px-2 py-1 text-sm font-bold tracking-normal",
        value === "21%" && "bg-rose-50 text-rose-600",
        value === "20%" && "bg-blue-50 text-blue-700",
        value !== "21%" && value !== "20%" && "bg-slate-50 text-slate-600",
      )}
    >
      {value}
    </span>
  );
}

function Param({ l, v, last = false }: { l: string; v: string; last?: boolean }) {
  return (
    <div className={cn("px-4 py-2", !last && "border-r border-border")}>
      <div className="text-[10px] text-muted-foreground">{l}</div>
      <div className="mt-1 font-mono text-sm font-bold tabular-nums text-primary">{v}</div>
    </div>
  );
}

function StatusBadge({ status }: { status: Status }) {
  return (
    <span
      className={cn(
        "inline-flex rounded-md border px-2 py-1 text-[11px] font-semibold",
        status === "OK" && "border-emerald-200 bg-emerald-50 text-emerald-700",
        status === "Atenção" && "border-amber-200 bg-amber-50 text-amber-700",
        status === "Diferença" && "border-rose-200 bg-rose-50 text-rose-700",
        status === "Não verificado" && "border-slate-200 bg-slate-50 text-slate-600",
      )}
    >
      {status}
    </span>
  );
}

function CheckBadge({ value }: { value: "OK" | "NÃO" | "-" }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded border px-1.5 py-0.5 font-mono text-[10px] font-semibold",
        value === "OK" && "border-emerald-300 bg-emerald-50 text-emerald-700",
        value === "NÃO" && "border-rose-300 bg-rose-50 text-rose-700",
        value === "-" && "border-border bg-muted/60 text-muted-foreground",
      )}
    >
      {value}
    </span>
  );
}

function ToggleButton({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        "inline-flex h-10 items-center gap-2 rounded-md border px-3 text-sm font-semibold",
        active ? "border-primary bg-primary text-white" : "border-border bg-white text-foreground hover:border-primary/40",
      )}
    >
      <span className={cn("h-4 w-8 rounded-full border p-0.5", active ? "border-white/60 bg-white/20" : "border-slate-300 bg-slate-100")}>
        <span className={cn("block h-2.5 w-2.5 rounded-full bg-current transition-transform", active && "translate-x-4")} />
      </span>
      {children}
    </button>
  );
}

function PlainButton({ icon, onClick, children }: { icon?: React.ReactNode; onClick?: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="inline-flex h-10 items-center gap-2 rounded-md border border-border bg-white px-3 text-sm font-semibold text-foreground hover:border-primary/40 hover:text-primary"
    >
      {icon}
      {children}
    </button>
  );
}

function IconButton({ title, onClick, children }: { title: string; onClick?: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      title={title}
      onClick={onClick}
      className="inline-flex h-8 w-8 items-center justify-center rounded-md border border-border bg-white text-slate-600 hover:border-primary/40 hover:text-primary"
    >
      {children}
    </button>
  );
}

function TechTh({ children, right = false }: { children: React.ReactNode; right?: boolean }) {
  return (
    <th className={cn("border-b border-border px-3 py-2 text-left font-mono text-[10px] font-bold uppercase tracking-[0.18em] text-slate-600", right && "text-right")}>
      {children}
    </th>
  );
}

function Td({ children, center = false, code = false, className }: { children: React.ReactNode; center?: boolean; code?: boolean; className?: string }) {
  return (
    <td className={cn("border-b border-border px-3 py-2", center && "text-center", code && "font-mono text-[11px]", className)}>
      {children}
    </td>
  );
}

function Num({ children, strong = false }: { children?: string; strong?: boolean }) {
  const value = children || DASH;
  return (
    <td className={cn("border-b border-border px-3 py-2 text-right font-mono tabular-nums", strong && "font-bold", value.startsWith("(") && "text-rose-600")}>
      {value}
    </td>
  );
}
