/**
 * Thin fetch wrapper around the FastAPI backend. Every function here maps
 * 1:1 to an endpoint in src/pipeline/api/routers/. Base URL comes from
 * NEXT_PUBLIC_API_URL (see .env.local.example / README).
 */
import type {
  CompetitorPostOut,
  DeckDetailOut,
  DeckOut,
  GeneratedPostOut,
  GeneratedPostUpdate,
  PipelineRunOut,
  PostStatus,
  RejectRequest,
  StatsOut,
} from "./types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });

  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail ?? JSON.stringify(body);
    } catch {
      // response wasn't JSON; fall back to statusText
    }
    throw new ApiError(detail, res.status);
  }

  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

function query(params: Record<string, string | undefined>): string {
  const entries = Object.entries(params).filter(([, v]) => v !== undefined && v !== "");
  if (entries.length === 0) return "";
  return `?${new URLSearchParams(entries as [string, string][]).toString()}`;
}

// --- Decks -----------------------------------------------------------------

export const getDecks = () => request<DeckOut[]>("/api/decks");
export const getDeck = (id: string) => request<DeckDetailOut>(`/api/decks/${id}`);

// --- Competitor posts ---------------------------------------------------------

export const getCompetitorPosts = (filters: { competitor?: string; platform?: string } = {}) =>
  request<CompetitorPostOut[]>(`/api/competitor-posts${query(filters)}`);

// --- Generated posts -----------------------------------------------------------

export const getGeneratedPosts = (
  filters: { status?: PostStatus | "all"; platform?: string } = {}
) =>
  request<GeneratedPostOut[]>(
    `/api/generated-posts${query({
      status: filters.status && filters.status !== "all" ? filters.status : undefined,
      platform: filters.platform,
    })}`
  );

export const updateGeneratedPost = (id: string, payload: GeneratedPostUpdate) =>
  request<GeneratedPostOut>(`/api/generated-posts/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });

export const approveGeneratedPost = (id: string) =>
  request<GeneratedPostOut>(`/api/generated-posts/${id}/approve`, { method: "POST" });

export const rejectGeneratedPost = (id: string, payload: RejectRequest) =>
  request<GeneratedPostOut>(`/api/generated-posts/${id}/reject`, {
    method: "POST",
    body: JSON.stringify(payload),
  });

export const getGeneratedPostMockupUrl = (id: string) =>
  `${API_BASE_URL}/api/generated-posts/${id}/mockup`;

// --- Pipeline / stats -----------------------------------------------------------

export const runPipeline = () => request<PipelineRunOut>("/api/pipeline/run", { method: "POST" });
export const getStats = () => request<StatsOut>("/api/stats");
