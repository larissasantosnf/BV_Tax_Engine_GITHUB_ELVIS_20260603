import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useMemo, useState } from "react";
import {
  Network,
  Search,
  Filter,
  CheckCircle2,
  AlertCircle,
  Sparkles,
  Loader2,
} from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { api, type ReferenceAccount } from "@/lib/flask-api";
import { useSession } from "@/lib/session-context";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/plano-contas")({
  head: () => ({ meta: [{ title: "Plano de Contas — BV Tax Engine" }] }),
  component: PlanoContas,
});

type Filtro = "all" | "novas" | "ignoradas" | "tratadas" | "pendentes";

function PlanoContas() {
  const { ensureSession } = useSession();
  const [q, setQ] = useState("");
  const [filter, setFilter] = useState<Filtro>("all");
  const [accounts, setAccounts] = useState<ReferenceAccount[] | null>(null);
  const [planoCount, setPlanoCount] = useState<number>(0);
  const [ignoredCount, setIgnoredCount] = useState<number>(0);
  const [previewCount, setPreviewCount] = useState<number>(0);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const sid = await ensureSession();
        const refs = await api.references(sid);
        if (cancelled) return;
        const plano = refs.plano ?? refs.accounts ?? [];
        const ignored = (refs.ignored ?? []).map((r) => ({ ...r, ignored: true }));
        // Junta plano + ignoradas (sem duplicar pela conta)
        const seen = new Set<string>();
        const merged: ReferenceAccount[] = [];
        for (const r of [...plano, ...ignored]) {
          const k = String(r.account ?? r.cosif ?? r.code ?? "");
          if (k && seen.has(k)) continue;
          if (k) seen.add(k);
          merged.push(r);
        }
        setAccounts(merged);
        setPlanoCount(refs.planoCount ?? plano.length);
        setIgnoredCount(refs.ignoredCount ?? ignored.length);
        setPreviewCount(merged.length);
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

  const rows = useMemo(() => {
    const list = accounts ?? [];
    return list.filter((r) => {
      const dest = (r.destination ?? r.treatment ?? "").toString();
      const isNew = !!r.is_new;
      const isIgn = r.ignored || dest === "Ignorar";
      const status = (r.status ?? "").toString().toLowerCase();
      if (filter === "novas" && !isNew) return false;
      if (filter === "ignoradas" && !isIgn) return false;
      if (filter === "tratadas" && status !== "tratado") return false;
      if (filter === "pendentes" && status !== "pendente") return false;
      if (!q) return true;
      const s = q.toLowerCase();
      const conta = (r.account ?? r.cosif ?? r.code ?? "").toString().toLowerCase();
      const desc = (r.description ?? r.desc ?? "").toString().toLowerCase();
      return conta.includes(s) || desc.includes(s);
    });
  }, [accounts, q, filter]);

  return (
    <AppShell>
      <CorporateHeader
        subtitle="Plano de contas COSIF — dados reais do backend (/references)"
        periodo="2026"
      />
      <PageBody>
        <SectionCard
          title="PLANO DE CONTAS"
          icon={<Network className="h-4 w-4" />}
          description={`Lista vinda de GET /api/sessions/:id/references — preview ${previewCount} de ${planoCount + ignoredCount} contas (plano ${planoCount} + ignoradas ${ignoredCount}). Sem leitura de XLSX no frontend.`}
          actions={
            <div className="relative">
              <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <input
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Buscar conta ou descrição"
                className="h-9 w-72 rounded-sm border border-slate-200 bg-white pl-8 pr-3 text-sm text-slate-900 outline-none transition-colors focus:border-slate-900 placeholder:text-slate-400"
              />
            </div>
          }
          noPadding
        >
          <div className="flex flex-wrap items-center gap-2 border-b border-border bg-white px-5 py-3 text-xs">
            <Filter className="h-3.5 w-3.5 text-slate-400" />
            {[
              { id: "all", label: "Todas" },
              { id: "novas", label: "Novas" },
              { id: "pendentes", label: "Pendentes" },
              { id: "tratadas", label: "Tratadas" },
              { id: "ignoradas", label: "Ignoradas" },
            ].map((f) => (
              <button
                key={f.id}
                onClick={() => setFilter(f.id as Filtro)}
                className={cn(
                  "rounded-lg px-3 py-1 font-medium text-xs transition-colors",
                  filter === f.id
                    ? "bg-primary text-primary-foreground"
                    : "border border-border bg-white text-slate-500 hover:bg-slate-50",
                )}
              >
                {f.label}
              </button>
            ))}
            <span className="ml-auto inline-flex items-center gap-2 text-slate-500">
              <span className="rounded-sm bg-amber-50 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-amber-800 ring-1 ring-amber-200">
                preview {previewCount} de {planoCount + ignoredCount}
              </span>
              <span className="text-slate-400">{rows.length} resultados</span>
            </span>
          </div>
          {error && (
            <div className="flex items-start gap-2 border-b border-red-200 bg-red-50 px-5 py-3 text-xs text-red-800">
              <AlertCircle className="mt-0.5 h-4 w-4 flex-none" />
              <div>
                <div className="font-medium">Falha ao carregar plano de contas</div>
                <div className="opacity-80">{error}</div>
              </div>
            </div>
          )}
          {loading ? (
            <div className="flex items-center justify-center gap-2 px-5 py-12 text-xs text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" /> Carregando plano de contas…
            </div>
          ) : rows.length === 0 ? (
            <div className="px-5 py-12 text-center text-xs text-muted-foreground">
              Nenhuma conta. Faça upload da base e do balancete em <span className="font-mono">/upload</span>.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="bv-table">
                <thead>
                  <tr>
                    <th>Conta COSIF</th>
                    <th>Descrição</th>
                    <th>Tipo</th>
                    <th data-align="right">Saldo</th>
                    <th>Tratamento</th>
                    <th data-align="center">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r, i) => {
                    const conta = r.account ?? r.cosif ?? r.code ?? "—";
                    const desc = r.description ?? r.desc ?? "—";
                    const tipo = r.type ?? r.group ?? "—";
                    const saldo = r.saldo ?? r.balance ?? "—";
                    const dest = r.destination ?? r.treatment ?? "—";
                    const isNew = !!r.is_new;
                    const status = (r.status ?? "").toString().toLowerCase();
                    const ign = r.ignored || dest === "Ignorar";
                    return (
                      <tr key={`${conta}-${i}`}>
                        <td className="code">
                          <div className="flex items-center gap-2">
                            {isNew && (
                              <span className="inline-flex items-center gap-1 rounded-sm border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider text-amber-700">
                                <Sparkles className="h-2.5 w-2.5" /> Nova
                              </span>
                            )}
                            {String(conta)}
                          </div>
                        </td>
                        <td className="font-medium text-slate-900">{String(desc)}</td>
                        <td>{String(tipo)}</td>
                        <td className="num">{String(saldo)}</td>
                        <td>
                          <span
                            className={cn(
                              "inline-flex items-center rounded-md border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider",
                              ign
                                ? "border-slate-200 bg-slate-50 text-slate-600"
                                : "border-blue-200 bg-blue-50 text-blue-700",
                            )}
                          >
                            {String(dest)}
                          </span>
                        </td>
                        <td data-align="center">
                          {status === "tratado" ? (
                            <span className="inline-flex items-center gap-1.5 rounded-sm border border-blue-200 bg-blue-50 px-2 py-1 text-[10px] font-semibold uppercase tracking-wider text-blue-700">
                              <CheckCircle2 className="h-3 w-3" /> Tratado
                            </span>
                          ) : status === "pendente" ? (
                            <span className="inline-flex items-center gap-1.5 rounded-sm border border-rose-200 bg-rose-50 px-2 py-1 text-[10px] font-semibold uppercase tracking-wider text-rose-700">
                              <AlertCircle className="h-3 w-3" /> Pendente
                            </span>
                          ) : (
                            <span className="text-[10px] text-slate-400">—</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </SectionCard>
      </PageBody>
    </AppShell>
  );
}
