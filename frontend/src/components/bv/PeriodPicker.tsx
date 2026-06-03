import { useEffect, useRef, useState } from "react";
import { Calendar, Check, ChevronDown, ChevronLeft, ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";
import { PERIOD_MONTHS, usePeriod } from "@/lib/period-context";

interface Props {
  variant?: "topbar" | "light";
  className?: string;
}

export function PeriodPicker({ variant = "topbar", className }: Props) {
  const { month, year, label, setPeriod } = usePeriod();
  const [open, setOpen] = useState(false);
  const [draftYear, setDraftYear] = useState(year);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (open) setDraftYear(year);
  }, [open, year]);

  useEffect(() => {
    if (!open) return;
    const onClick = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const triggerCls =
    variant === "topbar"
      ? "inline-flex items-center gap-2 rounded-lg border border-border bg-surface px-3 py-1.5 text-[12px] font-semibold text-foreground transition-colors hover:border-primary hover:text-primary"
      : "inline-flex items-center gap-2 rounded-md border border-slate-200 bg-white px-3 py-1.5 text-[12px] font-semibold text-slate-700 transition-colors hover:border-[#1D4ED8] hover:text-[#1D4ED8]";

  return (
    <div ref={ref} className={cn("relative", className)}>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className={triggerCls}
        aria-haspopup="dialog"
        aria-expanded={open}
      >
        <Calendar className="h-3.5 w-3.5 text-[#1D4ED8]" />
        <span className="font-mono text-[11px] uppercase tracking-wider">Período</span>
        <span className="text-foreground/90">{label}</span>
        <ChevronDown
          className={cn(
            "h-3 w-3 text-slate-400 transition-transform",
            open && "rotate-180",
          )}
        />
      </button>

      {open && (
        <div className="absolute right-0 top-full z-50 mt-2 w-[280px] overflow-hidden rounded-xl border border-slate-200 bg-white shadow-[0_16px_40px_rgba(15,23,42,0.12)]">
          <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50/60 px-3 py-2">
            <button
              type="button"
              onClick={() => setDraftYear((y) => y - 1)}
              className="flex h-7 w-7 items-center justify-center rounded-md text-slate-500 hover:bg-white hover:text-[#1D4ED8]"
            >
              <ChevronLeft className="h-3.5 w-3.5" />
            </button>
            <div className="font-display text-[13px] font-bold tracking-tight text-slate-900 tabular-nums">
              {draftYear}
            </div>
            <button
              type="button"
              onClick={() => setDraftYear((y) => y + 1)}
              className="flex h-7 w-7 items-center justify-center rounded-md text-slate-500 hover:bg-white hover:text-[#1D4ED8]"
            >
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="grid grid-cols-3 gap-1.5 p-3">
            {PERIOD_MONTHS.map((m, i) => {
              const idx = i + 1;
              const selected = idx === month && draftYear === year;
              return (
                <button
                  key={m}
                  type="button"
                  onClick={() => {
                    setPeriod({ month: idx, year: draftYear });
                    setOpen(false);
                  }}
                  className={cn(
                    "relative rounded-md px-2 py-2 text-[11px] font-semibold capitalize transition-all",
                    selected
                      ? "bg-[#1D4ED8] text-white shadow-sm"
                      : "text-slate-700 hover:bg-[#DBEAFE] hover:text-[#1D4ED8]",
                  )}
                >
                  {m.slice(0, 3).toLowerCase()}
                  {selected && (
                    <Check className="absolute right-1 top-1 h-2.5 w-2.5 text-white/90" />
                  )}
                </button>
              );
            })}
          </div>

          <div className="flex items-center justify-between border-t border-slate-100 bg-slate-50/60 px-3 py-2">
            <button
              type="button"
              onClick={() => {
                const now = new Date();
                setPeriod({ month: now.getMonth() + 1, year: now.getFullYear() });
                setOpen(false);
              }}
              className="text-[11px] font-semibold text-slate-500 hover:text-[#1D4ED8]"
            >
              Mês atual
            </button>
            <span className="font-mono text-[10px] uppercase tracking-widest text-slate-400">
              Apuração
            </span>
          </div>
        </div>
      )}
    </div>
  );
}
