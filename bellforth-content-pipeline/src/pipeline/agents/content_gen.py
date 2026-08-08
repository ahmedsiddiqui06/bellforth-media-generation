"""Agent 3: Content Generation.

Generates original, on-brand social posts for Bellforth's own channels,
informed by our deck insights (what we actually offer/how we position
ourselves) and differentiated from competitor themes (never copied from
them). Also produces an ``image_brief`` per post and one sample SVG mockup
so the brand system can be sanity-checked visually.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Iterable

import structlog
from pydantic import BaseModel, Field

from pipeline.agents.base import Agent, AgentResult
from pipeline.config import settings
from pipeline.db.models import CompetitorPost, DeckInsight, GeneratedPost, Platform, PostStatus
from pipeline.llm.client import LLMError

logger = structlog.get_logger(__name__)

# --- Brand system --------------------------------------------------------
# Distilled from the Bellforth homepage reference description in the
# project brief. Every image_brief this agent produces must cite these
# exact values -- see ensure_brand_system_in_brief() below, which enforces
# it programmatically as a safety net on top of the prompt instruction.

BRAND_PRIMARY_NAVY = "#1C1C4E"
BRAND_ACCENT_PURPLE = "#3B1E6D"
BRAND_BACKGROUND_LAVENDER = "#F4F3F7"

BRAND_SYSTEM_SUMMARY = (
    f"Primary color {BRAND_PRIMARY_NAVY} (deep navy/indigo), accent color "
    f"{BRAND_ACCENT_PURPLE} (rich purple, used for all CTAs/buttons), "
    f"backgrounds white and pale lavender-gray {BRAND_BACKGROUND_LAVENDER}, a "
    "faint topographic contour-line pattern as a background texture motif, "
    "heavy bold black sans-serif headlines in a short declarative style, "
    "medium/regular sans-serif body text, generous whitespace, clean "
    "corporate-modern minimal high-contrast layout, confident/modern/"
    "professional-but-approachable tone."
)

PLATFORM_NORMS: dict[Platform, str] = {
    Platform.LINKEDIN: (
        "LinkedIn: thought-leadership tone, 3-6 short paragraphs, can include "
        "a data point or industry insight, ends with a light call-to-action "
        "or question. No hard character limit but keep it skimmable."
    ),
    Platform.TWITTER: (
        "Twitter/X: punchy, single strong idea, STRICT max 280 characters "
        "including hashtags, no line breaks needed, 1-2 hashtags max."
    ),
    Platform.FACEBOOK: (
        "Facebook: conversational, friendly, 2-4 short sentences, can ask a "
        "question to invite comments, avoid overly corporate jargon."
    ),
}

_SYSTEM_PROMPT = f"""\
You are Bellforth's social media copywriter. Bellforth is a commercial \
real estate (CRE) and workplace-solutions firm offering asset management, \
technology-enablement, and consulting services.

Brand voice & visual system (every image_brief you write MUST reflect this \
exactly, using these exact hex colors):
{BRAND_SYSTEM_SUMMARY}

You will be given (1) Bellforth's own messaging assets pulled from our \
pitch decks, and (2) themes/hooks currently trending in competitor \
marketing content. Use (1) as the substance of what you write. Use (2) \
only to understand the competitive landscape and produce posts that are \
CLEARLY DIFFERENTIATED -- never paraphrase or copy competitor copy, never \
reuse their hooks verbatim. Take an original angle.

For each post, also write an image_brief: a detailed description of the \
accompanying visual for a designer/image model to execute, explicitly \
citing the brand colors ({BRAND_PRIMARY_NAVY}, {BRAND_ACCENT_PURPLE}, \
{BRAND_BACKGROUND_LAVENDER}), the topographic contour-line texture motif, \
bold declarative sans-serif headline treatment, and the clean whitespace- \
heavy corporate-modern layout.

