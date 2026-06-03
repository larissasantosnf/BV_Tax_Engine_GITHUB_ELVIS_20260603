import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import {
  AlertCircle,
  ArrowRight,
  Ban,
  CheckCircle2,
  ClipboardCheck,
  FileQuestion,
  Loader2,
  Lock,
  Save,
  Sparkles,
  X,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { AppShell, PageBody } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { StatusChip } from "@/components/bv/Badges";
import {
  api,
  readDetection,
  type Detection,
  type PendingAccount,
  type Treatment,
  type TreatmentDestination,
} from "@/lib/flask-api";
import { useSession } from "@/lib/session-context";

export const Route = createFileRoute("/tratamento")({
  head: () => ({ meta: [{ title: "Tratamento de contas — BV Tax Engine" }] }),
  component: Tratamento,
});

type OperationalDestination = TreatmentDestination;
type Draft = {
  destination: OperationalDestination | "";
  group: string;
  notes: string;
  manual: boolean;
};
type GroupOption = {
  code: string;
  name?: string;
  destination: "Lead" | "LALUR";
};

const DESTINATIONS: OperationalDestination[] = ["ISS", "Lead", "LALUR", "Ignorar"];
const NEEDS_GROUP: OperationalDestination[] = ["Lead", "LALUR"];
const LEAD_GROUP_FALLBACK: GroupOption[] = [
  { code: "1882550000000000000000000", name: "CRÉDITOS TRIBUTÁRIOS", destination: "Lead" },
  { code: "3098410000000000000000000", name: "CRÉD. TRIBUTÁRIOS DE DIF TEMPORÁRIA-PCLD", destination: "Lead" },
  { code: "3098429000000000000000000", name: "CRÉD TRIB-PROV PASSIVAS-OUTRAS", destination: "Lead" },
  { code: "3098430000000000000000000", name: "CRÉD TRIBUT DIF TEMP-MARCAÇÃO A MERCADO", destination: "Lead" },
  { code: "3098440000000000000000000", name: "CRÉD TRIBUT DE DIF TEMP-OUTROS", destination: "Lead" },
  { code: "3098460000000000000000000", name: "CRÉD TRIBUT DE PREJ FISC ACUM-IMP RENDA", destination: "Lead" },
  { code: "3098470000000000000000000", name: "CRÉD TRIBUT DE BASE NEGATIVA - CSLL", destination: "Lead" },
  { code: "6161520000000000001000000", name: "(+/-) TVM Inst. Financeira", destination: "Lead" },
  { code: "6162005000000000001000000", name: "(+/-) Swap", destination: "Lead" },
  { code: "6166000000000000001000000", name: "(+/-) Derivativos N2 e N3", destination: "Lead" },
  { code: "8192500000000000000000000", name: "(-) DESP. IMP. SERVIÇOS QQ NATUREZA ISS", destination: "Lead" },
  { code: "8193000000000000000000000", name: "(-) DESPESAS DE CONTRIBUIÇÃO AO COFINS", destination: "Lead" },
  { code: "8193300000000000000000000", name: "(-) DESPESAS DE CONTRIBUIÇÃO AO PISPASEP", destination: "Lead" },
  { code: "8942030000000000000000000", name: "(-) ATIVO FISCAL DIFERIDO", destination: "Lead" },
];

function Tratamento() {
  const navigate = useNavigate();
  const { sessionId, ensureSession } = useSession();
  const [detection, setDetection] = useState<Detection | null>(null);
  const [accounts, setAccounts] = useState<PendingAccount[]>([]);
  const [groupOptions, setGroupOptions] = useState<GroupOption[]>([]);
  const [drafts, setDrafts] = useState<Record<string, Draft>>({});
  const [expanded, setExpanded] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [openingSimulation, setOpeningSimulation] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedAt, setSavedAt] = useState<number | null>(null);

  useEffect(() => {
    const local = readDetection();
    setDetection(local);
    setAccounts(local?.pending_accounts ?? []);
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const sid = await ensureSession();
        const res = await api.treatments(sid);
        if (cancelled) return;
        const backendAccounts = res.accounts ?? [];
        if (backendAccounts.length) setAccounts(backendAccounts);
        const loadedGroups = await loadGroupOptions(sid);
        if (!cancelled) setGroupOptions(loadedGroups);
        const map: Record<string, Draft> = {};
        for (const t of res.treatments ?? []) {
          map[t.account] = {
            destination: t.destination,
            group: t.group ?? "",
            notes: t.notes ?? "",
            manual: false,
          };
        }
        setDrafts(map);
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : String(e));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [ensureSession]);

  const pendentes = accounts;
  const total = pendentes.length;
  const decidedCount = useMemo(
    () => pendentes.filter((p) => Boolean(drafts[p.account]?.destination)).length,
    [pendentes, drafts],
  );
  const ignoradasCount = useMemo(
    () => pendentes.filter((p) => drafts[p.account]?.destination === "Ignorar").length,
    [pendentes, drafts],
  );
  const treatedCount = decidedCount - ignoradasCount;
  const pendingCount = total - decidedCount;
  const allHandled = total > 0 && pendingCount === 0;
  const dirtyCount = Object.values(drafts).filter((d) => d.destination).length;

  const updateDraft = (account: string, patch: Partial<Draft>) =>
    setDrafts((prev) => ({
      ...prev,
      [account]: {
        destination: prev[account]?.destination ?? "",
        group: prev[account]?.group ?? "",
        notes: prev[account]?.notes ?? "",
        manual: prev[account]?.manual ?? false,
        ...patch,
      },
    }));

  async function saveTreatments() {
    setError(null);
    setSaving(true);
    try {
      const sid = sessionId ?? (await ensureSession());
      const treatments: Treatment[] = Object.entries(drafts)
        .filter(([, d]) => d.destination)
        .map(([account, d]) => ({
          account,
          destination: d.destination as TreatmentDestination,
          group: d.group || undefined,
          position_rule: "append_to_group",
          notes: d.notes || undefined,
        }));
      await api.saveTreatments(sid, { treatments });
      setSavedAt(Date.now());
      scrollTreatmentTop();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      throw e;
    } finally {
      setSaving(false);
    }
  }

  async function confirmAndGo() {
    await saveTreatments();
    setOpeningSimulation(true);
    scrollTreatmentTop();
    window.setTimeout(() => {
      setConfirmOpen(false);
      void navigate({ to: "/simulacao" });
    }, 420);
  }

  function openConclusion() {
    scrollTreatmentTop();
    window.setTimeout(() => setConfirmOpen(true), 220);
  }

  return (
    <AppShell>
      <CorporateHeader
        subtitle="Decisão assistida por conta nova — fluxo operacional"
        periodo="2026"
        actions={
          <button
            onClick={saveTreatments}
            disabled={saving || dirtyCount === 0}
            className="inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary-deep disabled:opacity-50"
          >
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            {saving ? "Salvando..." : `Salvar rascunho${dirtyCount ? ` (${dirtyCount})` : ""}`}
          </button>
        }
      />
      <PageBody>
        <div className="mx-auto max-w-[1320px] space-y-5 pb-24">
          <DecisionHeader
            total={total}
            decided={decidedCount}
            pending={pendingCount}
            treated={treatedCount}
            ignored={ignoradasCount}
          />

          {!detection && !loading && accounts.length === 0 && (
            <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
              <AlertCircle className="mt-0.5 h-4 w-4 flex-none" />
              <div>
                <p className="font-bold">Nenhum cruzamento concluído nesta sessão.</p>
                <p className="mt-0.5 text-[11px] text-amber-800">
                  Volte para{" "}
                  <Link to="/upload" className="underline">
                    Insumos
                  </Link>{" "}
                  e execute o cruzamento para listar as contas reais detectadas.
                </p>
              </div>
            </div>
          )}

          {error && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800">
              {error}
            </div>
          )}

          {savedAt && !error && (
            <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-800">
              <CheckCircle2 className="h-4 w-4" />
              Tratamentos salvos ({new Date(savedAt).toLocaleTimeString("pt-BR")}).
            </div>
          )}

          <section className="rounded-xl border border-blue-100 bg-white px-5 py-4 shadow-[0_2px_8px_rgba(15,23,42,0.04)]">
            <div className="flex items-start gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-50 text-blue-700 ring-1 ring-blue-100">
                <Sparkles className="h-4 w-4" />
              </div>
              <div>
                <h2 className="text-sm font-bold text-slate-900">
                  Decisão assistida por conta nova.
                </h2>
                <p className="mt-0.5 text-[11px] text-slate-500">
                  O sistema sugere destino, grupo/bloco, motivo e confiança. Use a sugestão quando
                  fizer sentido ou revise manualmente quando não houver regra segura.
                </p>
              </div>
            </div>
          </section>

          <div className="space-y-4">
            {loading && (
              <div className="rounded-xl border border-slate-200 bg-white py-10 text-center text-xs text-slate-500">
                Carregando contas do cruzamento...
              </div>
            )}
            {!loading && pendentes.length === 0 && (
              <div className="rounded-xl border border-slate-200 bg-white py-10 text-center text-xs text-slate-500">
                Nenhuma conta pendente neste balancete.
              </div>
            )}
            {!loading &&
              pendentes.map((account) => (
                <AccountDecisionCard
                  key={account.account}
                  account={account}
                  draft={drafts[account.account]}
                  expanded={expanded === account.account}
                  onExpand={() => setExpanded((current) => (current === account.account ? null : account.account))}
                  groupOptions={groupOptions}
                  onPatch={(patch) => updateDraft(account.account, patch)}
                />
              ))}
          </div>
        </div>

        <div className="sticky bottom-4 z-40 mx-auto max-w-[1320px] rounded-xl border border-slate-200 bg-white/95 px-5 py-3 shadow-[0_18px_48px_rgba(15,23,42,0.18)] backdrop-blur">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-sm font-bold text-slate-900">
                {decidedCount} de {total} contas decididas
              </p>
              <p className="mt-0.5 text-[11px] text-slate-500">
                Use sugestões, edite manualmente ou ignore cada conta antes da Simulação Final.
              </p>
            </div>
            <div className="flex items-center gap-2">
              {!allHandled && (
                <span className="inline-flex items-center gap-2 rounded-lg border border-dashed border-slate-200 bg-slate-50 px-4 py-2 text-sm font-medium text-slate-500">
                  <Lock className="h-4 w-4" /> {pendingCount} pendente(s)
                </span>
              )}
              <button
                onClick={openConclusion}
                disabled={!allHandled || saving}
                className="inline-flex items-center gap-2 rounded-lg bg-primary px-5 py-2.5 text-sm font-bold text-white shadow-[0_10px_24px_rgba(29,78,216,0.25)] transition-colors hover:bg-primary-deep disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:shadow-none"
              >
                Concluir tratamentos
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>

        {confirmOpen && (
          <ConfirmModal
            saving={saving}
            opening={openingSimulation}
            onCancel={() => setConfirmOpen(false)}
            onConfirm={confirmAndGo}
          />
        )}
      </PageBody>
    </AppShell>
  );
}

