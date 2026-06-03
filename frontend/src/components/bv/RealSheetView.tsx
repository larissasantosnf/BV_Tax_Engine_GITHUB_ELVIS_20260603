import { useEffect, useState, type ComponentType, type ReactNode } from "react";
import { FileSpreadsheet, AlertCircle, Loader2, Wrench } from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { StatusChip } from "@/components/bv/Badges";
import { SheetTable } from "@/components/bv/SheetTable";
import { api, type SheetPayload } from "@/lib/flask-api";
import { useSession } from "@/lib/session-context";
import { findBlueprint } from "@/lib/sheet-blueprints";

export interface WithRealSheetOptions {
  subtitle?: string;
  technical?: boolean;
  renderTechnicalViewer?: boolean;
}

interface RealSheetViewProps {
  name: string;
  payload: SheetPayload;
  options?: WithRealSheetOptions;
}

export function RealSheetView({ name, payload, options }: RealSheetViewProps) {
  const blueprint = findBlueprint(name);
  const status = (payload.status ?? "").toString().toUpperCase();
  const tone =
    status === "SIMULATED" || status === "OK"
      ? "success"
      : status === "PARTIAL" || status === "ALERT" || status === "NOK"
        ? "danger"
        : "neutral";

  const technical = !!options?.technical && !blueprint;
  const headerSubtitle =
    options?.subtitle ??
    blueprint?.subtitle ??
    (technical
      ? `Visual técnico — sheet ${name} sem layout específico`
      : `Sheet ${name} — dados reais do motor`);

  return (
    <AppShell>
      <CorporateHeader
        subtitle={payload.subtitle ?? headerSubtitle}
        back={{ to: "/dashboard", label: "Fechar sheet" }}
      />
      <PageBody>
        <SectionCard
          icon={technical ? <Wrench className="h-4 w-4" /> : <FileSpreadsheet className="h-4 w-4" />}
          title={(payload.title ?? blueprint?.title ?? name).toString().toUpperCase()}
          description={
            blueprint
              ? "Colunas reordenadas pelo blueprint. Dados reais; fórmula em tooltip; ALT/CALC por metadado."
              : "Dados reais de /sheets/:name. Valor visível = display_value/value; fórmula em tooltip."
          }
          actions={
            <div className="flex items-center gap-2">
              {technical && (
                <span className="rounded-sm bg-muted px-2 py-0.5 text-[9px] font-bold uppercase tracking-wider text-muted-foreground">
                  Visual técnico
                </span>
              )}
              <StatusChip tone={tone}>{status || "—"}</StatusChip>
            </div>
          }
          noPadding
        >
          <SheetTable name={name} payload={payload} showExtraColumnsNotice />
        </SectionCard>

        {payload.alerts && payload.alerts.length > 0 && (
          <SectionCard
            icon={<AlertCircle className="h-4 w-4" />}
            title="ALERTAS DA SHEET"
            description="Alertas emitidos pelo motor durante a simulação."
          >
            <ul className="space-y-1.5 text-xs">
              {payload.alerts.map((a, i) => (
                <li key={i} className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-amber-900">
                  <div className="font-medium">{a.title ?? a.label ?? "Alerta"}</div>
                  {a.detail && <div className="opacity-80">{a.detail}</div>}
                </li>
              ))}
            </ul>
          </SectionCard>
        )}
      </PageBody>
    </AppShell>
  );
}

/**
 * Hook genérico: carrega payload real do /sheets/:name. Para uso por telas
 * "bonitas" (LAIR/LEAD/LALUR) que renderizam visual próprio em cima dos
 * dados reais. Não cai em mock automaticamente: cabe à tela tratar isso.
 */
export function useRealSheet(name: string) {
  const { ensureSession } = useSession();
  const [payload, setPayload] = useState<SheetPayload | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const controller = new AbortController();
    const timeout = window.setTimeout(() => {
      controller.abort();
    }, 45000);
    (async () => {
      try {
        const sid = await ensureSession();
        const p = await api.sheet(sid, name, controller.signal);
        if (!cancelled) setPayload(p);
      } catch (e) {
        if (!cancelled) {
          const msg = e instanceof Error ? e.message : String(e);
          setError(
            /abort/i.test(msg)
              ? `A sheet ${name} demorou mais de 45s para carregar. O motor pode ainda estar calculando; tente abrir novamente em alguns segundos.`
              : msg,
          );
        }
      } finally {
        window.clearTimeout(timeout);
        if (!cancelled) setLoaded(true);
      }
    })();
    return () => {
      cancelled = true;
      window.clearTimeout(timeout);
      controller.abort();
    };
  }, [ensureSession, name]);

  return { payload, loaded, error };
}

/**
 * Estados padronizados para telas bonitas: loader / vazio / erro.
 * Quando há dados, chama `render(payload)`.
 */
export function RealSheetGate({
  name,
  render,
}: {
  name: string;
  render: (payload: SheetPayload) => ReactNode;
}) {
  const { payload, loaded, error } = useRealSheet(name);

  if (!loaded) {
    return (
      <AppShell>
        <CorporateHeader subtitle={`Carregando sheet ${name}…`} />
        <PageBody>
          <div className="flex items-center justify-center gap-2 py-16 text-xs text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" /> Buscando dados reais do backend…
          </div>
        </PageBody>
      </AppShell>
    );
  }

  const rows = (payload?.rows ?? []) as unknown[];
  const cells = (payload?.cells ?? []) as unknown[];
  if (payload && (rows.length > 0 || cells.length > 0)) {
    return <>{render(payload)}</>;
  }

  return (
    <AppShell>
      <CorporateHeader
        subtitle={`Sem dados reais para a sheet ${name}`}
        back={{ to: "/simulacao", label: "Voltar para simulação" }}
      />
      <PageBody>
        <SectionCard
          icon={<AlertCircle className="h-4 w-4" />}
          title={`SEM DADOS REAIS — ${name}`}
          description="Rode a simulação ou confira o endpoint da sheet."
        >
          <div className="space-y-2 text-xs">
            <div className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-amber-900">
              <div className="font-semibold">GET /api/sessions/:id/sheets/{name}</div>
              <div className="opacity-80">
                {error
                  ? `Erro do backend: ${error}`
                  : "Resposta vazia. A sheet ainda não foi simulada ou não existe nesta sessão."}
              </div>
            </div>
            <a
              href="/simulacao"
              className="inline-block rounded-md border border-border bg-white px-3 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-foreground hover:bg-muted"
            >
              Ir para /simulacao
            </a>
          </div>
        </SectionCard>
      </PageBody>
    </AppShell>
  );
}

/**
 * Wrapper para sheets "técnicas" (sem layout próprio): usa RealSheetView
 * (tabela genérica). Mantém o comportamento legado das outras rotas.
 */
export function withRealSheet<P extends object>(
  sheetName: string,
  Legacy: ComponentType<P & { payload?: SheetPayload }>,
  options: WithRealSheetOptions = {},
) {
  return function Wrapped(props: P) {
    const realTable = options.technical || options.renderTechnicalViewer;
    return (
      <RealSheetGate
        name={sheetName}
        render={(payload) => (
          realTable ? (
            <RealSheetView name={sheetName} payload={payload} options={options} />
          ) : (
            <Legacy {...props} payload={payload} />
          )
        )}
      />
    );
  };
}
