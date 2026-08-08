"use client";

import { useState } from "react";
import { Megaphone, Search } from "lucide-react";

import { EmptyState } from "@/components/brand/empty-state";
import { PlatformBadge } from "@/components/brand/platform-badge";
import { ThemeChip } from "@/components/brand/theme-chip";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useCompetitorPosts } from "@/lib/hooks";

const PLATFORM_OPTIONS = [
  { value: "all", label: "All platforms" },
  { value: "linkedin", label: "LinkedIn" },
  { value: "twitter", label: "X / Twitter" },
  { value: "facebook", label: "Facebook" },
  { value: "rss", label: "RSS" },
];

export default function CompetitorsPage() {
  const [competitor, setCompetitor] = useState("");
  const [platform, setPlatform] = useState("all");

  const { data: posts, isLoading } = useCompetitorPosts({
    competitor: competitor || undefined,
    platform: platform === "all" ? undefined : platform,
  });

  return (
    <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
      <header className="mb-8">
        <h1 className="text-3xl font-extrabold tracking-tight text-foreground">
          Competitor Posts
        </h1>
        <p className="mt-1 text-muted-foreground">
          Marketing content scanned by Agent 2, with extracted themes, hooks, and format
          patterns.
        </p>
      </header>

      <div className="mb-6 flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            placeholder="Filter by competitor name…"
            value={competitor}
            onChange={(e) => setCompetitor(e.target.value)}
            className="pl-9"
            aria-label="Filter by competitor name"
          />
        </div>
        <Select value={platform} onValueChange={setPlatform}>
          <SelectTrigger className="sm:w-56" aria-label="Filter by platform">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {PLATFORM_OPTIONS.map((opt) => (
              <SelectItem key={opt.value} value={opt.value}>
                {opt.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-48 w-full rounded-2xl" />
          ))}
        </div>
      ) : !posts || posts.length === 0 ? (
        <EmptyState
          icon={Megaphone}
          title="No competitor posts found"
          description={
            competitor || platform !== "all"
              ? "Try clearing the filters, or run the pipeline to scan for new posts."
              : "Run the pipeline, or configure COMPETITOR_SOURCES on the backend, to start scanning."
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {posts.map((post) => (
            <Card key={post.id}>
              <CardContent className="flex h-full flex-col gap-3 p-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-bold text-foreground">{post.competitor_name}</span>
                  <PlatformBadge platform={post.platform} />
                </div>

                <p className="flex-1 text-sm leading-relaxed text-foreground">{post.post_text}</p>

                {post.published_date && (
                  <p className="text-xs text-muted-foreground">
                    Published {new Date(post.published_date).toLocaleDateString()}
                  </p>
                )}

                {post.format_pattern && (
                  <ThemeChip variant="navy" className="self-start">
                    {post.format_pattern}
                  </ThemeChip>
                )}

                {(post.topic_themes.length > 0 || post.hooks.length > 0) && (
                  <div className="flex flex-wrap gap-1.5 border-t border-border pt-3">
                    {post.topic_themes.map((theme, i) => (
                      <ThemeChip key={`theme-${i}`}>{theme}</ThemeChip>
                    ))}
                    {post.hooks.map((hook, i) => (
                      <ThemeChip key={`hook-${i}`} variant="purple">
                        {hook}
                      </ThemeChip>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
