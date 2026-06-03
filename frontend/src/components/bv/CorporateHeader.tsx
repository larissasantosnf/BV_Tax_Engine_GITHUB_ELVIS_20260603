import { Link } from "@tanstack/react-router";
import { ArrowLeft, CalendarCheck } from "lucide-react";
import { usePeriod } from "@/lib/period-context";
import { PeriodPicker } from "@/components/bv/PeriodPicker";
import bvLogo from "@/assets/banco-bv-logo.png";

export interface CorporateHeaderProps {
  title?: string;
  subtitle?: string;
  periodo?: string;
  fechamento?: string;
  simulada?: boolean;
  back?: { to: string; label?: string };
  onBack?: () => void;
  actions?: React.ReactNode;
}

export function CorporateHeader({
  title = "Banco Votorantim S.A.",
  subtitle,
  periodo,
  fechamento,
  simulada = true,
  back,
  onBack,
  actions,
}: CorporateHeaderProps) {
  const period = usePeriod();
  const fechamentoLabel = fechamento ?? period.fechamento;
  // periodo legado é ignorado em favor do picker dinâmico
  void periodo;
  return (
    <div className="w-full px-6 pt-6 lg:px-10">
      {/* Top row: back + status */}
      <div className="flex items-center justify-between gap-3">
        {back && onBack ? (
          <button
            type="button"
            onClick={onBack}
            className="inline-flex items-center gap-2 rounded-lg border border-border bg-surface px-3 py-2 text-[12px] font-semibold text-ink-2 shadow-[var(--shadow-card)] transition-all hover:border-primary hover:text-primary"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            {back.label ?? "Voltar"}
          </button>
        ) : back ? (
          <Link
            to={back.to}
            className="inline-flex items-center gap-2 rounded-lg border border-border bg-surface px-3 py-2 text-[12px] font-semibold text-ink-2 shadow-[var(--shadow-card)] transition-all hover:border-primary hover:text-primary"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            {back.label ?? "Voltar"}
          </Link>
        ) : (
          <span />
        )}
        <div className="flex items-center gap-2">
          {actions}
          {simulada && (
            <span className="inline-flex items-center gap-2 rounded-full border border-primary/25 bg-primary-soft px-3 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-primary-deep">
              <span className="h-1.5 w-1.5 rounded-full bg-primary shadow-[0_0_8px_var(--primary)]" />
              Simulada
            </span>
          )}
        </div>
      </div>

      {/* Hero row: BV mark + title + period chips */}
      <div className="mt-5 flex flex-wrap items-end justify-between gap-4 border-b border-border pb-6">
        <div className="flex items-center gap-4">
          <BvMark />
          <div>
            <h1 className="font-display text-[1.65rem] font-extrabold leading-[1.05] tracking-tight text-foreground">
              {title}
            </h1>
            {subtitle && (
              <p className="mt-1 max-w-3xl text-[13px] leading-relaxed text-muted-foreground">
                {subtitle}
              </p>
            )}
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <PeriodPicker variant="topbar" />
          <span className="inline-flex items-center gap-2 rounded-full border border-border bg-surface px-4 py-2 text-[12px] font-semibold text-ink-2 shadow-[var(--shadow-card)]">
            <CalendarCheck className="h-3.5 w-3.5 text-primary" />
            Fechamento: {fechamentoLabel}
          </span>
        </div>
      </div>
    </div>
  );
}

function BvMark() {
  return (
    <div className="relative flex h-12 w-12 items-center justify-center rounded-2xl bg-surface ring-1 ring-border shadow-[var(--shadow-card)]">
      <img
        src={bvLogo}
        alt="Banco BV"
        className="h-8 w-8 object-contain"
      />
    </div>
  );
}
