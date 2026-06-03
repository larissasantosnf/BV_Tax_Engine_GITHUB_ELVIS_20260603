import bvLogo from "@/assets/banco-bv-logo.png";
import { cn } from "@/lib/utils";

export function BvLogo({ className, size = 40 }: { className?: string; size?: number }) {
  return (
    <div
      className={cn(
        "flex items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-[var(--shadow-card)]",
        className,
      )}
      style={{ width: size, height: size }}
    >
      <img src={bvLogo} alt="Banco BV" className="h-[60%] w-[60%] object-contain" />
    </div>
  );
}
