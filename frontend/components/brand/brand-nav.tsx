"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { useRunPipeline } from "@/lib/hooks";
import { cn } from "@/lib/utils";

const NAV_LINKS = [
  { href: "/", label: "Dashboard" },
  { href: "/decks", label: "Decks" },
  { href: "/competitors", label: "Competitors" },
  { href: "/posts", label: "Generated Posts" },
];

/**
 * Main site nav: white background, bold black "Bellforth" wordmark, nav
 * links, and a purple pill "Run Pipeline" CTA -- present on every page so
 * a run can be triggered from anywhere, not just the dashboard.
 */
export function BrandNav() {
  const pathname = usePathname();
  const runPipeline = useRunPipeline();

  const handleRun = () => {
    const promise = runPipeline.mutateAsync();
    toast.promise(promise, {
      loading: "Running pipeline: intake → scan → generate…",
      success: (result) => {
        const totalProcessed = result.stage_results.reduce(
          (sum, stage) => sum + stage.processed_count,
          0
        );
        return result.ok
          ? `Pipeline run complete — ${totalProcessed} item(s) processed.`
          : "Pipeline run finished with some errors — check stage results.";
      },
      error: "Pipeline run failed. Check the API server logs.",
    });
  };

  return (
    <header className="w-full border-b border-border bg-white">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-4 sm:px-6 lg:px-8">
        <Link href="/" className="text-xl font-extrabold tracking-tight text-foreground">
          Bellforth
        </Link>

        <nav
          className="flex flex-1 flex-wrap items-center justify-center gap-x-6 gap-y-2"
          aria-label="Main"
        >
          {NAV_LINKS.map((link) => {
            const isActive = pathname === link.href;
            return (
              <Link
                key={link.href}
                href={link.href}
                aria-current={isActive ? "page" : undefined}
                className={cn(
                  "text-sm font-medium text-foreground/80 transition-colors hover:text-foreground",
                  isActive && "font-semibold text-brand-purple"
                )}
              >
                {link.label}
              </Link>
            );
          })}
        </nav>

        <Button size="sm" onClick={handleRun} disabled={runPipeline.isPending}>
          {runPipeline.isPending ? "Running…" : "Run Pipeline"}
        </Button>
      </div>
    </header>
  );
}