function DecisionHeader({
  total,
  decided,
  pending,
  treated,
  ignored,
}: {
  total: number;
  decided: number;
  pending: number;
  treated: number;
  ignored: number;
}) {
  const progress = total ? Math.round((decided / total) * 100) : 0;
  return (
    <section className="grid grid-cols-1 gap-3 md:grid-cols-5">
      {[
        { label: "Contas novas", value: total, note: "identificadas no cruzamento" },
        { label: "Decididas", value: decided, note: `${progress}% do tratamento` },
        { label: "Pendentes", value: pending, note: "aguardando decisão" },
        { label: "Tratadas", value: treated, note: "destino fiscal definido" },
        { label: "Ignoradas", value: ignored, note: "fora do tratamento fiscal" },
      ].map((card) => (
        <div key={card.label} className="rounded-lg border border-slate-200 bg-white px-4 py-3">
          <p className="font-mono text-[9px] font-bold uppercase tracking-widest text-slate-400">
            {card.label}
          </p>
          <p className="mt-1 font-mono text-2xl font-bold tabular-nums text-slate-900">
            {Number(card.value).toLocaleString("pt-BR")}
          </p>
          <p className="text-[11px] text-slate-500">{card.note}</p>
        </div>
      ))}
    </section>
  );
}

function AccountDecisionCard({
  account,
  draft,
  expanded,
  onExpand,
  onPatch,
  groupOptions,
}: {
  account: PendingAccount;
  draft?: Draft;
  expanded: boolean;
  onExpand: () => void;
  groupOptions: GroupOption[];
  onPatch: (patch: Partial<Draft>) => void;
}) {
  const suggestion = buildSuggestion(account);
  const destination = draft?.destination ?? "";
  const groupChoices = groupChoicesFor(account, destination, groupOptions);
  const status =
    destination === "Ignorar" ? "Ignorada" : destination ? `Destino: ${destination}` : "Aguardando decisão";
  const statusTone: "success" | "info" | "neutral" =
    destination === "Ignorar" ? "success" : destination ? "info" : "neutral";

  return (
    <article className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-[0_8px_22px_rgba(15,23,42,0.05)]">
      <div className="grid grid-cols-1 gap-0 bg-slate-50/70 md:grid-cols-[1.2fr_1.2fr_0.7fr_1fr]">
        <Fact label="Conta contábil" value={account.account} mono />
        <Fact label="Descrição" value={account.description ?? "-"} />
        <Fact label="Saldo atual" value={formatMoney(account.balance)} strong />
        <Fact label="Origem" value={originLabel(account)} />
      </div>

      <div className="p-4">
        <div className="rounded-lg border border-amber-200 bg-amber-50/70 p-4">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-[0.9fr_1.8fr]">
            <div>
              <p className="font-mono text-[9px] font-bold uppercase tracking-widest text-amber-600">
                Sugestão do sistema
              </p>
              <p className="mt-1 text-base font-bold text-slate-900">{suggestion.title}</p>
              <p className="text-[11px] text-slate-600">{suggestion.subtitle}</p>
              <p className="mt-1 text-[11px] text-slate-500">
                Possíveis destinos: {suggestion.possible.join(", ")}
              </p>
            </div>
            <div className="flex items-start gap-3 text-[12px] text-slate-600">
              <span className="rounded-full bg-white px-2 py-0.5 font-mono text-[9px] font-bold uppercase tracking-widest text-slate-500 ring-1 ring-amber-200">
                {suggestion.confidence}
              </span>
              <p>{suggestion.reason}</p>
            </div>
          </div>
        </div>

        {expanded && (
          <div className="mt-3 grid grid-cols-1 gap-3 rounded-lg border border-slate-200 bg-slate-50 p-3 md:grid-cols-[180px_1fr_1.5fr]">
            <label className="text-[11px] font-bold text-slate-600">
              Destino
              <select
                value={destination}
                onChange={(e) => {
                  const next = e.target.value as OperationalDestination | "";
                  onPatch({
                    destination: next,
                    group: next ? defaultGroupFor(account, next, groupOptions) : "",
                    manual: true,
                  });
                }}
                className="mt-1 h-9 w-full rounded-lg border border-slate-200 bg-white px-2 text-xs focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
              >
                <option value="">Selecionar...</option>
                {DESTINATIONS.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-[11px] font-bold text-slate-600">
              Grupo / bloco
              {NEEDS_GROUP.includes(destination as OperationalDestination) ? (
                <select
                  value={draft?.group ?? ""}
                  onChange={(e) => onPatch({ group: e.target.value, manual: true })}
                  className="mt-1 h-9 w-full rounded-lg border border-slate-200 bg-white px-2 text-xs focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
                >
                  <option value="">
                    {groupChoices.length ? "Selecionar grupo sugerido..." : "Sem sugestão disponível"}
                  </option>
                  {groupChoices.map((item) => (
                    <option key={`${item.destination}-${item.code}`} value={item.code}>
                      {item.code}{item.name ? ` · ${item.name}` : ""}
                    </option>
                  ))}
                </select>
              ) : (
                <input
                  value=""
                  disabled
                  placeholder="Não aplicável"
                  className="mt-1 h-9 w-full rounded-lg border border-slate-200 bg-slate-100 px-2 text-xs text-slate-400"
                />
              )}
              {NEEDS_GROUP.includes(destination as OperationalDestination) && (
                <p className="mt-1 text-[10px] font-medium text-slate-400">
                  {groupChoices.length
                    ? `${groupChoices.length} sugestão(ões) disponíveis`
                    : "Escolha o destino e revise quando não houver grupo seguro."}
                </p>
              )}
            </label>
            <label className="text-[11px] font-bold text-slate-600">
              Motivo / observação
              <input
                value={draft?.notes ?? ""}
                onChange={(e) => onPatch({ notes: e.target.value, manual: true })}
                placeholder="Opcional"
                className="mt-1 h-9 w-full rounded-lg border border-slate-200 bg-white px-2 text-xs focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
              />
            </label>
          </div>
        )}

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => {
                onPatch({ destination: "", manual: true, notes: draft?.notes || "Revisar manualmente" });
                onExpand();
              }}
              className="inline-flex items-center gap-2 rounded-md bg-primary px-3 py-2 text-[11px] font-bold text-white shadow-[0_10px_24px_rgba(29,78,216,0.25)] hover:bg-primary-deep"
            >
              <FileQuestion className="h-3.5 w-3.5" />
              Revisar manualmente
            </button>
            <button
              type="button"
              onClick={onExpand}
              className="inline-flex items-center gap-2 rounded-md border border-slate-200 bg-white px-3 py-2 text-[11px] font-bold text-slate-800 hover:border-primary/40"
            >
              <ClipboardCheck className="h-3.5 w-3.5" />
              Escolher destino
            </button>
            <button
              type="button"
              onClick={() =>
                onPatch({
                  destination: "Ignorar",
                  manual: false,
                  notes: draft?.notes || "Conta ignorada no tratamento fiscal",
                })
              }
              className="inline-flex items-center gap-2 rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-[11px] font-bold text-rose-700 hover:bg-rose-100"
            >
              <Ban className="h-3.5 w-3.5" />
              Ignorar conta
            </button>
          </div>
          <StatusChip tone={statusTone} className="font-mono text-[9px] uppercase tracking-widest">
            {status}
          </StatusChip>
        </div>
      </div>
    </article>
  );
}