Return strict JSON: {{"posts": [{{"post_copy": str, "hashtags": [str], \
"image_brief": str, "responding_to_theme": str}}, ...]}}. \
responding_to_theme should name the competitor theme (if any) this post \
differentiates from, or "" if it's purely offering-led.
"""


class GeneratedPostSchema(BaseModel):
    """Strict JSON schema for a single generated post."""

    post_copy: str = Field(default="")
    hashtags: list[str] = Field(default_factory=list)
    image_brief: str = Field(default="")
    responding_to_theme: str = Field(default="")


class GeneratedPostBatchSchema(BaseModel):
    """Strict JSON schema for a batch of generated posts (one platform)."""

    posts: list[GeneratedPostSchema] = Field(default_factory=list)


def ensure_brand_system_in_brief(image_brief: str) -> str:
    """Guarantee every image_brief cites the exact brand colors + texture.

    The system prompt already instructs the LLM to do this, but this is a
    deterministic safety net: if any of the three brand hex codes are
    missing from the model's output, we append the brand system line
    ourselves so downstream image generation never drifts off-brand.
    """
    brief = (image_brief or "").strip()
    has_all_colors = all(
        color in brief
        for color in (BRAND_PRIMARY_NAVY, BRAND_ACCENT_PURPLE, BRAND_BACKGROUND_LAVENDER)
    )
    if has_all_colors:
        return brief

    brand_line = (
        f"Brand system: primary {BRAND_PRIMARY_NAVY}, accent {BRAND_ACCENT_PURPLE}, "
        f"background {BRAND_BACKGROUND_LAVENDER}, faint topographic contour-line "
        "texture, bold declarative black sans-serif headline, generous whitespace, "
        "clean corporate-modern layout."
    )
    return f"{brief} {brand_line}" if brief else brand_line


class ContentGenerationAgent(Agent):
    """Agent 3: generates on-brand, differentiated social posts per platform.

    Also writes one self-contained SVG mockup (``output/sample_mockup.svg``
    by default) for the first post generated in a run, so the brand system
    can be visually sanity-checked without needing an image model.
    """

    name = "content_gen"

    def __init__(self, session_factory, llm_client, output_dir: str | Path = "output") -> None:
        super().__init__(session_factory, llm_client)
        self.output_dir = Path(output_dir)

    def run(self, platform: str = "all", count: int | None = None, **kwargs) -> AgentResult:
        result = AgentResult(agent_name=self.name)
        n = count or settings.posts_per_platform
        platforms = list(Platform) if platform == "all" else [Platform(platform)]

        self.logger.info("content_gen_start", platforms=[p.value for p in platforms], count=n)

        mockup_path: Path | None = None

        with self.session_factory() as session:
            deck_insights = (
                session.query(DeckInsight).order_by(DeckInsight.created_at.desc()).limit(5).all()
            )
            competitor_posts = (
                session.query(CompetitorPost)
                .order_by(CompetitorPost.created_at.desc())
                .limit(10)
                .all()
            )

            if not deck_insights:
                self.logger.warning("content_gen_no_deck_insights")

            first_generated_post: GeneratedPost | None = None
            source_deck_insight_id = deck_insights[0].id if deck_insights else None
            source_competitor_post_id = competitor_posts[0].id if competitor_posts else None

            for plat in platforms:
                try:
                    posts = self._generate_for_platform(plat, deck_insights, competitor_posts, n)
                except Exception as exc:  # noqa: BLE001
                    self.logger.error("content_gen_platform_failed", platform=plat.value, error=str(exc))
                    result.errors.append(f"{plat.value}: {exc}")
                    continue

                for parsed in posts:
                    row = GeneratedPost(
                        platform=plat,
                        post_copy=parsed.post_copy.strip(),
                        hashtags=parsed.hashtags,
                        image_brief=ensure_brand_system_in_brief(parsed.image_brief),
                        responding_to_theme=parsed.responding_to_theme,
                        source_deck_insight_id=source_deck_insight_id,
                        source_competitor_post_id=source_competitor_post_id,
                        status=PostStatus.DRAFT,
                    )
                    session.add(row)
                    session.flush()
                    result.processed_count += 1
                    if first_generated_post is None:
                        first_generated_post = row

            if first_generated_post is not None:
                try:
                    mockup_path = self._write_sample_mockup(first_generated_post)
                    first_generated_post.mockup_svg_path = str(mockup_path)
                    session.flush()
                except Exception as exc:  # noqa: BLE001
                    self.logger.error("content_gen_mockup_failed", error=str(exc))
                    result.errors.append(f"sample mockup: {exc}")

        self.logger.info(
            "content_gen_finish",
            processed=result.processed_count,
            errors=len(result.errors),
            sample_mockup=str(mockup_path) if mockup_path else None,
        )
        return result

    def _generate_for_platform(
        self,
        plat: Platform,
        deck_insights: list[DeckInsight],
        competitor_posts: list[CompetitorPost],
        n: int,
    ) -> list[GeneratedPostSchema]:
        offerings_block = self._format_deck_insights(deck_insights)
        competitor_block = self._format_competitor_posts(competitor_posts)

        user_prompt = (
            f"Platform: {plat.value}\nPlatform norms: {PLATFORM_NORMS[plat]}\n"
            f"Generate exactly {n} original posts.\n\n"
            f"--- Bellforth messaging assets (from our decks) ---\n{offerings_block}\n\n"
            f"--- Competitor themes/hooks currently trending (differentiate, do NOT copy) ---\n"
            f"{competitor_block}\n"
        )

        try:
            batch = self.llm_client.complete_json(
                system=_SYSTEM_PROMPT, user=user_prompt, schema=GeneratedPostBatchSchema
            )
        except LLMError as exc:
            raise ValueError(f"LLM generation failed: {exc}") from exc

        posts = batch.posts[:n]
        if plat == Platform.TWITTER:
            for p in posts:
                if len(p.post_copy) > 280:
                    self.logger.warning("content_gen_twitter_over_limit", length=len(p.post_copy))
        return posts

    @staticmethod
    def _format_deck_insights(insights: Iterable[DeckInsight]) -> str:
        lines = [
            f"* {ins.title or 'Untitled'}: offerings={ins.core_offerings}, "
            f"value_props={ins.value_propositions}, positioning={ins.positioning_statements}, "
            f"themes={ins.messaging_themes}, tone={ins.tone_descriptors}, "
            f"audience={ins.target_audience}"
            for ins in insights
        ]
        return "\n".join(lines) if lines else "(no deck insights available yet)"

    @staticmethod
    def _format_competitor_posts(posts: Iterable[CompetitorPost]) -> str:
        lines = [
            f"* {p.competitor_name} ({p.platform}): themes={p.topic_themes}, "
            f"hooks={p.hooks}, format={p.format_pattern}"
            for p in posts
        ]
        return "\n".join(lines) if lines else "(no competitor posts scanned yet)"

    def _write_sample_mockup(self, post: GeneratedPost) -> Path:
        """Render one self-contained SVG mockup applying the brand system, so
        it can be opened and eyeballed as a sanity check (per project brief)."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        svg = render_sample_mockup_svg(headline=_headline_from_copy(post.post_copy))
        path = self.output_dir / "sample_mockup.svg"
        path.write_text(svg, encoding="utf-8")
        return path


