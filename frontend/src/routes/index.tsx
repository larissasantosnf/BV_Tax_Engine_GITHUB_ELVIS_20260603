import { createFileRoute, useNavigate } from "@tanstack/react-router";
import {
  ArrowRight,
  BarChart3,
  Building2,
  CalendarDays,
  CloudUpload,
  FileText,
  HelpCircle,
  PlayCircle,
  Plus,
  Rocket,
  ShieldCheck,
  Upload,
} from "lucide-react";
import bvLogo from "@/assets/banco-bv-logo.png";
import { useState } from "react";
import { usePeriod } from "@/lib/period-context";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "BV Tax Engine — Acesso ao portal" },
      {
        name: "description",
        content:
          "Acesse o portal de apuração fiscal do Banco BV: selecione a empresa, carregue os arquivos e gere os quadros fiscais.",
      },
    ],
  }),
  component: Landing,
});

const EMPRESAS = [
  { id: "bv", nome: "Banco BV S.A." },
  { id: "bv-financeira", nome: "BV Financeira S.A." },
  { id: "bv-leasing", nome: "BV Leasing Arrendamento Mercantil S.A." },
  { id: "bv-dtvm", nome: "BV DTVM S.A." },
];

const TAGS = [
  { label: "IRPJ", Icon: CalendarDays },
  { label: "CSLL", Icon: FileText },
  { label: "PIS/COFINS", Icon: PlayCircle },
  { label: "ISS", Icon: FileText },
  { label: "LALUR", Icon: Upload },
  { label: "Outros", Icon: Plus },
];