function Fact({
  label,
  value,
  mono = false,
  strong = false,
}: {
  label: string;
  value: string;
  mono?: boolean;
  strong?: boolean;
}) {
  return (
    <div className="border-b border-slate-200 px-4 py-3 md:border-b-0 md:border-r md:last:border-r-0">
      <p className="font-mono text-[9px] font-bold uppercase tracking-widest text-slate-400">{label}</p>
      <p
        className={`mt-1 truncate text-xs ${mono ? "font-mono" : ""} ${
          strong ? "font-bold text-slate-950" : "font-semibold text-slate-800"
        }`}
        title={value}
      >
        {value}
      </p>
    </div>
  );
}

function ConfirmModal({
  saving,
  opening,
  onCancel,
  onConfirm,
}: {
  saving: boolean;
  opening: boolean;
  onCancel: () => void;
  onConfirm: () => void | Promise<void>;
}) {
  const busy = saving || opening;
  if (typeof document === "undefined") return null;
  return createPortal(
    <div className="fixed inset-0 z-[9999] bg-slate-950/28 px-4 pt-6 backdrop-blur-[2px]">
      <div className="mx-auto w-full max-w-[760px] overflow-hidden rounded-xl border border-blue-100 bg-white shadow-[0_22px_70px_rgba(15,23,42,0.28)] ring-1 ring-white/80">
        <div className="h-1 bg-blue-600" />
        <div className="flex items-start justify-between gap-4 border-b border-slate-100 bg-[linear-gradient(180deg,#F8FBFF_0%,#FFFFFF_100%)] px-5 py-4">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 flex-none items-center justify-center rounded-lg bg-blue-600 text-white shadow-[0_10px_22px_rgba(29,78,216,0.22)]">
              <CheckCircle2 className="h-4 w-4" />
            </div>
            <div>
              <p className="font-mono text-[9px] font-bold uppercase tracking-[0.22em] text-blue-700">
                Confirmação do tratamento
              </p>
              <h2 className="mt-1 text-base font-bold text-slate-900">
                Você confirma os tratamentos definidos para as contas novas?
              </h2>
              <p className="mt-1 text-xs text-slate-500">
                As decisões serão salvas antes de abrir a Simulação Final.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onCancel}
            disabled={busy}
            className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-700 disabled:opacity-50"
            aria-label="Fechar"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="px-5 py-4">
          <div className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-3">
            <p className="text-sm leading-relaxed text-slate-700">
              Ao confirmar, vamos salvar as decisões e abrir a tela de Simulação Final.
            </p>
            <p className="mt-1 text-xs leading-relaxed text-slate-500">
              O reprocessamento ainda não inicia aqui. Ele só começa quando você clicar em
              Executar Simulação Final.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 bg-slate-50/70 px-5 py-4">
          <p className="text-[11px] font-medium text-slate-500">
            Conferência final antes da reanálise.
          </p>
          <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onCancel}
            disabled={busy}
            className="rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:border-slate-300 disabled:opacity-50"
          >
            Cancelar
          </button>
          <button
            type="button"
            onClick={() => void onConfirm()}
            disabled={busy}
            className="inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-bold text-white hover:bg-primary-deep disabled:opacity-50"
          >
            {busy && <Loader2 className="h-4 w-4 animate-spin" />}
            {opening ? "Abrindo simulação..." : saving ? "Salvando..." : "Confirmar"}
          </button>
          </div>
        </div>
      </div>
    </div>,
    document.body,
  );
}

