"""Tests for the FastAPI layer.

Uses TestClient with a dependency override so every route hits a temp
SQLite DB (the same ``db_engine`` fixture the agent tests use) instead of
whatever DATABASE_URL is configured for real use.
"""

from __future__ import annotations

import uuid
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from pipeline.api.app import app
from pipeline.api.deps import get_db
from pipeline.db.models import (
    CompetitorPost,
    Deck,
    DeckFileType,
    DeckInsight,
    GeneratedPost,
    Platform,
    PostStatus,
)


@pytest.fixture()
def client(db_engine):
    TestSessionLocal = sessionmaker(
        bind=db_engine, autoflush=False, expire_on_commit=False, future=True
    )

    def _override_get_db():
        db = TestSessionLocal()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def _session(db_engine):
    return sessionmaker(bind=db_engine, future=True)()


def _seed_deck_with_insight(db_engine) -> uuid.UUID:
    with _session(db_engine) as session:
        deck = Deck(
            filename="pitch.pptx",
            file_path="/tmp/pitch.pptx",
            file_type=DeckFileType.PPTX,
            raw_text="text",
            processed=True,
        )
        session.add(deck)
        session.flush()
        session.add(
            DeckInsight(
                deck_id=deck.id,
                title="Smarter CRE",
                core_offerings=["Asset management"],
                value_propositions=["value"],
                positioning_statements=["pos"],
                messaging_themes=["theme"],
                tone_descriptors=["confident"],
                target_audience="CFOs",
                visual_style_notes="navy/purple",
            )
        )
        session.commit()
        return deck.id


def _seed_generated_post(db_engine, **overrides) -> uuid.UUID:
    with _session(db_engine) as session:
        post = GeneratedPost(
            platform=overrides.get("platform", Platform.LINKEDIN),
            post_copy=overrides.get("post_copy", "Original copy"),
            hashtags=overrides.get("hashtags", ["#CRE"]),
            image_brief=overrides.get("image_brief", "brief"),
            responding_to_theme="",
            status=overrides.get("status", PostStatus.DRAFT),
            mockup_svg_path=overrides.get("mockup_svg_path"),
        )
        session.add(post)
        session.commit()
        session.refresh(post)
        return post.id


# --- health / decks -----------------------------------------------------------


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_list_decks_empty(client):
    resp = client.get("/api/decks")
    assert resp.status_code == 200
    assert resp.json() == []


