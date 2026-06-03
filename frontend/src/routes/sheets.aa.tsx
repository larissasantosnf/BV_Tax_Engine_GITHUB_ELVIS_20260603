import { createFileRoute } from "@tanstack/react-router";
import { withRealSheet } from "@/components/bv/RealSheetView";
import { useState } from "react";
import { FileSpreadsheet, Search } from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { aaRows, aaTotalAtivo } from "@/lib/mock-data";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/sheets/aa")({
  head: () => ({ meta: [{ title: "AA — BV Tax Engine" }] }),
  component: withRealSheet("AA", AA, { technical: true }),
});

const HEADS = ["Agência","Descrição","Conta Contábil","A/P","Grau","Saldo Anterior","Sinal","Débito","Crédito","Saldo Atual","Sinal","Tipo"];

function AA() {
  const [q, setQ] = useState("");
  const filtered = aaRows.filter((r) => !q || r.desc.toLowerCase().includes(q.toLowerCase()) || r.conta.includes(q));
  return (
    <AppShell>
      <CorporateHeader subtitle="AA — Balancete (Ativo / Passivo) — base do ciclo de apuração" back={{ to: "/dashboard", label: "Fechar sheet" }} />
      <PageBody>
        <SectionCard
          icon={<FileSpreadsheet className="h-4 w-4" />}
          title="AA — BALANCETE"
          description="Razão consolidado por conta COSIF — Saldo anterior, débito, crédito, saldo atual."
          noPadding
          actions={
            <div className="relative">
              <Search className="absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
              <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar conta ou descrição" className="h-8 w-64 rounded-md border border-border bg-white pl-7 pr-2 text-xs outline-none focus:border-primary" />
            </div>
          }
        >
          <div className="overflow-x-auto">
            <table className="bv-table min-w-[1400px]">
              <thead><tr>{HEADS.map((h,i) => <th key={h} data-align={i >= 5 && i !== 6 && i !== 10 && i !== 11 ? "right" : i === 6 || i === 10 ? "center" : undefined} className="whitespace-nowrap">{h}</th>)}</tr></thead>
              <tbody>
                {filtered.map((r,i) => (
                  <tr key={i} className={cn(r.grau === "0" && "is-total", (r.grau === "1" || r.grau === "2") && "font-semibold")}>
                    <td className="code">{r.agencia}</td>
                    <td>{r.desc}</td>
                    <td className="code">{r.conta}</td>
                    <td className="text-center text-[11px]">{r.ap}</td>
                    <td className="text-center text-[11px] text-muted-foreground">{r.grau}</td>
                    <td className="num">{r.saldoAnt}</td>
                    <td className="text-center text-[11px]"><Sinal s={r.sinalAnt} /></td>
                    <td className="num">{r.debito}</td>
                    <td className="num">{r.credito}</td>
                    <td className="num font-semibold">{r.saldoAtual}</td>
                    <td className="text-center text-[11px]"><Sinal s={r.sinalAtual} /></td>
                    <td className="text-center text-[11px] text-muted-foreground">{r.tipo}</td>
                  </tr>
                ))}
                <tr className="is-total">
                  <td colSpan={5} className="font-bold uppercase tracking-wider">TOTAL ATIVO</td>
                  <td className="num font-bold">{aaTotalAtivo.saldoAnt}</td>
                  <td />
                  <td className="num font-bold">{aaTotalAtivo.debito}</td>
                  <td className="num font-bold">{aaTotalAtivo.credito}</td>
                  <td className="num font-bold">{aaTotalAtivo.saldoAtual}</td>
                  <td colSpan={2} className={cn("num font-bold", aaTotalAtivo.movMes.startsWith("(") && "text-destructive")}>Mov: {aaTotalAtivo.movMes}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </SectionCard>
      </PageBody>
    </AppShell>
  );
}

function Sinal({ s }: { s: string }) {
  return <span className={cn("inline-flex h-4 w-4 items-center justify-center rounded font-mono text-[10px] font-bold", s === "D" ? "bg-primary-soft text-primary-deep" : "bg-warning-soft text-warning")}>{s}</span>;
}
