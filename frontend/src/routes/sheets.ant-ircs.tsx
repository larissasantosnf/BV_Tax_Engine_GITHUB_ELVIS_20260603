import { createFileRoute } from "@tanstack/react-router";
import { withRealSheet } from "@/components/bv/RealSheetView";
import { useState } from "react";
import { Calculator, CheckCircle2 } from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { antIrpjRows, antIrpjTotal, antCsllRows, antCsllTotal, antProvisao, antDataBase, type AntRow } from "@/lib/mock-data";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/sheets/ant-ircs")({
  head: () => ({ meta: [{ title: "ANT-IRCS — BV Tax Engine" }] }),
  component: withRealSheet("ANT-IRCS", ANT, { technical: true }),
});

const HEADS_IRPJ = ["Competência","BC Estimativa","BC Susp./Red.","IRPJ Estimativa","IRPJ Susp./Red.","Opção Sugerida","Opção Recolhimento","Incentivos","IRPJ a pagar","IRRF","PERDCOMP","DARF","IRPJ Antecipado","Diferença"];
const HEADS_CSLL = ["Competência","BC Estimativa","BC Susp./Red.","CSLL Estimativa","CSLL Susp./Red.","Opção Sugerida","Opção Recolhimento","CSLL a pagar","CSRF","PERDCOMP","DARF","CSLL Antecipado","Diferença"];

function AntTable({ rows, total, kind }: { rows: readonly AntRow[]; total: AntRow; kind: "irpj" | "csll" }) {
  const heads = kind === "irpj" ? HEADS_IRPJ : HEADS_CSLL;
  return (
    <div className="overflow-x-auto">
      <table className="bv-table min-w-[1400px]">
        <thead><tr>{heads.map((h,i) => <th key={h} data-align={i===0 ? undefined : "right"} className="whitespace-nowrap">{h}</th>)}</tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.comp}>
              <td className="code">{r.comp}</td>
              <td className="num">{r.bcEst}</td>
              <td className="num">{r.bcSusp}</td>
              <td className="num">{r.impEst}</td>
              <td className="num">{r.impSusp}</td>
              <td className="text-center text-[11px] text-muted-foreground">{r.opcaoSug}</td>
              <td className="text-center text-[11px] text-muted-foreground">{r.opcaoRec}</td>
              {kind === "irpj" && <td className="num">{r.incentivos}</td>}
              <td className="num">{r.aPagar}</td>
              <td className="num">{r.retencao}</td>
              <td className="num">{r.perdcomp}</td>
              <td className="num">{r.darf}</td>
              <td className="num">{r.antecipado}</td>
              <td className={cn("num font-semibold", r.diff !== "0,00" && r.diff !== "—" && "text-destructive")}>{r.diff}</td>
            </tr>
          ))}
          <tr className="is-total">
            <td className="font-bold uppercase tracking-wider">{total.comp}</td>
            <td className="num font-bold">{total.bcEst}</td>
            <td className="num font-bold">{total.bcSusp}</td>
            <td className="num font-bold">{total.impEst}</td>
            <td className="num font-bold">{total.impSusp}</td>
            <td /><td />
            {kind === "irpj" && <td className="num font-bold">{total.incentivos}</td>}
            <td className="num font-bold">{total.aPagar}</td>
            <td className="num font-bold">{total.retencao}</td>
            <td className="num font-bold">{total.perdcomp}</td>
            <td className="num font-bold">{total.darf}</td>
            <td />
            <td className="num font-bold">{total.diff}</td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}

function ProvCard({ items, saldo }: { items: typeof antProvisao.irpj; saldo: string }) {
  return (
    <div className="space-y-2">
      <table className="bv-table">
        <thead><tr><th>Provisão x Antecipação</th><th data-align="right">Contábil</th><th data-align="right">Reclassif.</th><th data-align="right">Saldo</th><th>Conta</th></tr></thead>
        <tbody>
          {items.map((it) => (
            <tr key={it.label}><td>{it.label}</td><td className="num">{it.contabil}</td><td className="num">{it.recl}</td><td className="num font-semibold">{it.saldo}</td><td className="code">{it.conta}</td></tr>
          ))}
        </tbody>
      </table>
      <div className="rounded-lg border border-success/30 bg-success-soft/40 px-4 py-2.5">
        <div className="flex items-center justify-between">
          <span className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-success"><CheckCircle2 className="h-3.5 w-3.5"/> Saldo Antecipação</span>
          <span className="font-mono text-base font-bold tabular-nums text-success">{saldo}</span>
        </div>
      </div>
    </div>
  );
}

function ANT() {
  const [tab, setTab] = useState<"irpj" | "csll">("irpj");
  return (
    <AppShell>
      <CorporateHeader subtitle={`Composição das Antecipações Mensais IRPJ / CSLL — Suspensão/Redução e Estimativa — data-base ${antDataBase}`} back={{ to: "/dashboard", label: "Fechar sheet" }} />
      <PageBody>
        <div className="mb-5 inline-flex items-center gap-1 rounded-lg border border-border bg-surface p-1 shadow-[var(--shadow-card)]">
          {(["irpj","csll"] as const).map((k) => (
            <button key={k} onClick={() => setTab(k)} className={cn("rounded-md px-4 py-1.5 text-[11.5px] font-semibold uppercase tracking-wider transition-all", tab === k ? "bg-primary text-primary-foreground shadow-[var(--shadow-card)]" : "text-muted-foreground hover:text-foreground")}>Antecipação {k.toUpperCase()}</button>
          ))}
        </div>

        <div className="space-y-5">
          <SectionCard icon={<Calculator className="h-4 w-4" />} title={`ANTECIPAÇÃO ${tab.toUpperCase()}`} description="Estimativa mensal vs. Suspensão / Redução." noPadding>
            {tab === "irpj"
              ? <AntTable rows={antIrpjRows} total={antIrpjTotal} kind="irpj" />
              : <AntTable rows={antCsllRows} total={antCsllTotal} kind="csll" />}
          </SectionCard>

          <SectionCard icon={<CheckCircle2 className="h-4 w-4" />} title="CHECK CONTÁBIL — PROVISÃO x ANTECIPAÇÃO" description="Comparação saldo contábil vs. apurado." noPadding>
            {tab === "irpj"
              ? <ProvCard items={antProvisao.irpj} saldo={antProvisao.saldoIrpj} />
              : <ProvCard items={antProvisao.csll} saldo={antProvisao.saldoCsll} />}
          </SectionCard>
        </div>
      </PageBody>
    </AppShell>
  );
}
