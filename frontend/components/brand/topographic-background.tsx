"use client";

import { useId } from "react";

import { cn } from "@/lib/utils";

/**
 * The Bellforth site's signature texture: faint, concentric wavy contour
 * lines, like a topographic map, used as a subtle background motif behind
 * hero/header areas. Renders as an absolutely-positioned full-bleed SVG --
 * place it inside a `relative` container behind your content (z-0), with
 * your content at a higher z-index.
 */
export function TopographicBackground({ className }: { className?: string }) {
  const patternId = useId();

  return (
    <svg
      aria-hidden="true"
      focusable="false"
      className={cn("pointer-events-none absolute inset-0 h-full w-full", className)}
      preserveAspectRatio="none"
    >
      <defs>
        <pattern id={patternId} width="200" height="90" patternUnits="userSpaceOnUse">
          <path
            d="M-10 20 Q 40 -5 90 20 T 190 20 T 290 20"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.25"
            opacity="0.5"
          />
          <path
            d="M-10 45 Q 40 20 90 45 T 190 45 T 290 45"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.25"
            opacity="0.4"
          />
          <path
            d="M-10 70 Q 40 45 90 70 T 190 70 T 290 70"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.25"
            opacity="0.35"
          />
        </pattern>
      </defs>
      <rect width="100%" height="100%" fill={`url(#${patternId})`} className="text-brand-contour" />
    </svg>
  );
}