function Landing() {
  const navigate = useNavigate();
  const period = usePeriod();
  const [empresa, setEmpresa] = useState<string>(() => {
    if (typeof window === "undefined") return EMPRESAS[0].id;
    return localStorage.getItem("bv:empresa") ?? EMPRESAS[0].id;
  });

  function entrar() {
    try {
      localStorage.setItem("bv:empresa", empresa);
    } catch {
      /* noop */
    }
    void navigate({ to: "/dashboard" });
  }

  return (
    <div className="grid min-h-screen w-full grid-cols-1 bg-slate-50 text-slate-900 lg:grid-cols-[5fr_7fr]">
      {/* ===== LEFT — BV brand hero ===== */}
      <section className="relative hidden flex-col justify-between overflow-hidden bg-gradient-to-br from-[#001A66] via-[#002A8C] to-[#003399] px-14 py-14 text-white lg:flex">
        {/* soft radial glows */}
        <div className="pointer-events-none absolute -right-32 top-1/3 h-[520px] w-[520px] rounded-full bg-[#1D4ED8]/30 blur-[140px]" />
        <div className="pointer-events-none absolute -left-32 bottom-0 h-[420px] w-[420px] rounded-full bg-[#60A5FA]/15 blur-[120px]" />
        {/* subtle dot grid */}
        <div
          className="pointer-events-none absolute inset-0 opacity-[0.07]"
          style={{
            backgroundImage:
              "radial-gradient(circle at 1px 1px, #BFDBFE 1px, transparent 0)",
            backgroundSize: "32px 32px",
          }}
        />

        {/* top brand */}
        <div className="bv-rise relative flex items-center gap-5">
          <img
            src={bvLogo}
            alt="Banco BV"
            className="h-10 w-auto brightness-0 invert"
          />
          <div className="h-8 w-px bg-white/20" />
          <div className="flex flex-col leading-tight">
            <span className="text-[11px] font-bold uppercase tracking-[0.18em] text-white">
              Apuração
            </span>
            <span className="text-[10px] font-medium uppercase tracking-[0.18em] text-white/55">
              Fiscal
            </span>
          </div>
        </div>

        {/* middle content */}
        <div className="relative max-w-md space-y-7">
          <div
            className="bv-rise inline-flex items-center gap-2.5 rounded-full border border-white/15 bg-white/[0.06] px-3.5 py-1.5 backdrop-blur-sm"
            style={{ animationDelay: ".06s" }}
          >
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 shadow-[0_0_10px_rgba(52,211,153,0.6)]" />
            <span className="font-mono text-[10px] font-bold uppercase tracking-[0.22em] text-white/85">
              v4.0
            </span>
            <span className="h-1 w-1 rounded-full bg-white/30" />
            <span className="font-mono text-[10px] font-bold uppercase tracking-[0.22em] text-white/85">
              Tratamento de Contas
            </span>
          </div>

          <h1
            className="bv-rise text-[44px] font-bold leading-[1.05] tracking-[-0.02em]"
            style={{ animationDelay: ".14s" }}
          >
            Fechamento fiscal mensal,{" "}
            <span className="text-[#7FB3FF]">
              do balancete à exportação.
            </span>
          </h1>

          <p
            className="bv-rise max-w-sm text-[15px] leading-relaxed text-blue-100/75"
            style={{ animationDelay: ".22s" }}
          >
            Selecione a empresa, carregue a apuração base e o balancete atual.
            O sistema cruza as bases e libera a reanálise.
          </p>

          <div
            className="bv-rise inline-flex items-center gap-2.5 rounded-lg border border-white/15 bg-white/[0.05] px-3.5 py-2"
            style={{ animationDelay: ".3s" }}
          >
            <CalendarDays className="h-4 w-4 text-[#7FB3FF]" />
            <span className="text-[13px] font-semibold text-white">
              Ciclo {period.label}
            </span>
          </div>
        </div>

        {/* bottom — tag strip with icons */}
        <div className="relative flex items-stretch divide-x divide-white/10 rounded-xl border border-white/10 bg-white/[0.03] backdrop-blur-sm">
          {TAGS.map(({ label, Icon }, i) => (
            <div
              key={label}
              className="bv-rise flex flex-1 flex-col items-center justify-center gap-1.5 px-2 py-3 transition-colors hover:bg-white/[0.05]"
              style={{ animationDelay: `${0.34 + i * 0.04}s` }}
            >
              <Icon className="h-4 w-4 text-white/70" strokeWidth={1.75} />
              <span className="font-mono text-[9px] font-bold uppercase tracking-[0.12em] text-white/65">
                {label}
              </span>
            </div>
          ))}
        </div>
      </section>

      {/* ===== RIGHT — portal ===== */}
      <section className="relative flex flex-col bg-slate-50 px-6 py-10 sm:px-10 lg:px-16">
        {/* top utility bar */}
        <div className="flex w-full items-center justify-between">
          {/* mobile brand */}
          <div className="flex items-center gap-3 lg:hidden">
            <img src={bvLogo} alt="Banco BV" className="h-7 w-auto" />
            <div className="h-6 w-px bg-slate-200" />
            <span className="text-[10px] font-bold uppercase tracking-[0.15em] text-slate-700">
              Apuração Fiscal
            </span>
          </div>
          <div className="hidden lg:block" />
          <button
            type="button"
            className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-[13px] font-medium text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-900"
          >
            <HelpCircle className="h-4 w-4" />
            Ajuda
          </button>
        </div>

        <div className="mx-auto flex w-full max-w-[520px] flex-1 flex-col justify-center py-8">
          {/* heading */}
          <div className="mb-8 text-center">
            <div
              className="bv-rise mb-3 font-mono text-[11px] font-bold uppercase tracking-[0.3em] text-[#003399]"
              style={{ animationDelay: ".05s" }}
            >
              Bem-vindo
            </div>
            <h2
              className="bv-rise text-[36px] font-bold leading-tight tracking-tight text-[#0B1B3B]"
              style={{ animationDelay: ".1s" }}
            >
              Acesso ao portal
            </h2>
            <p
              className="bv-rise mt-2 text-[14px] text-slate-500"
              style={{ animationDelay: ".15s" }}
            >
              Siga os passos abaixo para realizar o fechamento fiscal.
            </p>
          </div>

          {/* step 1 — empresa */}
          <div
            className="bv-rise mb-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-[0_2px_8px_-2px_rgb(15_23_42/0.06)]"
            style={{ animationDelay: ".2s" }}
          >
            <label className="block">
              <span className="mb-3 block text-[13px] font-semibold text-slate-900">
                <span className="text-[#003399]">1.</span> Selecione a empresa
              </span>
              <div className="relative">
                <Building2 className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[#003399]" />
                <select
                  value={empresa}
                  onChange={(e) => setEmpresa(e.target.value)}
                  className="h-12 w-full cursor-pointer appearance-none rounded-xl border border-slate-200 bg-slate-50/60 pl-11 pr-10 text-[14px] font-semibold text-slate-900 outline-none transition-all hover:border-slate-300 focus:border-[#003399] focus:bg-white focus:ring-2 focus:ring-[#003399]/10"
                >
                  {EMPRESAS.map((e) => (
                    <option key={e.id} value={e.id}>
                      {e.nome}
                    </option>
                  ))}
                </select>
                <svg
                  className="pointer-events-none absolute right-4 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M19 9l-7 7-7-7"
                  />
                </svg>
              </div>
            </label>
          </div>

          {/* step 2 — upload */}
          <button
            type="button"
            onClick={() => {
              try { localStorage.setItem("bv:empresa", empresa); } catch { /* noop */ }
              void navigate({ to: "/upload" });
            }}
            className="bv-rise group/card mb-4 flex w-full cursor-pointer items-center gap-4 rounded-2xl border border-slate-200 bg-white p-5 text-left shadow-[0_2px_8px_-2px_rgb(15_23_42/0.06)] transition-all duration-200 hover:-translate-y-1 hover:border-[#003399]/40 hover:shadow-[0_10px_24px_-8px_rgb(0_51_153/0.25)] active:scale-[0.99]"
            style={{ animationDelay: ".27s" }}
          >
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-[#003399]/8 text-[#003399] transition-all duration-200 group-hover/card:scale-110 group-hover/card:bg-[#003399] group-hover/card:text-white">
              <CloudUpload className="h-5 w-5" strokeWidth={1.75} />
            </div>
            <div className="min-w-0 flex-1">
              <h3 className="text-[14px] font-semibold text-slate-900 transition-colors group-hover/card:text-[#003399]">
                <span className="text-[#003399]">2.</span> Carregue os arquivos
              </h3>
              <p className="mt-0.5 text-[13px] text-slate-500">
                Importe o balancete e as planilhas base (.xlsx).
              </p>
            </div>
            <ArrowRight
              className="h-4 w-4 shrink-0 text-slate-300 transition-all duration-200 group-hover/card:translate-x-1 group-hover/card:text-[#003399]"
              strokeWidth={2.25}
            />
          </button>

          {/* step 3 — analyze */}
          <button
            type="button"
            onClick={() => {
              try { localStorage.setItem("bv:empresa", empresa); } catch { /* noop */ }
              void navigate({ to: "/tratamento" });
            }}
            className="bv-rise group/card mb-6 flex w-full cursor-pointer items-center gap-4 rounded-2xl border border-slate-200 bg-white p-5 text-left shadow-[0_2px_8px_-2px_rgb(15_23_42/0.06)] transition-all duration-200 hover:-translate-y-1 hover:border-[#003399]/40 hover:shadow-[0_10px_24px_-8px_rgb(0_51_153/0.25)] active:scale-[0.99]"
            style={{ animationDelay: ".32s" }}
          >
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-[#003399]/8 text-[#003399] transition-all duration-200 group-hover/card:scale-110 group-hover/card:bg-[#003399] group-hover/card:text-white">
              <BarChart3 className="h-5 w-5" strokeWidth={1.75} />
            </div>
            <div className="min-w-0 flex-1">
              <h3 className="text-[14px] font-semibold text-slate-900 transition-colors group-hover/card:text-[#003399]">
                <span className="text-[#003399]">3.</span> Trate e exporte
              </h3>
              <p className="mt-0.5 text-[13px] text-slate-500">
                Reanalise os dados e gere os quadros fiscais.
              </p>
            </div>
            <ArrowRight
              className="h-4 w-4 shrink-0 text-slate-300 transition-all duration-200 group-hover/card:translate-x-1 group-hover/card:text-[#003399]"
              strokeWidth={2.25}
            />
          </button>

          {/* CTA */}
          <button
            type="button"
            onClick={entrar}
            className="bv-rise group flex w-full cursor-pointer items-center justify-center gap-3 rounded-2xl bg-[#003399] px-6 py-4 text-[15px] font-semibold text-white shadow-[0_12px_28px_-10px_rgba(0,51,153,0.45)] transition-all hover:bg-[#002a7a] active:scale-[0.98]"
            style={{ animationDelay: ".34s" }}
          >
            <Rocket className="h-4 w-4 transition-transform group-hover:-translate-y-0.5 group-hover:rotate-12" strokeWidth={2.25} />
            Entrar no sistema
            <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" strokeWidth={2.5} />
          </button>

          {/* security card */}
          <div
            className="bv-rise mt-5 flex items-start gap-3 rounded-xl border border-[#003399]/12 bg-[#003399]/[0.04] p-4"
            style={{ animationDelay: ".4s" }}
          >
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#003399]" />
            <div className="min-w-0">
              <div className="text-[13px] font-semibold text-[#0B1B3B]">
                Segurança e conformidade
              </div>
              <p className="mt-0.5 text-[12px] leading-relaxed text-slate-500">
                Ambiente seguro e em conformidade com as melhores práticas de LGPD.
              </p>
            </div>
          </div>

          {/* footer meta */}
          <p
            className="bv-rise mt-8 text-center text-[11px] font-medium text-slate-400"
            style={{ animationDelay: ".5s" }}
          >
            Banco BV · Apuração Fiscal · v4.0.0
          </p>
        </div>
      </section>
    </div>
  );
}
