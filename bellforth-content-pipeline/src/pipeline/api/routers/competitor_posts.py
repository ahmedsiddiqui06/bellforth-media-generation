"""Competitor post listing, filterable by competitor name and/or platform."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from pipeline.api.deps import get_db
from pipeline.api.schemas import CompetitorPostOut
from pipeline.db.models import CompetitorPost

router = APIRouter(prefix="/api/competitor-posts", tags=["competitor-posts"])


@router.get("", response_model=list[CompetitorPostOut])
def list_competitor_posts(
    competitor: str | None = Query(default=None, description="Case-insensitive substring match."),
    platform: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[CompetitorPost]:
    q = db.query(CompetitorPost)
    if competitor:
        q = q.filter(CompetitorPost.competitor_name.ilike(f"%{competitor}%"))
    if platform:
        q = q.filter(CompetitorPost.platform == platform)
    return q.order_by(CompetitorPost.created_at.desc()).all()
