from itsdangerous import BadData, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from app.core.config import get_settings

hash_password = generate_password_hash
verify_password = check_password_hash


def serializer():
    return URLSafeTimedSerializer(get_settings().SECRET_KEY, salt="g2b-session")


def session_user_id(cookie: str | None) -> int | None:
    if cookie:
        try:
            data = serializer().loads(cookie, max_age=get_settings().SESSION_LIFETIME_DAYS * 86400)
        except BadData:
            return None
        if isinstance(data, dict) and type(data.get("user_id")) is int:
            return data["user_id"]
    return None
