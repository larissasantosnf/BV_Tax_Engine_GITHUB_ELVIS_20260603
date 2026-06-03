import { createFileRoute } from "@tanstack/react-router";
import { withRealSheet } from "@/components/bv/RealSheetView";
import { HeartHandshake, FileText } from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { doaHeader, doaRows, doaCovid } from "@/lib/mock-data";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/sheets/doa")({
  head: () => ({ meta: [{ title: "DOA — BV Tax Engine" }] }),
  component: withRealSheet("DOA", DOA, { technical: true }),
});

function Tabela({ rows }: { rows: readonly { desc: string; cosif: string; sem1: string; sem2: string; ac: string; kind?: string }[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="bv-table min-w-[720px]">
        <thead><tr><th>Descrição</th><th>COSIF</th><th data-align="right">1º Semestre</th><th data-align="right">2º Semestre</th><th data-align="right">Acumulado</th></tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className={cn(r.kind === "total" && "is-total", r.kind === "result" && "is-divergence")}>
              <td className={cn(r.kind !== "row" && r.kind && "font-bold")}>{r.desc}</td>
              <td className="code">{r.cosif}</td>
              <td className={cn("num", r.kind && r.kind !== "row" && "font-bold", r.sem1.startsWith("(") && "text-destructive")}>{r.sem1}</td>
              <td className={cn("num", r.kind && r.kind !== "row" && "font-bold")}>{r.sem2}</td>
              <td className={cn("num", r.kind && r.kind !== "row" && "font-bold")}>{r.ac}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function DOA() {
  return (
    <AppShell>
      <CorporateHeader subtitle={`${doaHeader.titulo} — ${doaHeader.base}`} back={{ to: "/dashboard", label: "Fechar sheet" }} />
      <PageBody>
        <div className="space-y-5">
          <SectionCard icon={<HeartHandshake className="h-4 w-4" />} title="LIMITE DE DEDUÇÃO — DOAÇÕES" description={doaHeader.empresa} noPadding>
            <Tabela rows={doaRows} />
          </SectionCard>
          <SectionCard icon={<FileText className="h-4 w-4" />} title="RECLASSIFICAÇÃO — COVID-19" description="Doações específicas — Covid-19." noPadding>
            <Tabela rows={doaCovid} />
          </SectionCard>
        </div>
      </PageBody>
    </AppShell>
  );
}
