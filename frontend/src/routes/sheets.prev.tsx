import { createFileRoute } from "@tanstack/react-router";
import { withRealSheet } from "@/components/bv/RealSheetView";
import { Wallet, ShieldCheck } from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { prevHeader, prevMeses, prevTotais } from "@/lib/mock-data";

export const Route = createFileRoute("/sheets/prev")({
  head: () => ({ meta: [{ title: "PREV — BV Tax Engine" }] }),
  component: withRealSheet("PREV", PREV, { technical: true }),
});

function PREV() {
  return (
    <AppShell>
      <CorporateHeader subtitle={prevHeader.titulo} back={{ to: "/dashboard", label: "Fechar sheet" }} />
      <PageBody>
        <div className="grid grid-cols-1 gap-5 xl:grid-cols-[1.4fr_1fr]">
          <SectionCard icon={<Wallet className="h-4 w-4" />} title="APURAÇÃO DO LIMITE DE DEDUÇÃO" description={prevHeader.empresa} noPadding>
            <div className="overflow-x-auto">
              <table className="bv-table">
                <thead><tr><th>Competência</th><th data-align="right">Total Remuneração Optante</th><th data-align="right">Limite (20%)</th></tr></thead>
                <tbody>
                  {prevMeses.map((m) => (
                    <tr key={m.mes}><td className="font-medium text-foreground">{m.mes}</td><td className="num">{m.remun}</td><td className="num">{m.limite}</td></tr>
                  ))}
                  <tr className="is-total"><td className="font-bold uppercase tracking-wider">Total</td><td className="num font-bold">{prevTotais.remun}</td><td className="num font-bold">{prevTotais.limite}</td></tr>
                </tbody>
              </table>
            </div>
          </SectionCard>
          <div className="space-y-4">
            <SectionCard icon={<ShieldCheck className="h-4 w-4" />} title="DESPESA CONTÁBIL" description="Conta COSIF de previdência complementar.">
              <div className="space-y-3">
                <div className="rounded-lg border border-border bg-muted/30 px-4 py-3">
                  <div className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">Conta COSIF</div>
                  <div className="mt-1 font-mono text-xs text-foreground break-all">{prevTotais.despConta}</div>
                  <div className="mt-2 text-xs text-foreground">{prevTotais.despDesc}</div>
                  <div className="mt-2 font-mono text-lg font-bold text-foreground tabular-nums">{prevTotais.despValor}</div>
                </div>
                <div className="rounded-lg border border-success/30 bg-success-soft/40 px-4 py-3">
                  <div className="font-mono text-[10px] uppercase tracking-wider text-success">Excesso a adicionar (LALUR)</div>
                  <div className="mt-1 font-mono text-2xl font-bold text-success tabular-nums">{prevTotais.excesso}</div>
                  <div className="mt-1 text-[11px] text-muted-foreground">Despesa dentro do limite — sem adição.</div>
                </div>
              </div>
            </SectionCard>
          </div>
        </div>
      </PageBody>
    </AppShell>
  );
}