def _headline_from_copy(post_copy: str) -> str:
    stripped = (post_copy or "").strip()
    first_line = stripped.splitlines()[0] if stripped else "Experience Smarter Real Estate"
    return first_line[:70]


def render_sample_mockup_svg(
    headline: str,
    subheadline: str = "On-brand social visual, generated by the pipeline",
) -> str:
    """Self-contained SVG mockup applying the Bellforth brand system.

    Deep navy top bar, pale lavender background with a faint topographic
    contour-line texture, bold black declarative headline, purple CTA
    pill -- matching the homepage reference description in the brief. This
    is the Agent 3 sanity-check visual: a single self-contained file you
    can open in a browser to confirm the brand system renders correctly.
    """
    width, height = 1200, 627
    contour_paths = []
    for i in range(8):
        y_base = 60 + i * 70
        points = " ".join(
            f"L {x} {y_base + 14 * math.sin((x / 120) + i):.1f}" for x in range(0, width + 40, 40)
        )
        contour_paths.append(
            f'<path d="M -20 {y_base} {points}" fill="none" stroke="#E4E1EC" '
            f'stroke-width="1.5" opacity="0.6" />'
        )
    contour_svg = "\n    ".join(contour_paths)
    safe_headline = _escape_xml(headline)
    safe_subheadline = _escape_xml(subheadline)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <rect width="{width}" height="{height}" fill="{BRAND_BACKGROUND_LAVENDER}" />
  <g>
    {contour_svg}
  </g>
  <rect x="0" y="0" width="{width}" height="10" fill="{BRAND_PRIMARY_NAVY}" />
  <text x="60" y="90" font-family="Arial, Helvetica, sans-serif" font-size="28" font-weight="800" fill="#111111">Bellforth</text>
  <text x="60" y="280" font-family="Arial, Helvetica, sans-serif" font-size="54" font-weight="800" fill="#111111">{safe_headline}</text>
  <text x="60" y="330" font-family="Arial, Helvetica, sans-serif" font-size="20" font-weight="400" fill="#333333">{safe_subheadline}</text>
  <rect x="60" y="380" width="180" height="56" rx="28" ry="28" fill="{BRAND_ACCENT_PURPLE}" />
  <text x="150" y="416" font-family="Arial, Helvetica, sans-serif" font-size="18" font-weight="700" fill="#FFFFFF" text-anchor="middle">Let's Go</text>
  <text x="60" y="{height - 30}" font-family="Arial, Helvetica, sans-serif" font-size="12" fill="#666666">Brand system: {BRAND_PRIMARY_NAVY} / {BRAND_ACCENT_PURPLE} / {BRAND_BACKGROUND_LAVENDER} + topographic contour texture</text>
</svg>
"""


def _escape_xml(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
