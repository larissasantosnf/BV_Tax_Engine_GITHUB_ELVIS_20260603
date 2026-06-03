import { createFileRoute } from "@tanstack/react-router";
import { withRealSheet } from "@/components/bv/RealSheetView";
import { Repeat, Info } from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { cessaoHeader, cessaoRows, cessaoTotal } from "@/lib/mock-data";

export const Route = createFileRoute("/sheets/cessao")({
  head: () => ({ meta: [{ title: "Cessão — BV Tax Engine" }] }),
  component: withRealSheet("Cessão", Cessao, { technical: true }),
});

const HEADS = ["DT.CESSÃO","CONTRATO","NOME DO CLIENTE","PRODUTO","ÁREA","DT.INÍCIO","DT.VENCIMENTO","CNPJ","DT.TRANSF.","VALOR","RECUPERAÇÃO","HAIRCUT"];

function Cessao() {
  return (
    <AppShell>
      <CorporateHeader subtitle={`${cessaoHeader.titulo} — data-base ${cessaoHeader.dataBase}`} back={{ to: "/dashboard", label: "Fechar sheet" }} />
      <PageBody>
        <div className="mb-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div className="rounded-lg border border-border bg-surface px-3 py-2.5 shadow-[var(--shadow-card)]">
            <div className="text-[10px] uppercase tracking-wider text-muted-foreground">Empresa</div>
            <div className="mt-1 text-xs font-medium text-foreground">{cessaoHeader.empresa}</div>
          </div>
          <div className="rounded-lg border border-border bg-surface px-3 py-2.5 shadow-[var(--shadow-card)]">
            <div className="text-[10px] uppercase tracking-wider text-muted-foreground">Data-base</div>
            <div className="mt-1 font-mono text-base font-bold tabular-nums text-foreground">{cessaoHeader.dataBase}</div>
          </div>
          <div className="rounded-lg border border-primary/30 bg-primary-soft/40 px-3 py-2.5">
            <div className="text-[10px] uppercase tracking-wider text-primary-deep">{cessaoHeader.obs}</div>
            <div className="mt-1 font-mono text-base font-bold tabular-nums text-primary-deep">{cessaoHeader.haircutTotal}</div>
          </div>
        </div>

        <SectionCard icon={<Repeat className="h-4 w-4" />} title="CONTROLE DE DEDUÇÃO DAS PERDAS COM CESSÃO — WO" description="Contratos cedidos e haircut PIS/COFINS." noPadding>
          <div className="overflow-x-auto">
            <table className="bv-table min-w-[1200px]">
              <thead><tr>{HEADS.map((h,i) => <th key={h} data-align={i>=9 ? "right" : undefined}>{h}</th>)}</tr></thead>
              <tbody>
                {cessaoRows.map((r,i) => (
                  <tr key={i}>
                    <td className="code">{r.dtCessao}</td>
                    <td>{r.contrato}</td>
                    <td>{r.cliente}</td>
                    <td>{r.produto}</td>
                    <td>{r.area}</td>
                    <td className="code">{r.dtInicio}</td>
                    <td className="code">{r.dtVencimento}</td>
                    <td className="code">{r.cnpj}</td>
                    <td className="code">{r.dtTransf}</td>
                    <td className="num">{r.valor}</td>
                    <td className="num">{r.recuperacao}</td>
                    <td className="num font-semibold">{r.haircut}</td>
                  </tr>
                ))}
                <tr className="is-total">
                  <td colSpan={9} className="font-bold uppercase tracking-wider">TOTAL</td>
                  <td className="num font-bold">{cessaoTotal.valor}</td>
                  <td className="num font-bold">{cessaoTotal.recuperacao}</td>
                  <td className="num font-bold">{cessaoTotal.haircut}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </SectionCard>

        <div className="mt-4 flex items-center gap-2 rounded-lg border border-border bg-muted/30 px-3 py-2 text-[11px] text-muted-foreground">
          <Info className="h-3.5 w-3.5" /> Haircut = Valor cedido − Recuperação. Deduzido na base do PIS / COFINS.
        </div>
      </PageBody>
    </AppShell>
  );
}