function buildSuggestion(account: PendingAccount) {
  const suggested = normalizeSuggested(account.suggested_destinations);
  const safe = suggested.filter((item) => item !== "Ignorar");
  if (safe.length === 1) {
    const group = groupSuggestionFor(account, safe[0]);
    return {
      title: `Sugerir ${safe[0]}`,
      subtitle: group ? `Grupo/bloco sugerido: ${group}` : "Grupo/bloco sugerido pelo cruzamento",
      possible: [...safe, "Ignorar"],
      confidence: "Média",
      reason: `A conta tem aderência inicial com ${safe[0]}, mas a decisão final continua editável.`,
    };
  }
  return {
    title: "Revisar manualmente",
    subtitle: "Grupo/bloco: sem grupo automático",
    possible: ["LALUR", "Lead", "ISS", "Ignorar"],
    confidence: "Baixa",
    reason:
      "Conta de resultado tipo A. O destino fiscal depende do parecer/critério de tratamento; não há regra automática segura.",
  };
}

async function loadGroupOptions(sessionId: string): Promise<GroupOption[]> {
  const options: GroupOption[] = [];
  try {
    const payload = (await api.leadGroups(sessionId)) as {
      groups?: Array<{ code?: string; name?: string }>;
    };
    for (const group of payload.groups ?? []) {
      if (!group.code) continue;
      options.push({ code: String(group.code), name: group.name, destination: "Lead" });
    }
  } catch {
    // Se o Flask ainda nao tiver catalogo disponivel, a tela continua funcionando.
  }
  if (!options.some((item) => item.destination === "Lead")) {
    options.push(...LEAD_GROUP_FALLBACK);
  }

  try {
    const lalur = await api.sheet(sessionId, "LALUR");
    const seen = new Set(options.map((item) => `LALUR:${item.code}`));
    for (const row of lalur.rows ?? []) {
      const values = Object.values(row);
      const code = values
        .map((value) => cellText(value))
        .find((value) => /^\d{6,}$/.test(value.replace(/\D/g, "")));
      const name = values
        .map((value) => cellText(value))
        .find((value) => value && !/^\d{6,}$/.test(value.replace(/\D/g, "")) && value.length > 4);
      if (!code) continue;
      const clean = code.replace(/\D/g, "");
      if (seen.has(`LALUR:${clean}`)) continue;
      seen.add(`LALUR:${clean}`);
      options.push({ code: clean, name, destination: "LALUR" });
    }
  } catch {
    // LALUR pode estar indisponivel antes da simulacao; nesse caso nao inventa grupo.
  }

  return options;
}

