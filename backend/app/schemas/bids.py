from datetime import date
from typing import Literal

from pydantic import BaseModel


class BidQuery(BaseModel):
    page: int = 1
    per_page: int = 30
    offset: int | None = None
    limit: int | None = None
    search: str = ""
    start_date: date | None = None
    end_date: date | None = None
    use_keywords: bool = True
    bsns_div: str = ""
    status: Literal["", "active", "closing", "closed"] = ""
    sort: Literal["bid_clse_date", "bid_ntce_date", "presmpt_prce"] = "bid_clse_date"

    @property
    def size(self):
        return min(50, max(1, self.per_page if self.limit is None else self.limit))

    @property
    def skip(self):
        if self.offset is not None:
            return max(0, self.offset)
        return (max(self.page, 1) - 1) * self.size
