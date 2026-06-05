import { createFileRoute } from "@tanstack/react-router";
import { useRef, useState } from "react";
import {
  ScanSearch,
  UploadCloud,
  FileText,
  Download,
  AlertCircle,
  CheckCircle2,
  Loader2,
  X,
} from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { api } from "@/lib/flask-api";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/easyway")({
  head: () => ({ meta: [{ title: "Easy Way PDF — BV Tax Engine" }] }),
  component: EasywayPage,
});

type EasywayResult = {
  tipo_arquivo: string;
  row_count: number;
  records: Record<string, unknown>[];
  metadata: Record<string, string | null>;
  original_file_name: string;
  excel_file_name: string;
  download_url: string;
  metadata_download_url: string;
};

const TIPO_LABEL: Record<string, string> = {
  irpj: "IRPJ",
  csll: "CSLL",
  pis: "PIS",
  cofins: "COFINS",
  desconhecido: "Desconhecido",
};

const META_LABELS: Record<string, string> = {
  titulo: "Título",
  data_apuracao: "Data de apuração",
  empresa: "Empresa",
  cnpj: "CNPJ",
  codigo: "Código",
  versao: "Versão",
};

function EasywayPage() {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [status, setStatus] = useState<"idle" | "processing" | "done" | "error">("idle");
  const [result, setResult] = useState<EasywayResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleFile = (f: File) => {
    if (!f.name.toLowerCase().endsWith(".pdf")) {
      setError("Apenas arquivos PDF são aceitos.");
      return;
    }
    setFile(f);
    setResult(null);
    setError(null);
    setStatus("idle");
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    const f = e.dataTransfer.files[0];
    if (f) handleFile(f);
  };

  const onInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (f) handleFile(f);
  };

  const handleProcess = async () => {
    if (!file) return;
    setStatus("processing");
    setError(null);
    try {
      const res = await api.processEasyway(file);
      if (!res.ok || !res.easyway) {
        throw new Error(res.error || "Falha ao processar PDF.");
      }
      setResult(res.easyway);
      setStatus("done");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Erro desconhecido.");
      setStatus("error");
    }
  };

  const handleClear = () => {
    setFile(null);
    setResult(null);
    setError(null);
    setStatus("idle");
    if (inputRef.current) inputRef.current.value = "";
  };

  const getDownloadUrl = (path: string) => {
    const base = (window as any).__BV_API__ || "";
    return base + path;
  };

  const COL_LABELS: Record<string, string> = {
    Cod1: "Cod 1",
    Cod2: "Cod 2",
    Cod3: "Cod 3",
    Cod4: "Cod 4",
    Cod5: "Cod 5",
    "Descrição": "Descrição",
    "Valor Conta": "Valor Conta",
    "Valor Grupo": "Valor Grupo",
    "Valor Total": "Valor Total",
  };

  const COL_KEYS = ["Cod1", "Cod2", "Cod3", "Cod4", "Cod5", "Descrição", "Valor Conta", "Valor Grupo", "Valor Total"];

  return (
    <AppShell>
      <CorporateHeader
        title="Easy Way PDF"
        subtitle="Valide e extraia a hierarquia de demonstrações fiscais a partir de arquivos PDF do sistema Easy Way."
        simulada={false}
      />
      <PageBody>
        <div className="grid gap-6">
          {/* Upload Card */}
          <SectionCard
            title="Enviar arquivo PDF"
            icon={<ScanSearch className="h-4 w-4" />}
            description="Arquivo gerado pelo sistema Easy Way (IRPJ, CSLL, PIS ou COFINS)"
          >
            <div className="flex flex-col gap-4">
              {/* Drop zone */}
              <div
                role="button"
                tabIndex={0}
                aria-label="Área de upload PDF"
                onClick={() => inputRef.current?.click()}
                onKeyDown={(e) => e.key === "Enter" && inputRef.current?.click()}
                onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
                onDragLeave={() => setDragging(false)}
                onDrop={onDrop}
                className={cn(
                  "relative flex min-h-[160px] cursor-pointer flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed transition-all",
                  dragging
                    ? "border-primary bg-primary/5"
                    : file
                    ? "border-emerald-400/60 bg-emerald-50/40"
                    : "border-border bg-surface hover:border-primary/40 hover:bg-primary/[0.02]",
                )}
              >
                {file ? (
                  <>
                    <FileText className="h-8 w-8 text-emerald-500" />
                    <div className="text-center">
                      <p className="text-sm font-semibold text-foreground">{file.name}</p>
                      <p className="mt-0.5 text-xs text-muted-foreground">
                        {(file.size / 1024).toFixed(1)} KB
                      </p>
                    </div>
                    <button
                      onClick={(e) => { e.stopPropagation(); handleClear(); }}
                      className="absolute top-3 right-3 flex h-6 w-6 items-center justify-center rounded-full bg-secondary text-muted-foreground hover:bg-destructive/10 hover:text-destructive"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  </>
                ) : (
                  <>
                    <UploadCloud className="h-10 w-10 text-muted-foreground/50" />
                    <div className="text-center">
                      <p className="text-sm font-medium text-muted-foreground">
                        Arraste e solte ou clique para selecionar
                      </p>
                      <p className="mt-0.5 text-xs text-muted-foreground/70">
                        Somente arquivos PDF (.pdf)
                      </p>
                    </div>
                  </>
                )}
              </div>
              <input
                ref={inputRef}
                type="file"
                accept=".pdf"
                className="hidden"
                onChange={onInputChange}
              />

              {/* Error */}
              {error && (
                <div className="flex items-center gap-2 rounded-lg border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm text-destructive">
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  {error}
                </div>
              )}

              {/* Actions */}
              <div className="flex items-center gap-3">
                <button
                  disabled={!file || status === "processing"}
                  onClick={handleProcess}
                  className={cn(
                    "inline-flex items-center gap-2 rounded-lg px-5 py-2.5 text-sm font-semibold transition-all",
                    !file || status === "processing"
                      ? "cursor-not-allowed bg-secondary text-muted-foreground"
                      : "bg-primary text-white shadow-sm hover:bg-primary/90",
                  )}
                >
                  {status === "processing" ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Processando…
                    </>
                  ) : (
                    <>
                      <ScanSearch className="h-4 w-4" />
                      Processar PDF
                    </>
                  )}
                </button>
                {file && status !== "processing" && (
                  <button
                    onClick={handleClear}
                    className="text-sm text-muted-foreground hover:text-foreground"
                  >
                    Limpar
                  </button>
                )}
              </div>
            </div>
          </SectionCard>

          {/* Result */}
          {status === "done" && result && (
            <>
              {/* Metadata card */}
              <SectionCard
                title="Metadados do documento"
                icon={<CheckCircle2 className="h-4 w-4 text-emerald-500" />}
                description={`Tipo detectado: ${TIPO_LABEL[result.tipo_arquivo] ?? result.tipo_arquivo} · ${result.row_count} registros extraídos`}
                actions={
                  <div className="flex items-center gap-2">
                    <a
                      href={getDownloadUrl(result.metadata_download_url)}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-2 text-xs font-semibold text-foreground hover:border-primary hover:text-primary"
                    >
                      <Download className="h-3.5 w-3.5" />
                      JSON
                    </a>
                    <a
                      href={getDownloadUrl(result.download_url)}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-3 py-2 text-xs font-semibold text-white hover:bg-primary/90"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Excel
                    </a>
                  </div>
                }
              >
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                  {Object.entries(result.metadata).map(([key, value]) => (
                    <div key={key} className="rounded-lg border border-border bg-surface/50 px-3 py-2.5">
                      <p className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                        {META_LABELS[key] ?? key}
                      </p>
                      <p className="mt-1 text-sm font-semibold text-foreground">
                        {value ?? <span className="text-muted-foreground/60">—</span>}
                      </p>
                    </div>
                  ))}
                </div>
              </SectionCard>

              {/* Table card */}
              <SectionCard
                title="Hierarquia extraída"
                description={`${result.row_count} linhas · arquivo: ${result.original_file_name}`}
                noPadding
              >
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="border-b border-border bg-secondary/50">
                        {COL_KEYS.map((col) => (
                          <th
                            key={col}
                            className={cn(
                              "whitespace-nowrap px-3 py-2.5 text-left font-mono text-[10px] uppercase tracking-wider text-muted-foreground",
                              col.startsWith("Valor") && "text-right",
                            )}
                          >
                            {COL_LABELS[col]}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {result.records.map((row, i) => (
                        <tr
                          key={i}
                          className="border-b border-border/50 hover:bg-secondary/30"
                        >
                          {COL_KEYS.map((col) => {
                            const v = row[col];
                            const isVal = col.startsWith("Valor");
                            return (
                              <td
                                key={col}
                                className={cn(
                                  "px-3 py-1.5 text-foreground",
                                  isVal && "text-right font-mono",
                                  col === "Descrição" && "max-w-[240px] truncate",
                                )}
                              >
                                {v != null ? String(v) : ""}
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </SectionCard>
            </>
          )}
        </div>
      </PageBody>
    </AppShell>
  );
}