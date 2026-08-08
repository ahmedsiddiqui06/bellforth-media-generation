"""Dashboard summary counts."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from pipeline.api.deps import get_db
from pipeline.api.schemas import StatsOut
from pipeline.db.models import CompetitorPost, Deck, GeneratedPost, PostStatus

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("", response_model=StatsOut)
def get_stats(db: Session = Depends(get_db)) -> StatsOut:
    def _count_status(status: PostStatus) -> int:
        return (
            db.query(func.count(GeneratedPost.id))
            .filter(GeneratedPost.status == status)
            .scalar()
            or 0
        )

    return StatsOut(
        total_decks=db.query(func.count(Deck.id)).scalar() or 0,
        total_competitor_posts=db.query(func.count(CompetitorPost.id)).scalar() or 0,
        drafts_awaiting_review=_count_status(PostStatus.DRAFT),
        approved_count=_count_status(PostStatus.APPROVED),
        rejected_count=_count_status(PostStatus.REJECTED),
        published_count=_count_status(PostStatus.PUBLISHED),
    )
