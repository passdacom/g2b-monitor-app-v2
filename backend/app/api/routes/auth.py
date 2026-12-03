from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import select

from app.api.deps import DB, CurrentUser, OptionalUser
from app.core.config import get_settings
from app.core.security import serializer, verify_password
from app.db.models import User, UserSettings
from app.db.session import insert_for
from app.schemas import fields
from app.schemas.auth import Login, SettingsUpdate, public_user
from app.services.keyword_service import owned_group

router = APIRouter(prefix="/auth")


@router.post("/login")
def login(payload: Login, response: Response, db: DB):
    user = db.scalar(select(User).where(User.username == payload.username))
    if not user or not verify_password(user.password_hash, payload.password):
        raise HTTPException(401, "Invalid username or password")
    settings = get_settings()
    response.set_cookie(
        settings.SESSION_COOKIE_NAME,
        serializer().dumps({"user_id": user.id}),
        max_age=settings.SESSION_LIFETIME_DAYS * 86400,
        httponly=True,
        samesite="lax",
        secure=settings.COOKIE_SECURE,
    )
    return public_user(user)


@router.post("/logout")
def logout(response: Response):
    settings = get_settings()
    response.delete_cookie(
        settings.SESSION_COOKIE_NAME, httponly=True, samesite="lax", secure=settings.COOKIE_SECURE
    )
    return {"success": True}


@router.get("/me")
def me(user: OptionalUser):
    return {"user": public_user(user) if user else None}


def user_settings(db, user_id):
    stmt = select(UserSettings).where(UserSettings.user_id == user_id)
    row = db.scalar(stmt)
    if row is None:
        insert = insert_for(db.get_bind(), UserSettings).values(user_id=user_id)
        db.execute(insert.on_conflict_do_nothing(index_elements=["user_id"]))
        row = db.scalars(stmt).one()
    return row


@router.get("/settings")
def read_settings(db: DB, user: CurrentUser):
    row = user_settings(db, user.id)
    db.commit()
    return fields(row)


@router.post("/settings")
@router.put("/settings")
def save_settings(payload: SettingsUpdate, db: DB, user: CurrentUser):
    if payload.telegram_group_id is not None:
        owned_group(db, user.id, payload.telegram_group_id)
    row = user_settings(db, user.id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
    db.commit()
    return fields(row)
