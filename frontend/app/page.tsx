"use client";

import Link from "next/link";
import { ArrowRight, FileStack, Inbox, Sparkles } from "lucide-react";
import { toast } from "sonner";

import { EmptyState } from "@/components/brand/empty-state";
import { PlatformBadge } from "@/components/brand/platform-badge";
import { StatCard } from "@/components/brand/stat-card";
import { TopographicBackground } from "@/components/brand/topographic-background";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useGeneratedPosts, useRunPipeline, useStats } from "@/lib/hooks";

export default function DashboardPage() {
  const { data: stats, isLoading: statsLoading } = useStats();
  const { data: recentDrafts, isLoading: draftsLoading } = useGeneratedPosts({ status: "draft" });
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

  const topDrafts = (recentDrafts ?? []).slice(0, 5);

  return (
    <div>
      {/* Hero */}
      <section className="relative overflow-hidden bg-brand-bg">
        <TopographicBackground className="text-brand-contour" />
        <div className="relative mx-auto max-w-7xl px-4 py-20 text-center sm:px-6 lg:px-8">
          <h1 className="text-4xl font-extrabold tracking-tight text-foreground sm:text-6xl">
            Experience Smarter Content Review
          </h1>
          <p className="mx-auto mt-4 max-w-xl text-lg text-muted-foreground">
            Ingest pitch decks, scan competitor marketing, and review every AI-generated
            post before it ever goes near a channel.
          </p>
          <div className="mt-8">
            <Button size="lg" onClick={handleRun} disabled={runPipeline.isPending}>
              <Sparkles className="h-4 w-4" />
              {runPipeline.isPending ? "Running Pipeline…" : "Run Pipeline"}
            </Button>
          </div>
        </div>
      </section>

      {/* Stats */}
      <section className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            label="Decks ingested"
            value={stats?.total_decks ?? 0}
            isLoading={statsLoading}
            accent="navy"
          />
          <StatCard
            label="Competitor posts scanned"
            value={stats?.total_competitor_posts ?? 0}
            isLoading={statsLoading}
            accent="navy"
          />
          <StatCard
            label="Drafts awaiting review"
            value={stats?.drafts_awaiting_review ?? 0}
            isLoading={statsLoading}
            accent="purple"
          />
          <StatCard
            label="Posts approved"
            value={stats?.approved_count ?? 0}
            isLoading={statsLoading}
            accent="purple"
          />
        </div>
      </section>

      {/* Recent drafts */}
      <section className="mx-auto max-w-7xl px-4 pb-20 sm:px-6 lg:px-8">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-xl font-bold text-foreground">Recent drafts</h2>
          <Link
            href="/posts"
            className="inline-flex items-center gap-1 text-sm font-semibold text-brand-purple hover:underline"
          >
            Review all posts
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        {draftsLoading ? (
          <div className="space-y-3">
            {Array.from({ length: 3 }).map((_, i) => (
              <Skeleton key={i} className="h-20 w-full rounded-2xl" />
            ))}
          </div>
        ) : topDrafts.length === 0 ? (
          <EmptyState
            icon={Inbox}
            title="No drafts awaiting review"
            description="Run the pipeline to generate new on-brand social posts from your decks and competitor scans."
          />
        ) : (
          <div className="space-y-3">
            {topDrafts.map((post) => (
              <Card key={post.id}>
                <CardContent className="flex flex-col gap-2 p-5 sm:flex-row sm:items-center sm:justify-between">
                  <div className="flex items-start gap-3">
                    <PlatformBadge platform={post.platform} />
                    <p className="line-clamp-2 text-sm text-foreground">{post.post_copy}</p>
                  </div>
                  <Link
                    href="/posts"
                    className="shrink-0 text-sm font-semibold text-brand-purple hover:underline"
                  >
                    Review →
                  </Link>
                </CardContent>
              </Card>
            ))}
          </div>
        )}

        {!draftsLoading && topDrafts.length === 0 && stats && stats.total_decks === 0 && (
          <div className="mt-6 flex items-center gap-3 text-sm text-muted-foreground">
            <FileStack className="h-4 w-4" />
            No decks ingested yet -- head to the Decks page or run the pipeline with a deck
            path configured on the backend.
          </div>
        )}
      </section>
    </div>
  );
}
