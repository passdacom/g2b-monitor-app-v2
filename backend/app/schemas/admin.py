from datetime import date
from typing import Literal

from pydantic import AliasChoices, Field, model_validator

from app.schemas import Input
from app.schemas.auth import Login


class CreateUser(Login):
    display_name: str | None = Field(default=None, max_length=100)
    role: Literal["user", "admin"] = "user"


class Password(Input):
    password: str = Field(min_length=1, max_length=1024, repr=False)


class SystemOptions(Input):
    max_future_days: int = Field(ge=0, le=36500)


LogType = Literal["app", "worker", "crawl"]


class ClearLog(Input):
    type: LogType = "app"


class CrawlParams(Input):
    start_date: date | None = None
    end_date: date | None = None
    days: int = Field(default=1, ge=1, le=36500)
    chunk_days: int = Field(default=7, ge=1, le=31)
    targets: list[Literal["bids", "successful_bids"]] = Field(
        default=["bids", "successful_bids"], min_length=1
    )
    bsns_div_cd: Literal["1", "2", "3", "5"] | None = None

    @model_validator(mode="after")
    def check_dates(self):
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValueError("start_date must precede end_date")
        return self


class QueueCrawl(CrawlParams):
    job_type: Literal["manual", "batch", "historical"] = Field(
        default="manual", validation_alias=AliasChoices("jobType", "job_type", "type")
    )
    params: CrawlParams | None = None


class BatchStart(CrawlParams):
    resume: bool = False
    start_date: date | None = date(2025, 1, 1)
    bsns_div_cd: Literal["1", "2", "3", "5"] | None = "5"