function groupSuggestionFor(account: PendingAccount, destination: OperationalDestination | "") {
  if (!destination || destination === "Ignorar") return "";
  const grouped = account.group_suggestions ?? {};
  if (typeof grouped[destination] === "string" && grouped[destination]) return grouped[destination];
  if (destination === "Lead") return account.lead_group_suggestion ?? "";
  if (destination === "ISS") return account.iss_group_suggestion ?? "";
  if (destination === "LALUR") return account.lalur_group_suggestion ?? "";
  return "";
}

function defaultGroupFor(
  account: PendingAccount,
  destination: OperationalDestination | "",
  options: GroupOption[],
) {
  if (!destination || destination === "Ignorar" || destination === "ISS") return "";
  return groupSuggestionFor(account, destination) || groupChoicesFor(account, destination, options)[0]?.code || "";
}

function groupChoicesFor(
  account: PendingAccount,
  destination: OperationalDestination | "",
  options: GroupOption[],
) {
  if (!destination || destination === "Ignorar" || destination === "ISS") return [];
  const exact = groupSuggestionFor(account, destination);
  const accountDigits = String(account.account ?? "").replace(/\D/g, "");
  const byDestination = options.filter((item) => item.destination === destination);
  const ranked = byDestination
    .map((item) => ({
      item,
      score:
        item.code === exact
          ? 100
          : accountDigits && item.code.startsWith(accountDigits.slice(0, 5))
            ? 80
            : accountDigits && item.code.startsWith(accountDigits.slice(0, 4))
              ? 70
              : accountDigits && item.code.startsWith(accountDigits.slice(0, 3))
                ? 60
                : accountDigits && item.code.startsWith(accountDigits.slice(0, 2))
                  ? 20
                  : 0,
    }))
    .filter((entry) => entry.score > 0 || destination === "Lead")
    .sort((a, b) => b.score - a.score || a.item.code.localeCompare(b.item.code))
    .map((entry) => entry.item);

  const fallback = exact && !ranked.some((item) => item.code === exact)
    ? [{ code: exact, destination: destination as "Lead" | "LALUR" }, ...ranked]
    : ranked;
  return fallback.slice(0, destination === "Lead" ? 12 : 20);
}

