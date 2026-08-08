"""Tests for Agent 2 (competitor scanning) and its sources."""

from __future__ import annotations

import json

from pipeline.agents.competitor_scan import CompetitorScanAgent, content_hash
from pipeline.db.models import CompetitorPost
from pipeline.sources.base import CompetitorSource, RawPost
from pipeline.sources.manual_source import ManualSource

ANALYSIS_JSON = json.dumps(
    {
        "topic_themes": ["workplace strategy", "AI adoption"],
        "hooks": ["provocative stat"],
        "format_pattern": "stat-led",
    }
)


class FakeSource(CompetitorSource):
    """In-memory CompetitorSource for agent-level tests."""

    def __init__(self, name: str, posts: list[RawPost]) -> None:
        super().__init__(name)
        self._posts = posts

    def fetch_posts(self) -> list[RawPost]:
        return self._posts


def _post(text: str = "Hot take on CRE trends.", url: str = "https://example.com/p1") -> RawPost:
    return RawPost(
        competitor_name="Acme Consulting",
        platform="linkedin",
        post_text=text,
        source_url=url,
    )


# --- ManualSource -----------------------------------------------------------


def test_manual_source_reads_json(tmp_path):
    file_path = tmp_path / "posts.json"
    file_path.write_text(
        json.dumps(
            [
                {
                    "competitor_name": "Deloitte",
                    "platform": "linkedin",
                    "post_text": "Five trends reshaping CRE.",
                    "source_url": "https://example.com/a",
                    "published_date": "2026-01-15T00:00:00",
                    "likes": 42,
                }
            ]
        )
    )
    source = ManualSource(name="Manual Import", file_path=str(file_path))
    posts = source.fetch_posts()

    assert len(posts) == 1
    assert posts[0].competitor_name == "Deloitte"
    assert posts[0].raw_metadata == {"likes": 42}


def test_manual_source_reads_csv(tmp_path):
    file_path = tmp_path / "posts.csv"
    file_path.write_text(
        "competitor_name,platform,post_text,source_url\n"
        "McKinsey,twitter,Short punchy take.,https://example.com/b\n"
    )
    source = ManualSource(name="Manual Import", file_path=str(file_path))
    posts = source.fetch_posts()

    assert len(posts) == 1
    assert posts[0].competitor_name == "McKinsey"
    assert posts[0].platform == "twitter"


def test_manual_source_missing_file_returns_empty(tmp_path):
    source = ManualSource(name="Manual Import", file_path=str(tmp_path / "nope.json"))
    assert source.fetch_posts() == []


def test_manual_source_skips_rows_without_post_text(tmp_path):
    file_path = tmp_path / "posts.json"
    file_path.write_text(json.dumps([{"competitor_name": "Deloitte", "platform": "linkedin"}]))
    source = ManualSource(name="Manual Import", file_path=str(file_path))
    assert source.fetch_posts() == []


# --- RSSSource ---------------------------------------------------------------


def test_rss_source_parses_entries(monkeypatch):
    from pipeline.sources import rss_source as rss_module

    class FakeParsed:
        bozo = False
        entries = [
            {
                "summary": "Insight into the future of asset management.",
                "title": "Future of Asset Management",
                "link": "https://example.com/insight-1",
                "published_parsed": (2026, 1, 15, 12, 0, 0, 0, 0, 0),
                "tags": [{"term": "asset-management"}],
            }
        ]

        def get(self, key, default=None):
            return getattr(self, key, default)

    monkeypatch.setattr(rss_module.feedparser, "parse", lambda url: FakeParsed())
    monkeypatch.setattr(rss_module.RSSSource, "_robots_allowed", staticmethod(lambda url: True))

    source = rss_module.RSSSource(name="Deloitte Insights", feed_url="https://example.com/rss")
    posts = source.fetch_posts()

    assert len(posts) == 1
    assert posts[0].post_text == "Insight into the future of asset management."
    assert posts[0].source_url == "https://example.com/insight-1"
    assert posts[0].published_date is not None


def test_rss_source_respects_robots_disallow(monkeypatch):
    from pipeline.sources import rss_source as rss_module

    monkeypatch.setattr(rss_module.RSSSource, "_robots_allowed", staticmethod(lambda url: False))
    called = {"parsed": False}

    def _fake_parse(url):
        called["parsed"] = True
        raise AssertionError("feedparser.parse should not be called when robots.txt disallows")

    monkeypatch.setattr(rss_module.feedparser, "parse", _fake_parse)

    source = rss_module.RSSSource(name="Blocked Co", feed_url="https://example.com/rss")
    posts = source.fetch_posts()

    assert posts == []
    assert called["parsed"] is False


# --- content_hash / dedup -----------------------------------------------------


def test_content_hash_is_stable_and_url_text_sensitive():
    h1 = content_hash("https://example.com/a", "same text")
    h2 = content_hash("https://example.com/a", "same text")
    h3 = content_hash("https://example.com/b", "same text")
    assert h1 == h2
    assert h1 != h3


# --- CompetitorScanAgent -------------------------------------------------------


def test_agent_ingests_new_posts(session_factory, mock_llm):
    mock_llm.queue_mock_response(ANALYSIS_JSON)
    source = FakeSource("Acme Consulting", [_post()])
    agent = CompetitorScanAgent(session_factory=session_factory, llm_client=mock_llm, sources=[source])

    result = agent.run()

    assert result.processed_count == 1
    assert result.errors == []

    with session_factory() as session:
        posts = session.query(CompetitorPost).all()
        assert len(posts) == 1
        assert posts[0].topic_themes == ["workplace strategy", "AI adoption"]
        assert posts[0].format_pattern == "stat-led"


def test_agent_deduplicates_existing_posts(session_factory, mock_llm):
    raw = _post()
    with session_factory() as session:
        session.add(
            CompetitorPost(
                competitor_name=raw.competitor_name,
                platform=raw.platform,
                source_url=raw.source_url,
                post_text=raw.post_text,
                topic_themes=[],
                hooks=[],
                format_pattern="",
                raw_metadata={},
                content_hash=content_hash(raw.source_url, raw.post_text),
            )
        )

    source = FakeSource("Acme Consulting", [raw])
    agent = CompetitorScanAgent(session_factory=session_factory, llm_client=mock_llm, sources=[source])
    result = agent.run()

    assert result.processed_count == 0
    assert result.skipped_count == 1

    with session_factory() as session:
        assert session.query(CompetitorPost).count() == 1


def test_agent_continues_after_one_source_fails(session_factory, mock_llm):
    class BrokenSource(CompetitorSource):
        def fetch_posts(self):
            raise RuntimeError("network unreachable")

    mock_llm.queue_mock_response(ANALYSIS_JSON)
    good_source = FakeSource("Acme Consulting", [_post()])
    broken_source = BrokenSource("Broken Co")

    agent = CompetitorScanAgent(
        session_factory=session_factory, llm_client=mock_llm, sources=[broken_source, good_source]
    )
    result = agent.run()

    assert result.processed_count == 1
    assert len(result.errors) == 1
    assert "Broken Co" in result.errors[0]
