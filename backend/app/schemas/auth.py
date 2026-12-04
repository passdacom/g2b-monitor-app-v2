from pydantic import Field

from app.schemas import Input


class Login(Input):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=1024, repr=False)


class SettingsUpdate(Input):
    default_bsns_div: str = Field(default="", max_length=20)
    default_status: str = Field(default="", max_length=20)
    default_sort: str = Field(default="bid_clse_date", max_length=20)
    default_use_keywords: bool = True
    default_date_range: int = Field(default=7, ge=0)
    theme: str = Field(default="dark", min_length=1, max_length=20)
    telegram_chat_id: str = Field(default="", max_length=500)
    telegram_enabled: bool = False
    telegram_group_id: int | None = None


def public_user(user):
    return {
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "displayName": user.display_name,
        "createdAt": user.created_at,
    }
