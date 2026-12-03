from datetime import UTC, datetime
from typing import Annotated

from sqlalchemy import func
from sqlalchemy.orm import DeclarativeBase, mapped_column


def utcnow():
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


PrimaryKey = Annotated[int, mapped_column(primary_key=True)]
CreatedAt = Annotated[datetime | None, mapped_column(default=utcnow, server_default=func.now())]
UpdatedAt = Annotated[
    datetime | None, mapped_column(default=utcnow, onupdate=utcnow, server_default=func.now())
]
