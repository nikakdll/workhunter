from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from fastapi import APIRouter, Depends, HTTPException
from starlette.responses import Response

from app.db.models import FavoriteVacancy, User
from app.db.session import get_db
from app.deps import get_current_user
from app.schemas.favorites import (
    FavoriteOut,
    FavoriteStatusOut,
    FavoriteStatusRequest,
    FavoriteToggleIn,
    FavoriteToggleOut,
)

router = APIRouter(prefix="/favorites", tags=["Favorites"])


def _vacancy_key(source: str, external_id: str) -> str:
    return f"{source}|{external_id}"


@router.get("", response_model=list[FavoriteOut])
def list_favorites(
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(FavoriteVacancy)
        .filter(FavoriteVacancy.user_id == current.id)
        .order_by(FavoriteVacancy.created_at.desc())
        .all()
    )
    return [FavoriteOut.model_validate(r) for r in rows]


@router.post("/status", response_model=FavoriteStatusOut)
def favorites_status(
    body: FavoriteStatusRequest,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not body.vacancies:
        return FavoriteStatusOut(keys=[])

    pairs = [(v.source, str(v.external_id).strip()) for v in body.vacancies]
    conditions = [
        and_(FavoriteVacancy.source == s, FavoriteVacancy.external_id == e)
        for s, e in pairs
    ]

    rows = (
        db.query(FavoriteVacancy)
        .filter(
            FavoriteVacancy.user_id == current.id,
            or_(*conditions) if len(conditions) > 1 else conditions[0],
        )
        .all()
    )
    keys = [_vacancy_key(r.source, r.external_id) for r in rows]
    return FavoriteStatusOut(keys=keys)


@router.post("/toggle", response_model=FavoriteToggleOut)
def toggle_favorite(
    body: FavoriteToggleIn,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ext = str(body.external_id).strip()
    src = body.source.strip()

    existing = (
        db.query(FavoriteVacancy)
        .filter(
            FavoriteVacancy.user_id == current.id,
            FavoriteVacancy.source == src,
            FavoriteVacancy.external_id == ext,
        )
        .first()
    )

    if existing:
        db.delete(existing)
        db.commit()
        return FavoriteToggleOut(favorited=False, id=None)

    row = FavoriteVacancy(
        user_id=current.id,
        source=src,
        external_id=ext,
        vacancy_url=body.vacancy_url,
        title_snapshot=body.title_snapshot,
        company_snapshot=body.company_snapshot,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return FavoriteToggleOut(favorited=True, id=row.id)


@router.delete("/{favorite_id}")
def delete_favorite(
    favorite_id: int,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(FavoriteVacancy)
        .filter(
            FavoriteVacancy.id == favorite_id,
            FavoriteVacancy.user_id == current.id,
        )
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Не найдено")
    db.delete(row)
    db.commit()
    return Response(status_code=204)
