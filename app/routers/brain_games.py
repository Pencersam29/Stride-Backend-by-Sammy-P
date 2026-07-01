import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_current_user, require_site_admin_write
from ..models.content import BrainGame
from ..schemas.content import BrainGameCreate, BrainGameUpdate, BrainGameResponse, BrainGameListResponse

router = APIRouter(prefix="/brain-games", tags=["Brain Games"])


@router.get("", response_model=BrainGameListResponse, summary="List brain games")
def list_brain_games(
    is_active: bool = Query(True),
    game_type: str = Query(None),
    difficulty: str = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(BrainGame)
    if is_active is not None:
        q = q.filter(BrainGame.is_active == is_active)
    if game_type:
        q = q.filter(BrainGame.game_type == game_type)
    if difficulty:
        q = q.filter(BrainGame.difficulty == difficulty)
    total = q.count()
    items = q.offset(skip).limit(limit).all()
    return BrainGameListResponse(items=[BrainGameResponse.model_validate(g) for g in items], total=total)


@router.post("", response_model=BrainGameResponse, status_code=201, summary="Create brain game (admin)")
def create_brain_game(
    body: BrainGameCreate,
    admin=Depends(require_site_admin_write),
    db: Session = Depends(get_db),
):
    game = BrainGame(**body.model_dump(), created_by=admin.id)
    db.add(game)
    db.commit()
    db.refresh(game)
    return BrainGameResponse.model_validate(game)


@router.get("/{game_id}", response_model=BrainGameResponse, summary="Get brain game by ID")
def get_brain_game(
    game_id: uuid.UUID,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    game = db.query(BrainGame).filter(BrainGame.id == game_id).first()
    if not game:
        raise HTTPException(status_code=404, detail="Brain game not found")
    return BrainGameResponse.model_validate(game)


@router.patch("/{game_id}", response_model=BrainGameResponse, summary="Update brain game (admin)")
def update_brain_game(
    game_id: uuid.UUID,
    body: BrainGameUpdate,
    admin=Depends(require_site_admin_write),
    db: Session = Depends(get_db),
):
    game = db.query(BrainGame).filter(BrainGame.id == game_id).first()
    if not game:
        raise HTTPException(status_code=404, detail="Brain game not found")
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(game, field, value)
    db.commit()
    db.refresh(game)
    return BrainGameResponse.model_validate(game)


@router.delete("/{game_id}", status_code=204, summary="Deactivate brain game (admin)")
def delete_brain_game(
    game_id: uuid.UUID,
    admin=Depends(require_site_admin_write),
    db: Session = Depends(get_db),
):
    game = db.query(BrainGame).filter(BrainGame.id == game_id).first()
    if not game:
        raise HTTPException(status_code=404, detail="Brain game not found")
    game.is_active = False
    db.commit()
