import { FileSpreadsheet, Search, Construction } from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";

export function GenericSheetView({
  title,
  subtitle,
  sectionTitle,
}: {
  title: string;
  subtitle: string;
  sectionTitle: string;
}) {
  return (
    <AppShell>
      <CorporateHeader
        subtitle={subtitle}
        periodo="2026"
        back={{ to: "/dashboard", label: "Fechar sheet" }}
      />
      <PageBody>
        <SectionCard
          icon={<FileSpreadsheet className="h-4 w-4" />}
          title={sectionTitle}
          description="Padrão visual reutilizável — receberá os dados reais do backend."
          actions={
            <div className="relative">
              <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <input
                placeholder="Pesquisar"
                className="h-9 w-64 rounded-lg border border-border bg-white pl-8 pr-3 text-sm text-slate-900 outline-none transition-colors focus:border-primary placeholder:text-slate-400"
              />
            </div>
          }
        >
          <div className="flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-border bg-white px-6 py-16 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-full bg-primary-soft text-primary-deep">
              <Construction className="h-5 w-5" />
            </div>
            <div className="text-sm font-semibold text-slate-900">Sheet pronta para integração</div>
            <p className="max-w-md text-xs text-slate-500">
              {title} segue o mesmo padrão visual das demais sheets: cards brancos,
              tabela densa, busca, filtros e indicadores de validação.
            </p>
            <div className="mt-2 flex gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-white px-2.5 py-1 text-xs font-medium text-slate-600">
                Aguardando dados
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-white px-2.5 py-1 text-xs font-medium text-slate-600">
                Padrão BV
              </span>
            </div>
          </div>
        </SectionCard>
      </PageBody>
    </AppShell>
  );
}
