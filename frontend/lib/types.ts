/**
 * TypeScript mirrors of the FastAPI response schemas
 * (src/pipeline/api/schemas.py). Keep these in sync by hand -- there's no
 * codegen step, so if a backend schema field changes, update it here too.
 */

export type DeckFileType = "pptx" | "pdf" | "png" | "jpg" | "jpeg";
export type PostStatus = "draft" | "approved" | "rejected" | "published";
export type Platform = "linkedin" | "twitter" | "facebook";

export interface DeckOut {
  id: string;
  filename: string;
  file_path: string;
  file_type: DeckFileType;
  target_company: string | null;
  target_industry: string | null;
  processed: boolean;
  created_at: string;
  updated_at: string;
}

export interface DeckInsightOut {
  id: string;
  deck_id: string;
  title: string | null;
  core_offerings: string[];
  value_propositions: string[];
  positioning_statements: string[];
  messaging_themes: string[];
  tone_descriptors: string[];
  target_audience: string | null;
  visual_style_notes: string | null;
  created_at: string;
}

export interface DeckDetailOut extends DeckOut {
  raw_text: string | null;
  insights: DeckInsightOut[];
}

export interface CompetitorPostOut {
  id: string;
  competitor_name: string;
  platform: string;
  source_url: string | null;
  post_text: string;
  published_date: string | null;
  topic_themes: string[];
  hooks: string[];
  format_pattern: string | null;
  created_at: string;
}

export interface GeneratedPostOut {
  id: string;
  platform: Platform;
  post_copy: string;
  hashtags: string[];
  image_brief: string | null;
  responding_to_theme: string | null;
  source_deck_insight_id: string | null;
  source_competitor_post_id: string | null;
  status: PostStatus;
  review_notes: string | null;
  has_mockup: boolean;
  created_at: string;
  updated_at: string;
}

export interface GeneratedPostUpdate {
  post_copy?: string;
  hashtags?: string[];
}

export interface RejectRequest {
  review_notes: string;
}

export interface StageResultOut {
  agent_name: string;
  processed_count: number;
  skipped_count: number;
  errors: string[];
}

export interface PipelineRunOut {
  ok: boolean;
  stage_results: StageResultOut[];
}

export interface StatsOut {
  total_decks: number;
  total_competitor_posts: number;
  drafts_awaiting_review: number;
  approved_count: number;
  rejected_count: number;
  published_count: number;
}
