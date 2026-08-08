"use client";

/**
 * React Query hooks wrapping lib/api.ts. Pages/components should use these
 * rather than calling the api client directly, so caching/invalidation stays
 * consistent in one place.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import * as api from "./api";
import type { GeneratedPostUpdate, PostStatus, RejectRequest } from "./types";

export const queryKeys = {
  decks: ["decks"] as const,
  deck: (id: string) => ["decks", id] as const,
  competitorPosts: (filters: { competitor?: string; platform?: string }) =>
    ["competitor-posts", filters] as const,
  generatedPosts: (filters: { status?: PostStatus | "all"; platform?: string }) =>
    ["generated-posts", filters] as const,
  stats: ["stats"] as const,
};

export function useDecks() {
  return useQuery({ queryKey: queryKeys.decks, queryFn: api.getDecks });
}

export function useDeck(id: string | null) {
  return useQuery({
    queryKey: queryKeys.deck(id ?? ""),
    queryFn: () => api.getDeck(id as string),
    enabled: !!id,
  });
}

export function useCompetitorPosts(filters: { competitor?: string; platform?: string } = {}) {
  return useQuery({
    queryKey: queryKeys.competitorPosts(filters),
    queryFn: () => api.getCompetitorPosts(filters),
  });
}

export function useGeneratedPosts(
  filters: { status?: PostStatus | "all"; platform?: string } = {}
) {
  return useQuery({
    queryKey: queryKeys.generatedPosts(filters),
    queryFn: () => api.getGeneratedPosts(filters),
  });
}

export function useStats() {
  return useQuery({ queryKey: queryKeys.stats, queryFn: api.getStats });
}

function useInvalidatePostQueries() {
  const queryClient = useQueryClient();
  return () => {
    queryClient.invalidateQueries({ queryKey: ["generated-posts"] });
    queryClient.invalidateQueries({ queryKey: queryKeys.stats });
  };
}

export function useUpdateGeneratedPost() {
  const invalidate = useInvalidatePostQueries();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: GeneratedPostUpdate }) =>
      api.updateGeneratedPost(id, payload),
    onSuccess: invalidate,
  });
}

export function useApproveGeneratedPost() {
  const invalidate = useInvalidatePostQueries();
  return useMutation({
    mutationFn: (id: string) => api.approveGeneratedPost(id),
    onSuccess: invalidate,
  });
}

export function useRejectGeneratedPost() {
  const invalidate = useInvalidatePostQueries();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: RejectRequest }) =>
      api.rejectGeneratedPost(id, payload),
    onSuccess: invalidate,
  });
}

export function useRunPipeline() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.runPipeline,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.decks });
      queryClient.invalidateQueries({ queryKey: ["competitor-posts"] });
      queryClient.invalidateQueries({ queryKey: ["generated-posts"] });
      queryClient.invalidateQueries({ queryKey: queryKeys.stats });
    },
  });
}
