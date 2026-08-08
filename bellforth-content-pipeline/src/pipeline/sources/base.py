"""Pluggable competitor content source interface.

By design, this project does **not** scrape social platforms directly.
Scraping LinkedIn, X, etc. against their will is a Terms of Service risk
(see README for the compliance note). Instead every source implements the
same small interface -- ``fetch_posts() -> list[RawPost]`` -- and the two
shipped implementations (:class:`~pipeline.sources.rss_source.RSSSource`,
:class:`~pipeline.sources.manual_source.ManualSource`) only touch public
RSS/Atom feeds and hand-curated local files.

To add an official, compliant integration (e.g. the LinkedIn Marketing
API once you have partner access), subclass :class:`CompetitorSource` and
register it in the source factory in
``pipeline.agents.competitor_scan.build_source`` -- see the ``# TODO``
there.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class RawPost:
    """A single competitor post as fetched from a source, pre-LLM-analysis."""

    competitor_name: str
    platform: str
    post_text: str
    source_url: str | None = None
    published_date: datetime | None = None
    raw_metadata: dict = field(default_factory=dict)


class CompetitorSource(ABC):
    """Base class for anything that can produce a list of :class:`RawPost`.

    Parameters
    ----------
    name:
        Human-readable competitor/source name, e.g. "Deloitte Insights".
    config:
        Source-specific keyword args (``feed_url`` for RSS, ``file_path``
        for manual) -- kept on ``self.config`` for introspection/logging.
    """

    def __init__(self, name: str, **config) -> None:
        self.name = name
        self.config = config

    @abstractmethod
    def fetch_posts(self) -> list[RawPost]:
        """Fetch and return all currently-available posts from this source.

        Implementations should raise on hard failures (network error,
        malformed file) rather than silently returning an empty list, so
        the calling agent can log and count the failure -- except for
        expected "no data available" cases (e.g. an empty feed), which
        should return ``[]``.
        """
        raise NotImplementedError

    # TODO(official-api-integration): To plug in an official platform API
    # (e.g. LinkedIn Marketing API, X API v2) once you have proper
    # credentialed/partner access:
    #   1. Subclass CompetitorSource here, e.g. `class LinkedInAPISource(...)`.
    #   2. Implement fetch_posts() using the platform's official SDK/API
    #      with OAuth credentials read from `pipeline.config.settings`.
    #   3. Add a new `type` literal (e.g. "linkedin_api") to
    #      `CompetitorSourceConfig` in pipeline/config.py.
    #   4. Register it in `build_source()` in
    #      pipeline/agents/competitor_scan.py.
    # Do NOT implement direct HTML scraping of LinkedIn/X/Facebook here --
    # see the README's ToS/compliance note.
