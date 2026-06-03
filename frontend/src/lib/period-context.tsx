import { createContext, useContext, useEffect, useMemo, useState } from "react";

const MESES = [
  "Janeiro",
  "Fevereiro",
  "Março",
  "Abril",
  "Maio",
  "Junho",
  "Julho",
  "Agosto",
  "Setembro",
  "Outubro",
  "Novembro",
  "Dezembro",
] as const;

const MESES_CURTOS = [
  "jan",
  "fev",
  "mar",
  "abr",
  "mai",
  "jun",
  "jul",
  "ago",
  "set",
  "out",
  "nov",
  "dez",
] as const;

export interface Period {
  /** 1-12 */
  month: number;
  year: number;
  confirmed?: boolean;
}

interface PeriodCtx extends Period {
  setPeriod: (p: Period) => void;
  confirmPeriod: () => void;
  /** "Abril 2026" */
  label: string;
  /** "04/2026" */
  short: string;
  /** "30/04/2026" — último dia do mês */
  fechamento: string;
  /** "abr2026" */
  slug: string;
  monthName: string;
}

const Ctx = createContext<PeriodCtx | null>(null);

const STORAGE_KEY = "bv:period";
const DEFAULT: Period = { month: 4, year: 2026 };

function load(): Period {
  if (typeof window === "undefined") return DEFAULT;
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return DEFAULT;
    const parsed = JSON.parse(raw) as Period;
    if (
      typeof parsed.month === "number" &&
      typeof parsed.year === "number" &&
      parsed.month >= 1 &&
      parsed.month <= 12
    ) {
      return parsed;
    }
  } catch {
    /* noop */
  }
  return DEFAULT;
}

export function PeriodProvider({ children }: { children: React.ReactNode }) {
  const [period, setPeriodState] = useState<Period>(DEFAULT);

  useEffect(() => {
    setPeriodState(load());
  }, []);

  const setPeriod = (p: Period) => {
    const next = { month: p.month, year: p.year, confirmed: true };
    setPeriodState(next);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      localStorage.removeItem("bv:session_id");
      localStorage.removeItem("bv:detection");
      localStorage.removeItem("bv:demo_state");
    } catch {
      /* noop */
    }
  };

  const confirmPeriod = () => {
    const next = { ...period, confirmed: true };
    setPeriodState(next);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      /* noop */
    }
  };

  const value = useMemo<PeriodCtx>(() => {
    const monthName = MESES[period.month - 1];
    const mm = String(period.month).padStart(2, "0");
    const lastDay = new Date(period.year, period.month, 0).getDate();
    return {
      ...period,
      setPeriod,
      confirmPeriod,
      label: `${monthName} ${period.year}`,
      short: `${mm}/${period.year}`,
      fechamento: `${String(lastDay).padStart(2, "0")}/${mm}/${period.year}`,
      slug: `${MESES_CURTOS[period.month - 1]}${period.year}`,
      monthName,
    };
  }, [period]);

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function usePeriod() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("usePeriod must be used inside PeriodProvider");
  return ctx;
}

export const PERIOD_MONTHS = MESES;
