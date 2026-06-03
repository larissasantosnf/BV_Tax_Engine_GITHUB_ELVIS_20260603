import { createFileRoute } from "@tanstack/react-router";
import { RealSheetGate } from "@/components/bv/RealSheetView";
import { useState } from "react";
import { Calculator, ArrowRightLeft } from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { SheetTable } from "@/components/bv/SheetTable";
import type { SheetPayload } from "@/lib/flask-api";
import { pcPgtoPis, pcPgtoPisTotal, pcPgtoCofins, pcPgtoCofinsTotal, pcPgtoReclass, pcPgtoDataBase, type PgtoRow } from "@/lib/mock-data";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/sheets/pc-pgto")({
  head: () => ({ meta: [{ title: "P&C PGTO — BV Tax Engine" }] }),
  component: PCPgtoRoute,
});

function PCPgtoRoute() {
  return (
    <RealSheetGate
      name="P&C PGTO"
      render={(payload) => <PCPgto payload={payload} />}
    />
  );
}

function PgtoTable({ rows, total, label, rate }: { rows: readonly PgtoRow[]; total: PgtoRow; label: string; rate: string }) {
  const heads = ["Competência", "Base de Cálculo", `${label} (${rate})`, `${label} Suspensa`, `${label} Fonte`, "DCOMP", "DARF", `${label} a pagar`];
  return (
    <div className="overflow-x-auto">
      <table className="bv-table min-w-[900px]">
        <thead><tr>{heads.map((h,i) => <th key={h} data-align={i===0 ? undefined : "right"} className="whitespace-nowrap">{h}</th>)}</tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.comp}>
              <td className="code">{r.comp}</td>
              <td className="num">{r.base}</td>
              <td className="num">{r.imposto}</td>
              <td className="num">{r.susp}</td>
              <td className="num">{r.fonte}</td>
              <td className="num">{r.dcomp}</td>
              <td className="num">{r.darf}</td>
              <td className={cn("num font-semibold", r.aPagar.startsWith("(") && "text-destructive")}>{r.aPagar}</td>
            </tr>
          ))}
          <tr className="is-total">
            <td className="font-bold uppercase tracking-wider">{total.comp}</td>
            <td className="num font-bold">{total.base}</td>
            <td className="num font-bold">{total.imposto}</td>
            <td className="num font-bold">{total.susp}</td>
            <td className="num font-bold">{total.fonte}</td>
            <td className="num font-bold">{total.dcomp}</td>
            <td className="num font-bold">{total.darf}</td>
            <td className={cn("num font-bold", total.aPagar.startsWith("(") && "text-destructive")}>{total.aPagar}</td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}

function ReclassCard({ title, data }: { title: string; data: typeof pcPgtoReclass.pis }) {
  const items: Array<[string, string, string?]> = [
    [`A Recuperar`, data.recuperar, data.recuperarConta],
    [`Valor a ser transferido a compensar`, data.transferir],
    [`Fonte utilizado no recolhimento`, data.utilizado],
    [`(-) Curso Normal`, data.cursoNormal, data.cursoNormalConta],
    [`Lançamento de exercício anterior`, data.exercAnt],
  ];
  return (
    <SectionCard icon={<ArrowRightLeft className="h-4 w-4" />} title={title} description="Reclassificações e movimentações contábeis.">
      <div className="space-y-2">
        {items.map(([k, v, conta]) => (
          <div key={k} className="flex flex-col gap-1 rounded-md border border-border bg-muted/30 px-3 py-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <span className="text-[11px] text-muted-foreground">{k}</span>
              {conta && <div className="font-mono text-[10px] text-muted-foreground/80">{conta}</div>}
            </div>
            <span className={cn("font-mono text-[12px] font-semibold tabular-nums text-foreground", v.startsWith("(") && "text-destructive")}>{v}</span>
          </div>
        ))}
      </div>
    </SectionCard>
  );
}

function PCPgto({ payload }: { payload?: SheetPayload }) {
  const [tab, setTab] = useState<"pis" | "cofins">("pis");
  return (
    <AppShell>
      <CorporateHeader
        subtitle={
          payload
            ? `Composição do Pagamento de PIS e COFINS — dados calculados pelo motor`
            : `Composição do Pagamento de PIS e COFINS — data-base ${pcPgtoDataBase}`
        }
        back={{ to: "/dashboard", label: "Fechar sheet" }}
      />
      <PageBody>
        <div className="mb-5 inline-flex items-center gap-1 rounded-lg border border-border bg-surface p-1 shadow-[var(--shadow-card)]">
          {(["pis","cofins"] as const).map((k) => (
            <button key={k} onClick={() => setTab(k)} className={cn("rounded-md px-4 py-1.5 text-[11.5px] font-semibold uppercase tracking-wider transition-all", tab === k ? "bg-primary text-primary-foreground shadow-[var(--shadow-card)]" : "text-muted-foreground hover:text-foreground")}>Pagamento {k.toUpperCase()}</button>
          ))}
        </div>
        {tab === "pis" ? (
          <div className="space-y-5">
            <SectionCard icon={<Calculator className="h-4 w-4" />} title="PAGAMENTO DE PIS" description="Apuração mensal — alíquota 0,65%." noPadding>
              <PgtoTable rows={pcPgtoPis} total={pcPgtoPisTotal} label="PIS" rate="0,65%" />
            </SectionCard>
            <ReclassCard title="RECLASSIFICAÇÃO — PIS" data={pcPgtoReclass.pis} />
          </div>
        ) : (
          <div className="space-y-5">
            <SectionCard icon={<Calculator className="h-4 w-4" />} title="PAGAMENTO DE COFINS" description="Apuração mensal — alíquota 4,00%." noPadding>
              <PgtoTable rows={pcPgtoCofins} total={pcPgtoCofinsTotal} label="COFINS" rate="4,00%" />
            </SectionCard>
            <ReclassCard title="RECLASSIFICAÇÃO — COFINS" data={pcPgtoReclass.cofins} />
          </div>
        )}
        {payload && (
          <div className="mt-5">
            <SectionCard
              icon={<Calculator className="h-4 w-4" />}
              title="DADOS CALCULADOS PELO MOTOR"
              description="Payload real preservado para conferência, mantendo o layout operacional acima."
              noPadding
            >
              <SheetTable name="P&C PGTO" payload={payload} showExtraColumnsNotice />
            </SectionCard>
          </div>
        )}
      </PageBody>
    </AppShell>
  );
}
