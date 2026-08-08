import { cn } from "@/lib/utils";

/**
 * Small pill for a single tag -- messaging themes, tone descriptors,
 * hashtags, competitor hooks, etc. Reused across Decks, Competitors, and
 * Generated Posts wherever the backend hands back a list[str].
 */
export function ThemeChip({
  children,
  variant = "default",
  className,
}: {
  children: React.ReactNode;
  variant?: "default" | "navy" | "purple";
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-1 text-xs font-medium",
        variant === "default" && "bg-brand-bg text-foreground/80",
        variant === "navy" && "bg-brand-navy/10 text-brand-navy",
        variant === "purple" && "bg-brand-purple/10 text-brand-purple",
        className
      )}
    >
      {children}
    </span>
  );
}
