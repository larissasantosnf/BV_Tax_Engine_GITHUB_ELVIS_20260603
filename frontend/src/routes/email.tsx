import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import {
  Mail,
  Send,
  Eye,
  AlertCircle,
  CheckCircle2,
  Loader2,
  Lock,
  UserPlus,
  X,
} from "lucide-react";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { api } from "@/lib/flask-api";
import { useSession } from "@/lib/session-context";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/email")({
  head: () => ({ meta: [{ title: "E-mails Fiscais — BV Tax Engine" }] }),
  component: EmailPage,
});

const EMAIL_TYPES = [
  {
    id: "dctf",
    label: "DCTF",
    description: "Declaração de Débitos e Créditos Tributários Federais",
  },
  {
    id: "ircs",
    label: "IRPJ / CSLL",
    description: "Imposto de Renda e Contribuição Social sobre o Lucro",
  },
  {
    id: "pis_cofins",
    label: "PIS / COFINS",
    description: "Contribuições ao PIS e COFINS",
  },
] as const;

type EmailType = (typeof EMAIL_TYPES)[number]["id"];

function TagInput({
  label,
  values,
  onChange,
  placeholder,
}: {
  label: string;
  values: string[];
  onChange: (vals: string[]) => void;
  placeholder?: string;
}) {
  const [input, setInput] = useState("");

  const add = (raw: string) => {
    const trimmed = raw.trim().replace(/[,;]+$/, "");
    if (!trimmed) return;
    const parts = trimmed.split(/[,;\s]+/).filter(Boolean);
    const valid = parts.filter((p) => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(p));
    if (valid.length) onChange([...new Set([...values, ...valid])]);
    setInput("");
  };

  const onKey = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" || e.key === "," || e.key === ";") {
      e.preventDefault();
      add(input);
    }
    if (e.key === "Backspace" && !input && values.length) {
      onChange(values.slice(0, -1));
    }
  };

  return (
    <div>
      <label className="mb-1.5 block font-mono text-[10.5px] uppercase tracking-wider text-muted-foreground">
        {label}
      </label>
      <div className="flex min-h-[40px] flex-wrap gap-1.5 rounded-lg border border-border bg-surface px-3 py-2 focus-within:border-primary focus-within:shadow-[0_0_0_3px_rgba(26,86,255,0.10)]">
        {values.map((v) => (
          <span
            key={v}
            className="inline-flex items-center gap-1 rounded-full bg-primary/10 px-2.5 py-0.5 text-xs font-medium text-primary"
          >
            {v}
            <button
              type="button"
              onClick={() => onChange(values.filter((x) => x !== v))}
              className="ml-0.5 rounded-full text-primary/60 hover:text-primary"
            >
              <X className="h-3 w-3" />
            </button>
          </span>
        ))}
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={onKey}
          onBlur={() => add(input)}
          placeholder={values.length === 0 ? placeholder : ""}
          className="min-w-[160px] flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground/50"
        />
      </div>
      <p className="mt-1 text-[10.5px] text-muted-foreground">
        Pressione Enter ou vírgula para adicionar
      </p>
    </div>
  );
}

