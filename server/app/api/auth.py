import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    hash_password,
    hash_refresh_token,
    new_refresh_token_value,
    verify_password,
)
from app.db.models import LoginAudit, RefreshToken, User
from app.db.session import get_db
from app.deps import get_current_user
from app.schemas.auth import TokenResponse, UserLogin, UserOut, UserRegister

router = APIRouter(prefix="/auth", tags=["Auth"])


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:45]
    if request.client:
        return request.client.host[:45]
    return None


def _audit(
    db: Session,
    *,
    user_id: uuid.UUID | None,
    identifier: str,
    success: bool,
    ip: str | None,
) -> None:
    row = LoginAudit(
        user_id=user_id,
        identifier_attempted=identifier[:255],
        success=success,
        ip_address=ip,
    )
    db.add(row)
    db.commit()


def _set_refresh_cookie(response: Response, raw_token: str) -> None:
    settings = get_settings()
    max_age = settings.refresh_token_expire_days * 86400
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=raw_token,
        max_age=max_age,
        httponly=True,
        secure=False,
        samesite="lax",
        path=settings.refresh_cookie_path,
    )


def _clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path=settings.refresh_cookie_path,
    )


def _issue_tokens(db: Session, user: User, response: Response) -> TokenResponse:
    settings = get_settings()
    access = create_access_token(str(user.id))
    raw_refresh = new_refresh_token_value()
    th = hash_refresh_token(raw_refresh)
    expires = datetime.now(tz=UTC) + timedelta(days=settings.refresh_token_expire_days)
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=th,
            expires_at=expires,
        )
    )
    db.commit()
    _set_refresh_cookie(response, raw_refresh)
    return TokenResponse(
        access_token=access,
        user=UserOut.model_validate(user),
    )


@router.post("/register", response_model=TokenResponse)
def register(
    body: UserRegister,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    email_norm = body.email.strip().lower()
    username_norm = body.username.strip()
    if db.query(User).filter(User.username == username_norm).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Логин занят")
    if db.query(User).filter(User.email == email_norm).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email уже зарегистрирован")

    user = User(
        username=username_norm,
        email=email_norm,
        password_hash=hash_password(body.password),
    )
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Не удалось создать пользователя",
        )

    _audit(
        db,
        user_id=user.id,
        identifier=username_norm,
        success=True,
        ip=_client_ip(request),
    )
    return _issue_tokens(db, user, response)


@router.post("/login", response_model=TokenResponse)
def login(
    body: UserLogin,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    ident = body.identifier.strip()
    ip = _client_ip(request)
    user = (
        db.query(User)
        .filter((User.username == ident) | (User.email == ident.lower()))
        .first()
    )
    if not user or not verify_password(body.password, user.password_hash):
        _audit(db, user_id=None, identifier=ident, success=False, ip=ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный логин или пароль",
        )
    _audit(db, user_id=user.id, identifier=ident, success=True, ip=ip)
    return _issue_tokens(db, user, response)


@router.post("/refresh", response_model=TokenResponse)
def refresh_session(request: Request, response: Response, db: Session = Depends(get_db)):
    settings = get_settings()
    raw = request.cookies.get(settings.refresh_cookie_name)
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Нет сессии",
        )
    th = hash_refresh_token(raw)
    row = db.query(RefreshToken).filter(RefreshToken.token_hash == th).first()
    now = datetime.now(tz=UTC)
    if (
        not row
        or row.revoked_at is not None
        or row.expires_at <= now
    ):
        _clear_refresh_cookie(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Сессия недействительна",
        )

    user = db.query(User).filter(User.id == row.user_id).first()
    if not user:
        _clear_refresh_cookie(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Пользователь не найден")

    row.revoked_at = now
    db.commit()
    return _issue_tokens(db, user, response)


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    settings = get_settings()
    raw = request.cookies.get(settings.refresh_cookie_name)
    if raw:
        th = hash_refresh_token(raw)
        row = db.query(RefreshToken).filter(RefreshToken.token_hash == th).first()
        if row:
            row.revoked_at = datetime.now(tz=UTC)
            db.commit()
    _clear_refresh_cookie(response)
    return {"ok": True}


@router.get("/me", response_model=UserOut)
def read_me(current: User = Depends(get_current_user)):
    return UserOut.model_validate(current)