function cellText(value: unknown) {
  if (value == null) return "";
  if (typeof value === "object" && "value" in value) return cellText((value as { value?: unknown }).value);
  return String(value).trim();
}

function scrollTreatmentTop() {
  if (typeof window === "undefined") return;
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function normalizeSuggested(value: unknown): OperationalDestination[] {
  const raw = Array.isArray(value) ? value : [];
  const mapped = raw
    .map((item) => String(item).toUpperCase())
    .map((item) => (item === "LEAD" ? "Lead" : item === "LALUR" ? "LALUR" : item === "ISS" ? "ISS" : ""))
    .filter(Boolean) as OperationalDestination[];
  return Array.from(new Set(mapped));
}

function originLabel(account: PendingAccount) {
  const sheet = account.sheet_name ? String(account.sheet_name) : "Balancete";
  const row = account.row_number ? `linha ${account.row_number}` : "linha não informada";
  const type = account.account_type ? `Tipo ${account.account_type}` : "tipo não informado";
  return `${sheet} · ${row} · ${type}`;
}

function formatMoney(value: unknown) {
  if (typeof value === "number") {
    return value.toLocaleString("pt-BR", {
      style: "currency",
      currency: "BRL",
      minimumFractionDigits: 2,
    });
  }
  if (value == null || value === "") return "-";
  const n = Number(value);
  if (Number.isFinite(n)) {
    return n.toLocaleString("pt-BR", {
      style: "currency",
      currency: "BRL",
      minimumFractionDigits: 2,
    });
  }
  return String(value);
}