function EmailPage() {
  const { sessionId } = useSession();
  const [emailType, setEmailType] = useState<EmailType>("dctf");
  const [to, setTo] = useState<string[]>([]);
  const [cc, setCc] = useState<string[]>([]);
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [password, setPassword] = useState("");

  const [preview, setPreview] = useState<string | null>(null);
  const [previewData, setPreviewData] = useState<Record<string, unknown> | null>(null);
  const [previewStatus, setPreviewStatus] = useState<"idle" | "loading" | "done" | "error">("idle");
  const [sendStatus, setSendStatus] = useState<"idle" | "sending" | "sent" | "error">("idle");
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [sendError, setSendError] = useState<string | null>(null);
  const [sendMessage, setSendMessage] = useState<string | null>(null);

  const handlePreview = async () => {
    if (!sessionId) {
      setPreviewError("Nenhuma sessão ativa. Acesse a página de Upload primeiro.");
      return;
    }
    setPreviewStatus("loading");
    setPreviewError(null);
    try {
      const res = await api.emailPreview(sessionId, emailType, body || undefined);
      if (!res.ok || !res.html) throw new Error(res.error || "Falha ao gerar prévia.");
      setPreview(res.html);
      setPreviewData(res.data ?? null);
      setPreviewStatus("done");
    } catch (e) {
      setPreviewError(e instanceof Error ? e.message : "Erro desconhecido.");
      setPreviewStatus("error");
    }
  };

  const handleSend = async () => {
    if (!sessionId) {
      setSendError("Nenhuma sessão ativa.");
      return;
    }
    if (to.length === 0) {
      setSendError("Adicione ao menos um destinatário.");
      return;
    }
    if (!password) {
      setSendError("Senha de envio obrigatória.");
      return;
    }
    setSendStatus("sending");
    setSendError(null);
    setSendMessage(null);
    try {
      const typeLabel = EMAIL_TYPES.find((t) => t.id === emailType)?.label ?? emailType;
      const res = await api.sendEmail(sessionId, emailType, {
        to,
        cc,
        subject: subject || `Relatório ${typeLabel} — Banco BV`,
        body,
        password,
      });
      if (!res.ok) throw new Error(res.error || "Falha ao enviar.");
      setSendMessage(res.message ?? "E-mail enviado com sucesso.");
      setSendStatus("sent");
    } catch (e) {
      setSendError(e instanceof Error ? e.message : "Erro desconhecido.");
      setSendStatus("error");
    }
  };

  const resetSend = () => {
    setSendStatus("idle");
    setSendError(null);
    setSendMessage(null);
  };

  const selectedType = EMAIL_TYPES.find((t) => t.id === emailType)!;

  return (
    <AppShell>
      <CorporateHeader
        title="E-mails Fiscais"
        subtitle="Gere e envie comunicados fiscais para DCTF, IRPJ/CSLL e PIS/COFINS diretamente da apuração."
        simulada={false}
      />
      <PageBody>
        <div className="flex flex-col gap-6">
          {/* Left column */}
          <div className="flex flex-col gap-6">
            {/* Type selector */}
            {/* Tips card */}
            <SectionCard title="Como funciona">
              <ul className="flex flex-col gap-2.5 text-sm text-muted-foreground">
                <li className="flex items-start gap-2">
                  <span className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-primary/10 font-mono text-[9px] font-bold text-primary">1</span>
                  Certifique-se de ter carregado a planilha base na tela de Upload.
                </li>
                <li className="flex items-start gap-2">
                  <span className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-primary/10 font-mono text-[9px] font-bold text-primary">2</span>
                  Selecione o tipo de comunicado e preencha os destinatários.
                </li>
                <li className="flex items-start gap-2">
                  <span className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-primary/10 font-mono text-[9px] font-bold text-primary">3</span>
                  Clique em "Visualizar e-mail" para conferir o conteúdo antes do envio.
                </li>
                <li className="flex items-start gap-2">
                  <span className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-primary/10 font-mono text-[9px] font-bold text-primary">4</span>
                  Informe a senha de envio e confirme o disparo.
                </li>
              </ul>
              <div className="flex flex-col gap-4 mt-4">
                {/* Password */}
                <div>
                  <label className="mb-1.5 flex items-center gap-1.5 font-mono text-[10.5px] uppercase tracking-wider text-muted-foreground">
                    <Lock className="h-3 w-3" />
                    Senha de envio
                  </label>
                  <input
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm font-mono text-foreground placeholder:text-muted-foreground/50 focus:border-primary focus:outline-none focus:shadow-[0_0_0_3px_rgba(26,86,255,0.10)]"
                  />
                </div>
              </div>
            </SectionCard>
            <SectionCard
              title="Tipo de e-mail"
              icon={<Mail className="h-4 w-4" />}
            >
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                {EMAIL_TYPES.map((t) => (
                  <button
                    key={t.id}
                    onClick={() => {
                      setEmailType(t.id);
                      setPreview(null);
                      setPreviewStatus("idle");
                      setPreviewError(null);
                      resetSend();
                    }}
                    className={cn(
                      "rounded-xl border p-3 text-left transition-all",
                      emailType === t.id
                        ? "border-primary bg-primary/5 shadow-[0_0_0_1px_var(--primary)]"
                        : "border-border bg-surface hover:border-primary/30",
                    )}
                  >
                    <div className="text-sm font-bold text-foreground">{t.label}</div>
                    <div className="mt-0.5 text-[11px] leading-snug text-muted-foreground">
                      {t.description}
                    </div>
                  </button>
                ))}
              </div>
            </SectionCard>

            {/* Recipients + body */}
            <SectionCard
              title="Destinatários e conteúdo"
              icon={<UserPlus className="h-4 w-4" />}
            >
              <div className="flex flex-col gap-4">
                <TagInput
                  label="Para (To)"
                  values={to}
                  onChange={setTo}
                  placeholder="email@banco.com.br, …"
                />
                <TagInput
                  label="Com cópia (CC)"
                  values={cc}
                  onChange={setCc}
                  placeholder="gerente@banco.com.br, …"
                />
                <div>
                  <label className="mb-1.5 block font-mono text-[10.5px] uppercase tracking-wider text-muted-foreground">
                    Assunto
                  </label>
                  <input
                    value={subject}
                    onChange={(e) => setSubject(e.target.value)}
                    placeholder={`Relatório ${selectedType.label} — Banco BV`}
                    className="w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground/50 focus:border-primary focus:outline-none focus:shadow-[0_0_0_3px_rgba(26,86,255,0.10)]"
                  />
                </div>
                <div>
                  <label className="mb-1.5 block font-mono text-[10.5px] uppercase tracking-wider text-muted-foreground">
                    Texto introdutório (opcional)
                  </label>
                  <textarea
                    rows={3}
                    value={body}
                    onChange={(e) => setBody(e.target.value)}
                    placeholder="Prezados, segue apuração referente ao período…"
                    className="w-full resize-y rounded-lg border border-border bg-surface px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground/50 focus:border-primary focus:outline-none focus:shadow-[0_0_0_3px_rgba(26,86,255,0.10)]"
                  />
                </div>
              </div>
            </SectionCard>

            {/* Preview button */}
            <div className="flex items-center gap-3">
              <button
                onClick={handlePreview}
                disabled={previewStatus === "loading"}
                className={cn(
                  "inline-flex items-center gap-2 rounded-lg px-5 py-2.5 text-sm font-semibold transition-all",
                  previewStatus === "loading"
                    ? "cursor-not-allowed bg-secondary text-muted-foreground"
                    : "bg-secondary text-foreground hover:border-primary hover:text-primary border border-border",
                )}
              >
                {previewStatus === "loading" ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Gerando prévia…
                  </>
                ) : (
                  <>
                    <Eye className="h-4 w-4" />
                    Visualizar e-mail
                  </>
                )}
              </button>
            </div>

            {previewError && (
              <div className="flex items-center gap-2 rounded-lg border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm text-destructive">
                <AlertCircle className="h-4 w-4 shrink-0" />
                {previewError}
              </div>
            )}

            {/* Preview iframe */}
            {preview && (
              <SectionCard title="Prévia do e-mail" noPadding>
                <iframe
                  title="email-preview"
                  srcDoc={preview}
                  className="h-[520px] w-full rounded-b-xl"
                  sandbox="allow-same-origin"
                />
              </SectionCard>
            )}

            {/* Status messages */}
            {sendStatus === "sent" && sendMessage && (
                <div className="flex items-center gap-2 rounded-lg border border-emerald-300/50 bg-emerald-50/60 px-4 py-3 text-sm text-emerald-700">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-500" />
                {sendMessage}
                </div>
            )}
            {sendError && (
                <div className="flex items-center gap-2 rounded-lg border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm text-destructive">
                <AlertCircle className="h-4 w-4 shrink-0" />
                {sendError}
                </div>
            )}

            {/* Send button */}
            <button
                onClick={handleSend}
                disabled={sendStatus === "sending" || to.length === 0 || !password}
                className={cn(
                "inline-flex w-full items-center justify-center gap-2 rounded-lg px-5 py-3 text-sm font-semibold transition-all",
                sendStatus === "sending" || to.length === 0 || !password
                    ? "cursor-not-allowed bg-secondary text-muted-foreground"
                    : "bg-primary text-white shadow-sm hover:bg-primary/90",
                )}
            >
                {sendStatus === "sending" ? (
                <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Enviando…
                </>
                ) : sendStatus === "sent" ? (
                <>
                    <CheckCircle2 className="h-4 w-4" />
                    Enviado
                </>
                ) : (
                <>
                    <Send className="h-4 w-4" />
                    Enviar {selectedType.label}
                </>
                )}
            </button>

            {sendStatus === "sent" && (
                <button
                onClick={resetSend}
                className="text-center text-sm text-muted-foreground hover:text-foreground"
                >
                Enviar outro
                </button>
            )}
          </div>
        </div>
      </PageBody>
    </AppShell>
  );
}