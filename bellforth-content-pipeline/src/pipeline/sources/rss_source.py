"""RSS/Atom competitor source.

Many professional-services firms publish their insights/newsletters as
public RSS or Atom feeds (e.g. Deloitte Insights, McKinsey Insights). This
is content the firm has chosen to syndicate for machine consumption, so
it's a compliant, low-maintenance alternative to scraping social platforms.
``robots.txt`` is still checked before fetching, out of caution.
"""

from __future__ import annotations

import urllib.robotparser
from datetime import datetime, timezone
from urllib.parse import urlparse

import feedparser
import structlog

from pipeline.sources.base import CompetitorSource, RawPost

logger = structlog.get_logger(__name__)


class RSSSource(CompetitorSource):
    """Fetches and normalizes entries from a single RSS/Atom feed URL."""

    def __init__(self, name: str, feed_url: str, platform: str = "rss", **config) -> None:
        super().__init__(name, feed_url=feed_url, platform=platform, **config)
        self.feed_url = feed_url
        self.platform = platform

    def fetch_posts(self) -> list[RawPost]:
        if not self._robots_allowed(self.feed_url):
            logger.warning("rss_source_robots_disallowed", source=self.name, url=self.feed_url)
            return []

        parsed = feedparser.parse(self.feed_url)
        if parsed.bozo and not parsed.entries:
            logger.error(
                "rss_source_parse_failed",
                source=self.name,
                url=self.feed_url,
                error=str(parsed.get("bozo_exception")),
            )
            return []

        posts: list[RawPost] = []
        for entry in parsed.entries:
            text = (entry.get("summary") or entry.get("title") or "").strip()
            if not text:
                continue
            posts.append(
                RawPost(
                    competitor_name=self.name,
                    platform=self.platform,
                    post_text=text,
                    source_url=entry.get("link"),
                    published_date=self._parse_date(entry),
                    raw_metadata={
                        "title": entry.get("title", ""),
                        "tags": [t.get("term") for t in entry.get("tags", [])],
                    },
                )
            )
        return posts

    @staticmethod
    def _parse_date(entry) -> datetime | None:
        struct_time = entry.get("published_parsed") or entry.get("updated_parsed")
        if not struct_time:
            return None
        return datetime(*struct_time[:6], tzinfo=timezone.utc)

    @staticmethod
    def _robots_allowed(url: str) -> bool:
        """Best-effort robots.txt check; fails open if robots.txt is unreachable."""
        try:
            parsed = urlparse(url)
            robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
            rp = urllib.robotparser.RobotFileParser()
            rp.set_url(robots_url)
            rp.read()
            return rp.can_fetch("*", url)
        except Exception:  # noqa: BLE001
            logger.debug("rss_source_robots_check_unavailable", url=url)
            return True
