"use client";

import { useStats } from "@/lib/hooks";

/**
 * Full-width navy utility strip at the very top of every page, mirroring
 * the Bellforth site's promo/status banner. Here it surfaces live review
 * status pulled from the API instead of a marketing message.
 */
export function BrandBanner() {
  const { data: stats, isLoading, isError } = useStats();

  return (
    <div className="w-full bg-brand-navy px-4 py-2 text-white sm:px-6 lg:px-8">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-x-4 gap-y-1 text-xs font-medium sm:text-sm">
        <span>Bellforth Content Pipeline — Review Dashboard</span>
        <span aria-live="polite" className="text-white/90">
          {isLoading && "Loading status…"}
          {isError && "Status unavailable"}
          {stats &&
            `${stats.drafts_awaiting_review} post${stats.drafts_awaiting_review === 1 ? "" : "s"} awaiting review`}
        </span>
      </div>
    </div>
  );
}
