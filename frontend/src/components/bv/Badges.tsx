import { cn } from "@/lib/utils";

export function AltCalcBadge({ alt, calc }: { alt?: boolean; calc?: boolean }) {
  if (!alt && !calc) return null;
  return (
    <span className="ml-1 inline-flex items-center gap-0.5 align-middle">
      {alt && (
        <span className="rounded-sm bg-warning-soft px-1 py-px text-[8px] font-bold uppercase leading-none tracking-wider text-warning-foreground/80">
          ALT
        </span>
      )}
      {calc && (
        <span className="rounded-sm bg-info-soft px-1 py-px text-[8px] font-bold uppercase leading-none tracking-wider text-primary-deep">
          CALC
        </span>
      )}
    </span>
  );
}

export function StatusChip({
  tone = "info",
  children,
  dot = true,
  className,
}: {
  tone?: "info" | "success" | "danger" | "warning" | "neutral";
  children: React.ReactNode;
  dot?: boolean;
  className?: string;
}) {
  const map = {
    info: "bg-info-soft text-primary-deep",
    success: "bg-success-soft text-success",
    danger: "bg-destructive-soft text-destructive",
    warning: "bg-warning-soft text-warning-foreground",
    neutral: "bg-muted text-muted-foreground",
  } as const;
  const dotMap = {
    info: "bg-primary",
    success: "bg-success",
    danger: "bg-destructive",
    warning: "bg-warning",
    neutral: "bg-muted-foreground",
  } as const;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-2 rounded-full px-3 py-1 text-xs font-medium",
        map[tone],
        className,
      )}
    >
      {dot && <span className={cn("h-1.5 w-1.5 rounded-full", dotMap[tone])} />}
      {children}
    </span>
  );
}

export function PeriodPill({
  icon: Icon,
  children,
}: {
  icon?: React.ComponentType<{ className?: string }>;
  children: React.ReactNode;
}) {
  return (
    <span className="inline-flex items-center gap-2 rounded-full border border-info/20 bg-info-soft px-3.5 py-1.5 text-xs font-medium text-primary-deep">
      {Icon && <Icon className="h-3.5 w-3.5" />}
      {children}
    </span>
  );
}
