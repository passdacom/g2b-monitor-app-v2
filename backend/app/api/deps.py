from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import session_user_id
from app.db.models import User
from app.db.session import get_db

DB = Annotated[Session, Depends(get_db)]


def get_optional_user(request: Request, db: DB):
    user_id = session_user_id(request.cookies.get(get_settings().SESSION_COOKIE_NAME))
    return db.get(User, user_id) if user_id is not None else None


OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def require_user(user: OptionalUser):
    if user is None:
        raise HTTPException(401, "Login required")
    return user


CurrentUser = Annotated[User, Depends(require_user)]


def require_admin(user: CurrentUser):
    if user.role != "admin" and user.username != "admin":
        raise HTTPException(403, "Administrator required")
    return user


Admin = Annotated[User, Depends(require_admin)]