def test_deck_detail_includes_insights(client, db_engine):
    deck_id = _seed_deck_with_insight(db_engine)
    resp = client.get(f"/api/decks/{deck_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["filename"] == "pitch.pptx"
    assert len(body["insights"]) == 1
    assert body["insights"][0]["title"] == "Smarter CRE"


def test_deck_detail_404(client):
    resp = client.get(f"/api/decks/{uuid.uuid4()}")
    assert resp.status_code == 404


# --- competitor posts ----------------------------------------------------------


def test_competitor_posts_filters(client, db_engine):
    with _session(db_engine) as session:
        session.add(
            CompetitorPost(
                competitor_name="Deloitte",
                platform="linkedin",
                post_text="Insight A",
                topic_themes=["x"],
                hooks=["y"],
                format_pattern="listicle",
                raw_metadata={},
                content_hash="hash-a",
            )
        )
        session.add(
            CompetitorPost(
                competitor_name="McKinsey",
                platform="twitter",
                post_text="Insight B",
                topic_themes=[],
                hooks=[],
                format_pattern="",
                raw_metadata={},
                content_hash="hash-b",
            )
        )
        session.commit()

    assert len(client.get("/api/competitor-posts").json()) == 2

    resp = client.get("/api/competitor-posts", params={"competitor": "deloitte"})
    assert [p["competitor_name"] for p in resp.json()] == ["Deloitte"]

    resp = client.get("/api/competitor-posts", params={"platform": "twitter"})
    assert [p["competitor_name"] for p in resp.json()] == ["McKinsey"]


# --- generated posts: list / edit / approve / reject / mockup ------------------


def test_list_generated_posts_filters_by_status(client, db_engine):
    _seed_generated_post(db_engine, status=PostStatus.DRAFT)
    _seed_generated_post(db_engine, status=PostStatus.APPROVED)

    assert len(client.get("/api/generated-posts").json()) == 2

    resp = client.get("/api/generated-posts", params={"status": "draft"})
    assert len(resp.json()) == 1
    assert resp.json()[0]["status"] == "draft"


def test_patch_generated_post_updates_copy(client, db_engine):
    post_id = _seed_generated_post(db_engine)
    resp = client.patch(f"/api/generated-posts/{post_id}", json={"post_copy": "Edited copy"})
    assert resp.status_code == 200
    assert resp.json()["post_copy"] == "Edited copy"


def test_patch_generated_post_404(client):
    resp = client.patch(f"/api/generated-posts/{uuid.uuid4()}", json={"post_copy": "x"})
    assert resp.status_code == 404


def test_approve_generated_post(client, db_engine):
    post_id = _seed_generated_post(db_engine)
    resp = client.post(f"/api/generated-posts/{post_id}/approve")
    assert resp.status_code == 200
    assert resp.json()["status"] == "approved"


def test_reject_generated_post_requires_note(client, db_engine):
    post_id = _seed_generated_post(db_engine)

    resp = client.post(f"/api/generated-posts/{post_id}/reject", json={})
    assert resp.status_code == 422  # review_notes is required

    resp = client.post(
        f"/api/generated-posts/{post_id}/reject",
        json={"review_notes": "too close to a competitor's angle"},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "rejected"
    assert resp.json()["review_notes"] == "too close to a competitor's angle"


def test_generated_post_mockup_endpoint(client, db_engine, tmp_path):
    svg_path = tmp_path / "mockup.svg"
    svg_path.write_text("<svg>test</svg>")
    post_id = _seed_generated_post(db_engine, mockup_svg_path=str(svg_path))

    resp = client.get(f"/api/generated-posts/{post_id}/mockup")
    assert resp.status_code == 200
    assert "svg" in resp.headers["content-type"]
    assert "<svg>test</svg>" in resp.text


def test_generated_post_mockup_404_when_none(client, db_engine):
    post_id = _seed_generated_post(db_engine)
    resp = client.get(f"/api/generated-posts/{post_id}/mockup")
    assert resp.status_code == 404


def test_generated_post_has_mockup_flag(client, db_engine, tmp_path):
    svg_path = tmp_path / "mockup.svg"
    svg_path.write_text("<svg>test</svg>")
    _seed_generated_post(db_engine, mockup_svg_path=str(svg_path))
    _seed_generated_post(db_engine)

    posts = {p["has_mockup"] for p in client.get("/api/generated-posts").json()}
    assert posts == {True, False}


# --- stats -----------------------------------------------------------------------


def test_stats_endpoint(client, db_engine):
    _seed_generated_post(db_engine, status=PostStatus.DRAFT)
    _seed_generated_post(db_engine, status=PostStatus.APPROVED)

    body = client.get("/api/stats").json()
    assert body["drafts_awaiting_review"] == 1
    assert body["approved_count"] == 1
    assert body["total_decks"] == 0


# --- pipeline run (mocked end-to-end) -------------------------------------------


def test_run_pipeline_endpoint(client, db_engine, monkeypatch):
    import pipeline.api.routers.pipeline as pipeline_router
    from pipeline.llm.client import LLMClient

    TestSessionLocal = sessionmaker(
        bind=db_engine, autoflush=False, expire_on_commit=False, future=True
    )

    @contextmanager
    def _test_get_session():
        session = TestSessionLocal()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    monkeypatch.setattr(pipeline_router, "get_session", _test_get_session)
    monkeypatch.setattr(pipeline_router, "LLMClient", lambda: LLMClient(mock=True))

    resp = client.post("/api/pipeline/run")
    assert resp.status_code == 200
    body = resp.json()
    assert {s["agent_name"] for s in body["stage_results"]} == {
        "deck_intake",
        "competitor_scan",
        "content_gen",
    }
