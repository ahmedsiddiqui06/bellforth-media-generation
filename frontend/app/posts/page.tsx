"use client";

import { useState } from "react";
import { FilePenLine } from "lucide-react";

import { EmptyState } from "@/components/brand/empty-state";
import { PostCard } from "@/components/brand/post-card";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useGeneratedPosts } from "@/lib/hooks";
import type { PostStatus } from "@/lib/types";

const STATUS_TABS: { value: PostStatus | "all"; label: string }[] = [
  { value: "draft", label: "Draft" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
  { value: "published", label: "Published" },
  { value: "all", label: "All" },
];

const EMPTY_COPY: Record<PostStatus | "all", { title: string; description: string }> = {
  draft: {
    title: "No drafts awaiting review",
    description: "Run the pipeline to generate new on-brand posts from your decks and competitor scans.",
  },
  approved: { title: "No approved posts yet", description: "Approved posts will show up here." },
  rejected: { title: "No rejected posts", description: "Rejected posts, with their notes, will show up here." },
  published: { title: "No published posts", description: "Publishing happens outside this dashboard, once a post is approved." },
  all: { title: "No generated posts yet", description: "Run the pipeline to generate your first batch of on-brand posts." },
};

export default function GeneratedPostsPage() {
  const [status, setStatus] = useState<PostStatus | "all">("draft");
  const { data: posts, isLoading } = useGeneratedPosts({ status });

  return (
    <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
      <header className="mb-6">
        <h1 className="text-3xl font-extrabold tracking-tight text-foreground">Generated Posts</h1>
        <p className="mt-1 text-muted-foreground">
          Review, edit, approve, or reject every post Agent 3 generated. Nothing publishes
          automatically.
        </p>
      </header>

      <Tabs value={status} onValueChange={(v) => setStatus(v as PostStatus | "all")} className="mb-8">
        <TabsList>
          {STATUS_TABS.map((tab) => (
            <TabsTrigger key={tab.value} value={tab.value}>
              {tab.label}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>

      {isLoading ? (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-72 w-full rounded-2xl" />
          ))}
        </div>
      ) : !posts || posts.length === 0 ? (
        <EmptyState icon={FilePenLine} {...EMPTY_COPY[status]} />
      ) : (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
          {posts.map((post) => (
            <PostCard key={post.id} post={post} />
          ))}
        </div>
      )}
    </div>
  );
}
