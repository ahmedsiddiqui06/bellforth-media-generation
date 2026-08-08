"""Deck endpoints: list, and detail (with deck_insights)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from pipeline.api.deps import get_db
from pipeline.api.schemas import DeckDetailOut, DeckOut
from pipeline.db.models import Deck

router = APIRouter(prefix="/api/decks", tags=["decks"])


@router.get("", response_model=list[DeckOut])
def list_decks(db: Session = Depends(get_db)) -> list[Deck]:
    return db.query(Deck).order_by(Deck.created_at.desc()).all()


@router.get("/{deck_id}", response_model=DeckDetailOut)
def get_deck(deck_id: UUID, db: Session = Depends(get_db)) -> Deck:
    deck = db.get(Deck, deck_id)
    if deck is None:
        raise HTTPException(status_code=404, detail="Deck not found")
    return deck
