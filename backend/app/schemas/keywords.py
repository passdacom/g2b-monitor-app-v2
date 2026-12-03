from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.schemas import Input


class GroupInput(Input):
    group_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
    ]


class KeywordInput(Input):
    keyword: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    keyword_type: Literal["include", "exclude"] = "include"
    category: str | None = Field(default=None, max_length=50)
