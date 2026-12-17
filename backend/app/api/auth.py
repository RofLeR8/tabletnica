from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.config import get_settings
from app.db import get_db_session
from app.models import IntakeOccurrence, IntakeStatus, NotificationOutbox, User
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, TimezoneUpdate, UserRead
from app.security import create_access_token, hash_password, verify_password
from app.services.scheduling import generate_occurrences_for_date

router = APIRouter(prefix="/auth", tags=["auth"])
COOKIE_NAME = "pill_session"


def set_session_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=settings.jwt_expire_minutes * 60,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        path="/",
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    response: Response,
    session: AsyncSession = Depends(get_db_session),
) -> AuthResponse:
    normalized_email = str(payload.email).strip().lower()
    existing = await session.scalar(select(User.id).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Этот email уже зарегистрирован")

    user = User(
        email=normalized_email,
        password_hash=hash_password(payload.password),
        timezone_name=payload.timezone_name,
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Этот email уже зарегистрирован",
        ) from error
    await session.refresh(user)

    set_session_cookie(response, create_access_token(user.id))
    settings = get_settings()
    return AuthResponse(
        user=UserRead(id=str(user.id), email=user.email, timezone_name=user.timezone_name),
        expires_in=settings.jwt_expire_minutes * 60,
    )


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    response: Response,
    session: AsyncSession = Depends(get_db_session),
) -> AuthResponse:
    normalized_email = str(payload.email).strip().lower()
    user = await session.scalar(select(User).where(User.email == normalized_email))
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Неверный email или пароль")

    set_session_cookie(response, create_access_token(user.id))
    settings = get_settings()
    return AuthResponse(
        user=UserRead(id=str(user.id), email=user.email, timezone_name=user.timezone_name),
        expires_in=settings.jwt_expire_minutes * 60,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response) -> Response:
    settings = get_settings()
    response.delete_cookie(
        key=COOKIE_NAME,
        path="/",
        secure=settings.auth_cookie_secure,
        httponly=True,
        samesite="lax",
    )
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserRead)
async def get_me(user: User = Depends(get_current_user)) -> UserRead:
    return UserRead(id=str(user.id), email=user.email, timezone_name=user.timezone_name)


@router.patch("/timezone", response_model=UserRead)
async def update_timezone(
    payload: TimezoneUpdate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> UserRead:
    if payload.timezone_name != user.timezone_name:
        now = datetime.now(timezone.utc)
        pending_ids = select(IntakeOccurrence.id).where(
            IntakeOccurrence.user_id == user.id,
            IntakeOccurrence.status == IntakeStatus.PENDING,
            IntakeOccurrence.scheduled_at > now,
        )
        await session.execute(delete(NotificationOutbox).where(
            NotificationOutbox.intake_occurrence_id.in_(pending_ids)
        ))
        await session.execute(delete(IntakeOccurrence).where(IntakeOccurrence.id.in_(pending_ids)))
        user.timezone_name = payload.timezone_name
        today = now.astimezone(ZoneInfo(user.timezone_name)).date()
        for offset in range(31):
            await generate_occurrences_for_date(session, user, today + timedelta(days=offset))
        user.scheduling_horizon_through = today + timedelta(days=30)
        await session.commit()
        await session.refresh(user)
    return UserRead(id=str(user.id), email=user.email, timezone_name=user.timezone_name)
