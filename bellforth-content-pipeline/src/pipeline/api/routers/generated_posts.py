"""Generated post listing plus the human review actions: edit, approve, reject,
and fetching a post's sample brand mockup (if Agent 3 generated one for it).
"""

from __future__ import annotations

from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from pipeline.api.deps import get_db
from pipeline.api.schemas import GeneratedPostOut, GeneratedPostUpdate, RejectRequest
from pipeline.db.models import GeneratedPost, PostStatus

router = APIRouter(prefix="/api/generated-posts", tags=["generated-posts"])


def _to_out(row: GeneratedPost) -> GeneratedPostOut:
    return GeneratedPostOut(
        id=row.id,
        platform=row.platform,
        post_copy=row.post_copy,
        hashtags=row.hashtags,
        image_brief=row.image_brief,
        responding_to_theme=row.responding_to_theme,
        source_deck_insight_id=row.source_deck_insight_id,
        source_competitor_post_id=row.source_competitor_post_id,
        status=row.status,
        review_notes=row.review_notes,
        has_mockup=bool(row.mockup_svg_path),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _get_or_404(db: Session, post_id: UUID) -> GeneratedPost:
    post = db.get(GeneratedPost, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Generated post not found")
    return post


@router.get("", response_model=list[GeneratedPostOut])
def list_generated_posts(
    status: PostStatus | None = Query(default=None),
    platform: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[GeneratedPostOut]:
    q = db.query(GeneratedPost)
    if status is not None:
        q = q.filter(GeneratedPost.status == status)
    if platform:
        q = q.filter(GeneratedPost.platform == platform)
    rows = q.order_by(GeneratedPost.created_at.desc()).all()
    return [_to_out(r) for r in rows]


@router.patch("/{post_id}", response_model=GeneratedPostOut)
def update_generated_post(
    post_id: UUID, payload: GeneratedPostUpdate, db: Session = Depends(get_db)
) -> GeneratedPostOut:
    post = _get_or_404(db, post_id)
    if payload.post_copy is not None:
        post.post_copy = payload.post_copy
    if payload.hashtags is not None:
        post.hashtags = payload.hashtags
    db.flush()
    db.refresh(post)
    return _to_out(post)


@router.post("/{post_id}/approve", response_model=GeneratedPostOut)
def approve_generated_post(post_id: UUID, db: Session = Depends(get_db)) -> GeneratedPostOut:
    post = _get_or_404(db, post_id)
    post.status = PostStatus.APPROVED
    db.flush()
    db.refresh(post)
    return _to_out(post)


@router.post("/{post_id}/reject", response_model=GeneratedPostOut)
def reject_generated_post(
    post_id: UUID, payload: RejectRequest, db: Session = Depends(get_db)
) -> GeneratedPostOut:
    post = _get_or_404(db, post_id)
    post.status = PostStatus.REJECTED
    post.review_notes = payload.review_notes
    db.flush()
    db.refresh(post)
    return _to_out(post)


@router.get("/{post_id}/mockup")
def get_generated_post_mockup(post_id: UUID, db: Session = Depends(get_db)) -> Response:
    """Return the raw SVG content of this post's sample brand mockup, if any."""
    post = _get_or_404(db, post_id)
    if not post.mockup_svg_path:
        raise HTTPException(status_code=404, detail="No mockup available for this post")
    path = Path(post.mockup_svg_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Mockup file no longer exists on disk")
    return Response(content=path.read_text(encoding="utf-8"), media_type="image/svg+xml")
