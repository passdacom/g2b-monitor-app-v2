from pydantic import Field

from app.schemas import Input


class FavoriteInput(Input):
    bid_ntce_no: str = Field(min_length=1, max_length=50)
