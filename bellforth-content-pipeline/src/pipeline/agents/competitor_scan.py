"""Agent 2: Competitor Scanning.

Collects marketing/social content from competitor professional-services
firms (Deloitte, McKinsey, Accenture, PwC, BCG, KPMG, EY, and configurable
others) via compliant sources -- RSS feeds and manually-imported files --
deduplicates against what's already been ingested, and uses the LLM to
extract topic themes, hooks, and format patterns from each new post.

See ``pipeline.sources.base`` for why this avoids scraping social
platforms directly, and the README for the full compliance note.
"""

from __future__ import annotations

import hashlib

import structlog
from pydantic import BaseModel, Field

from pipeline.agents.base import Agent, AgentResult
from pipeline.config import CompetitorSourceConfig, settings
from pipeline.db.models import CompetitorPost
from pipeline.llm.client import LLMError
from pipeline.sources.base import CompetitorSource, RawPost
from pipeline.sources.manual_source import ManualSource
from pipeline.sources.rss_source import RSSSource

logger = structlog.get_logger(__name__)

_SYSTEM_PROMPT = """\
You are a competitive marketing analyst covering the commercial real \
estate (CRE), asset management, technology-enablement, and consulting \
space (firms like Deloitte, McKinsey, Accenture, PwC, BCG, KPMG, EY). You \
are given a single competitor social/marketing post.

Analyze it and return strict JSON with exactly these fields:
- topic_themes: array of strings, the subject-matter themes this post covers
- hooks: array of strings, the attention-grabbing angles/hooks used to open \
or frame the post (e.g. "provocative stat", "contrarian claim", "client story")
- format_pattern: string, the structural format of the post \
(e.g. "listicle", "thought-leadership essay", "stat-led", "case study", \
"question hook")
"""


class CompetitorPostAnalysisSchema(BaseModel):
    """Strict JSON schema the LLM must return for a single competitor post."""

    topic_themes: list[str] = Field(default_factory=list)
    hooks: list[str] = Field(default_factory=list)
    format_pattern: str = Field(default="")


def content_hash(source_url: str | None, text: str) -> str:
    """Stable dedup key: sha256 of source_url + post text."""
    key = f"{source_url or ''}::{text}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def build_source(config: CompetitorSourceConfig) -> CompetitorSource:
    """Instantiate the right :class:`CompetitorSource` for a config entry."""
    if config.type == "rss":
        if not config.feed_url:
            raise ValueError(f"RSS source '{config.name}' is missing feed_url")
        return RSSSource(name=config.name, feed_url=config.feed_url)
    if config.type == "manual":
        if not config.file_path:
            raise ValueError(f"Manual source '{config.name}' is missing file_path")
        return ManualSource(name=config.name, file_path=config.file_path)
    # TODO(official-api-integration): add new source types here as they're
    # built -- see the TODO in pipeline/sources/base.py.
    raise ValueError(f"Unknown competitor source type: {config.type!r}")


class CompetitorScanAgent(Agent):
    """Agent 2: fetches, dedupes, and analyzes competitor posts.

    ``sources`` can be injected directly (used by tests); otherwise it's
    built from ``settings.competitor_sources`` (the ``COMPETITOR_SOURCES``
    env var), skipping any entries with ``enabled=False``.
    """

    name = "competitor_scan"

    def __init__(self, session_factory, llm_client, sources: list[CompetitorSource] | None = None) -> None:
        super().__init__(session_factory, llm_client)
        if sources is not None:
            self.sources = sources
        else:
            self.sources = [
                build_source(cfg) for cfg in settings.competitor_sources if cfg.enabled
            ]

    def run(self, **kwargs) -> AgentResult:
        result = AgentResult(agent_name=self.name)
        self.logger.info("competitor_scan_start", source_count=len(self.sources))

        with self.session_factory() as session:
            for source in self.sources:
                try:
                    raw_posts = source.fetch_posts()
                except Exception as exc:  # noqa: BLE001
                    self.logger.error("competitor_scan_source_failed", source=source.name, error=str(exc))
                    result.errors.append(f"{source.name}: {exc}")
                    continue

                self.logger.info("competitor_scan_source_fetched", source=source.name, count=len(raw_posts))

                for raw_post in raw_posts:
                    try:
                        if self._ingest_post(session, raw_post):
                            result.processed_count += 1
                        else:
                            result.skipped_count += 1
                    except Exception as exc:  # noqa: BLE001
                        self.logger.error(
                            "competitor_scan_post_failed", source=source.name, error=str(exc)
                        )
                        result.errors.append(f"{source.name}: {exc}")
                        result.skipped_count += 1

        self.logger.info(
            "competitor_scan_finish",
            processed=result.processed_count,
            skipped=result.skipped_count,
            errors=len(result.errors),
        )
        return result

    def _ingest_post(self, session, raw_post: RawPost) -> bool:
        """Return True if a new CompetitorPost row was created, False if deduped."""
        hash_ = content_hash(raw_post.source_url, raw_post.post_text)
        exists = session.query(CompetitorPost).filter(CompetitorPost.content_hash == hash_).first()
        if exists:
            return False

        try:
            analysis = self.llm_client.complete_json(
                system=_SYSTEM_PROMPT,
                user=(
                    f"Competitor: {raw_post.competitor_name}\n"
                    f"Platform: {raw_post.platform}\n"
                    f"Post text:\n{raw_post.post_text}"
                ),
                schema=CompetitorPostAnalysisSchema,
            )
        except LLMError as exc:
            raise ValueError(f"LLM analysis failed: {exc}") from exc

        post = CompetitorPost(
            competitor_name=raw_post.competitor_name,
            platform=raw_post.platform,
            source_url=raw_post.source_url,
            post_text=raw_post.post_text,
            published_date=raw_post.published_date,
            topic_themes=analysis.topic_themes,
            hooks=analysis.hooks,
            format_pattern=analysis.format_pattern,
            raw_metadata=raw_post.raw_metadata,
            content_hash=hash_,
        )
        session.add(post)
        session.flush()
        return True
