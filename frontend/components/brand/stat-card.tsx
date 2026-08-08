import { cn } from "@/lib/utils";

/**
 * Rounded white summary tile for the dashboard's stat row. Pass either
 * `value` (once loaded) or omit it while `isLoading` to render a skeleton.
 */
export function StatCard({
  label,
  value,
  isLoading,
  accent = "navy",
}: {
  label: string;
  value: number | string;
  isLoading?: boolean;
  accent?: "navy" | "purple";
}) {
  return (
    <div className="rounded-2xl border border-border bg-white p-6 shadow-sm">
      <p className="text-sm font-medium text-muted-foreground">{label}</p>
      {isLoading ? (
        <div className="mt-2 h-9 w-16 animate-pulse rounded-md bg-muted" />
      ) : (
        <p
          className={cn(
            "mt-1 text-4xl font-extrabold tracking-tight",
            accent === "navy" ? "text-brand-navy" : "text-brand-purple"
          )}
        >
          {value}
        </p>
      )}
    </div>
  );
}
