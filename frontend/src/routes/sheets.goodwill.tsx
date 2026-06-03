import { createFileRoute } from "@tanstack/react-router";
import { withRealSheet } from "@/components/bv/RealSheetView";
import { Gem } from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { goodwillSections } from "@/lib/mock-data";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/sheets/goodwill")({
  head: () => ({ meta: [{ title: "Goodwill — BV Tax Engine" }] }),
  component: withRealSheet("Goodwill", Goodwill, { technical: true }),
});

const HEADS = ["Conta","Descrição","CNPJ","DT 1ª Aquisição","DT Laudo (PPA)","DT Liquidação","Total Parte B","2026","2025","2024","2023","2022","2021","2020","2019","2018"];

function Goodwill() {
  return (
    <AppShell>
      <CorporateHeader subtitle="Composição Analítica — Parte B do e-Lalur e do e-Lacs" back={{ to: "/dashboard", label: "Fechar sheet" }} />
      <PageBody>
        <div className="space-y-5">
          {goodwillSections.map((sec) => (
            <SectionCard key={sec.label} icon={<Gem className="h-4 w-4" />} title={sec.label} description="Saldo por ano-calendário — base do crédito tributário." noPadding>
              <div className="overflow-x-auto">
                <table className="bv-table min-w-[1600px]">
                  <thead><tr>{HEADS.map((h,i) => <th key={h} data-align={i >= 6 ? "right" : undefined} className="whitespace-nowrap">{h}</th>)}</tr></thead>
                  <tbody>
                    {sec.rows.map((r,i) => (
                      <tr key={i}>
                        <td className="code">{r.conta}</td>
                        <td className="font-medium text-foreground">{r.desc}</td>
                        <td className="code">{r.cnpj}</td>
                        <td className="code">{r.dt1Aquis}</td>
                        <td className="code">{r.dtLaudo}</td>
                        <td className="code">{r.dtLiquid}</td>
                        <td className="num font-semibold">{r.totalPartB}</td>
                        <td className="num">{r.ano2026}</td>
                        <td className="num">{r.ano2025}</td>
                        <td className="num">{r.ano2024}</td>
                        <td className="num">{r.ano2023}</td>
                        <td className="num">{r.ano2022}</td>
                        <td className="num">{r.ano2021}</td>
                        <td className="num">{r.ano2020}</td>
                        <td className={cn("num", r.ano2019.startsWith("(") && "text-destructive")}>{r.ano2019}</td>
                        <td className="num">{r.ano2018}</td>
                      </tr>
                    ))}
                    <tr className="is-total">
                      <td colSpan={6} className="font-bold uppercase tracking-wider">{sec.totalAno.desc}</td>
                      <td className="num font-bold">{sec.totalAno.totalPartB}</td>
                      <td className="num font-bold">{sec.totalAno.ano2026}</td>
                      <td className="num font-bold">{sec.totalAno.ano2025}</td>
                      <td className="num font-bold">{sec.totalAno.ano2024}</td>
                      <td className="num font-bold">{sec.totalAno.ano2023}</td>
                      <td className="num font-bold">{sec.totalAno.ano2022}</td>
                      <td className="num font-bold">{sec.totalAno.ano2021}</td>
                      <td className="num font-bold">{sec.totalAno.ano2020}</td>
                      <td className={cn("num font-bold", sec.totalAno.ano2019.startsWith("(") && "text-destructive")}>{sec.totalAno.ano2019}</td>
                      <td className="num font-bold">{sec.totalAno.ano2018}</td>
                    </tr>
                    <tr className="is-total">
                      <td colSpan={6} className="font-bold uppercase tracking-wider">{sec.totalAcum.desc}</td>
                      <td className="num font-bold">{sec.totalAcum.totalPartB}</td>
                      <td className="num font-bold">{sec.totalAcum.ano2026}</td>
                      <td className="num font-bold">{sec.totalAcum.ano2025}</td>
                      <td className="num font-bold">{sec.totalAcum.ano2024}</td>
                      <td className="num font-bold">{sec.totalAcum.ano2023}</td>
                      <td className="num font-bold">{sec.totalAcum.ano2022}</td>
                      <td className="num font-bold">{sec.totalAcum.ano2021}</td>
                      <td className="num font-bold">{sec.totalAcum.ano2020}</td>
                      <td className="num font-bold">{sec.totalAcum.ano2019}</td>
                      <td className="num font-bold">{sec.totalAcum.ano2018}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div className="mt-3 flex flex-wrap gap-2 px-4 pb-3">
                <Badge l="Base de CT" v={sec.baseCt} tone="primary" />
                <Badge l="Diferença" v={sec.diferenca} tone={sec.diferenca === "0,00" ? "success" : "danger"} />
              </div>
            </SectionCard>
          ))}
        </div>
      </PageBody>
    </AppShell>
  );
}

function Badge({ l, v, tone }: { l: string; v: string; tone: "primary" | "success" | "danger" }) {
  const styles = {
    primary: "border-primary/30 bg-primary-soft text-primary-deep",
    success: "border-success/30 bg-success-soft text-success",
    danger:  "border-destructive/30 bg-destructive/5 text-destructive",
  } as const;
  return (
    <span className={cn("inline-flex items-center gap-2 rounded-md border px-3 py-1.5 font-mono text-xs", styles[tone])}>
      <span className="font-semibold uppercase tracking-wider text-[10px]">{l}</span>
      <span className="font-bold tabular-nums">{v}</span>
    </span>
  );
}
