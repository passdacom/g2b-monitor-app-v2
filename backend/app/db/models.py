from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAt, PrimaryKey, UpdatedAt


class User(Base):
    __tablename__ = "users"
    id: Mapped[PrimaryKey] = mapped_column()
    username: Mapped[str] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(256))
    display_name: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[CreatedAt]
    role: Mapped[str] = mapped_column(String(20), default="user", server_default="user")


class Favorite(Base):
    __tablename__ = "favorites"
    id: Mapped[PrimaryKey] = mapped_column()
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    bid_ntce_no: Mapped[str] = mapped_column(String(50))
    created_at: Mapped[CreatedAt]
    __table_args__ = (UniqueConstraint("user_id", "bid_ntce_no"),)


class KeywordGroup(Base):
    __tablename__ = "keyword_groups"
    id: Mapped[PrimaryKey] = mapped_column()
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    group_name: Mapped[str] = mapped_column(String(50))
    is_active: Mapped[bool | None] = mapped_column(default=False)
    created_at: Mapped[CreatedAt]


class BidNotice(Base):
    __tablename__ = "bid_notices"
    id: Mapped[PrimaryKey] = mapped_column()
    bid_ntce_no: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    bid_ntce_ord: Mapped[str | None] = mapped_column(String(10))
    bid_ntce_nm: Mapped[str | None] = mapped_column(Text)
    bid_ntce_sttus_nm: Mapped[str | None] = mapped_column(String(50))
    bsns_div_nm: Mapped[str | None] = mapped_column(String(20), index=True)
    bid_ntce_date: Mapped[str | None] = mapped_column(String(10), index=True)
    bid_ntce_bgn: Mapped[str | None] = mapped_column(String(10))
    bid_begin_date: Mapped[str | None] = mapped_column(String(10))
    bid_begin_tm: Mapped[str | None] = mapped_column(String(10))
    bid_clse_date: Mapped[str | None] = mapped_column(String(10), index=True)
    bid_clse_tm: Mapped[str | None] = mapped_column(String(10))
    openg_date: Mapped[str | None] = mapped_column(String(10))
    openg_tm: Mapped[str | None] = mapped_column(String(10))
    asign_bdgt_amt: Mapped[int | None] = mapped_column(BigInteger)
    presmpt_prce: Mapped[int | None] = mapped_column(BigInteger)
    ntce_instt_nm: Mapped[str | None] = mapped_column(String(200), index=True)
    ntce_instt_cd: Mapped[str | None] = mapped_column(String(20))
    ntce_instt_ofcl_nm: Mapped[str | None] = mapped_column(String(50))
    ntce_instt_ofcl_tel: Mapped[str | None] = mapped_column(String(30))
    ntce_instt_ofcl_email: Mapped[str | None] = mapped_column(String(100))
    dmnd_instt_nm: Mapped[str | None] = mapped_column(String(200))
    dmnd_instt_cd: Mapped[str | None] = mapped_column(String(20))
    intrntnl_bid_yn: Mapped[str | None] = mapped_column(String(5))
    elctrn_bid_yn: Mapped[str | None] = mapped_column(String(5))
    cntrct_cncls_sttus_nm: Mapped[str | None] = mapped_column(String(50))
    cntrct_cncls_mthd_nm: Mapped[str | None] = mapped_column(String(50))
    bidwinr_dcsn_mthd_nm: Mapped[str | None] = mapped_column(String(50))
    bid_ntce_url: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[UpdatedAt]
    __table_args__ = (
        Index("ix_bid_notice_date_id", bid_ntce_date.desc(), id.desc()),
        Index("ix_bid_close_date_id", bid_clse_date.desc(), id.desc()),
        Index("ix_bid_div_close_date", bsns_div_nm, bid_clse_date.desc()),
        Index("ix_bid_agency_notice_date", ntce_instt_nm, bid_ntce_date.desc()),
    )


class SuccessfulBid(Base):
    __tablename__ = "successful_bids"
    id: Mapped[PrimaryKey] = mapped_column()
    bid_ntce_no: Mapped[str] = mapped_column(String(20), index=True, unique=True)
    bid_ntce_ord: Mapped[str | None] = mapped_column(String(10))
    bid_ntce_nm: Mapped[str | None] = mapped_column(Text)
    bsns_div_nm: Mapped[str | None] = mapped_column(String(20))
    sucsfbid_cmpny_nm: Mapped[str | None] = mapped_column(String(200))
    sucsfbid_amt: Mapped[int | None] = mapped_column(BigInteger)
    sucsfbid_rate: Mapped[float | None]
    ntce_instt_nm: Mapped[str | None] = mapped_column(String(200))
    ntce_instt_cd: Mapped[str | None] = mapped_column(String(20))
    openg_date: Mapped[str | None] = mapped_column(String(10))
    openg_tm: Mapped[str | None] = mapped_column(String(10))
    cntrct_cncls_sttus_nm: Mapped[str | None] = mapped_column(String(50))
    cntrct_cncls_mthd_nm: Mapped[str | None] = mapped_column(String(50))
    bidwinr_dcsn_mthd_nm: Mapped[str | None] = mapped_column(String(50))
    fail_reason: Mapped[str | None] = mapped_column(String(200))
    prtcpt_cnum: Mapped[int | None]
    created_at: Mapped[CreatedAt]
    participation_retry_count: Mapped[int] = mapped_column(default=0, server_default="0")
    participation_last_tried_at: Mapped[datetime | None]
    __table_args__ = (Index("ix_success_open_date_id", openg_date.desc(), id.desc()),)


class FilterKeyword(Base):
    __tablename__ = "filter_keywords"
    id: Mapped[PrimaryKey] = mapped_column()
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    group_id: Mapped[int | None] = mapped_column(
        ForeignKey("keyword_groups.id", ondelete="CASCADE")
    )
    keyword: Mapped[str] = mapped_column(String(100))
    keyword_type: Mapped[str] = mapped_column(String(20))
    category: Mapped[str | None] = mapped_column(String(50))
    is_active: Mapped[bool | None] = mapped_column(default=True)
    created_at: Mapped[CreatedAt]
    __table_args__ = (
        CheckConstraint("keyword_type IN ('include', 'exclude')", name="ck_filter_keywords_type"),
    )


class BidParticipation(Base):
    __tablename__ = "bid_participations"
    id: Mapped[PrimaryKey] = mapped_column()
    bid_ntce_no: Mapped[str] = mapped_column(
        String(20), ForeignKey("successful_bids.bid_ntce_no", ondelete="CASCADE"), index=True
    )
    rank: Mapped[int | None]
    bsns_no: Mapped[str | None] = mapped_column(String(20))
    cmpny_nm: Mapped[str | None] = mapped_column(String(200))
    ceo_nm: Mapped[str | None] = mapped_column(String(50))
    bid_amt: Mapped[int | None] = mapped_column(BigInteger)
    bid_rate: Mapped[float | None]
    sucsf_yn: Mapped[str | None] = mapped_column(String(5))
    note: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[CreatedAt]
    __table_args__ = (Index("ix_participation_notice_rank", "bid_ntce_no", "rank"),)


class SystemSetting(Base):
    __tablename__ = "system_settings"
    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[str | None] = mapped_column(String(500))
    description: Mapped[str | None] = mapped_column(String(200))
    updated_at: Mapped[UpdatedAt]


class UserSettings(Base):
    __tablename__ = "user_settings"
    id: Mapped[PrimaryKey] = mapped_column()
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    default_bsns_div: Mapped[str | None] = mapped_column(String(20), default="")
    default_status: Mapped[str | None] = mapped_column(String(20), default="")
    default_sort: Mapped[str | None] = mapped_column(String(20), default="bid_clse_date")
    default_use_keywords: Mapped[bool | None] = mapped_column(default=True)
    default_date_range: Mapped[int | None] = mapped_column(default=7)
    telegram_chat_id: Mapped[str | None] = mapped_column(String(500), default="")
    telegram_enabled: Mapped[bool | None] = mapped_column(default=False)
    telegram_group_id: Mapped[int | None]
    updated_at: Mapped[UpdatedAt]
    theme: Mapped[str] = mapped_column(String(20), default="dark", server_default="dark")


class CrawlJob(Base):
    __tablename__ = "crawl_jobs"
    id: Mapped[PrimaryKey] = mapped_column()
    job_type: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(
        String(20), default="queued", server_default="queued", index=True
    )
    params_json: Mapped[dict] = mapped_column(JSON, default=dict)
    progress_json: Mapped[dict] = mapped_column(JSON, default=dict)
    cancel_requested: Mapped[bool] = mapped_column(default=False, server_default=false())
    error_message: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[int | None]
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]
    created_at: Mapped[CreatedAt]
    __table_args__ = (
        CheckConstraint(
            "job_type IN ('manual','batch','historical','scheduled','retry')",
            name="ck_crawl_jobs_type",
        ),
        CheckConstraint(
            "status IN ('queued','running','completed','stopped','failed')",
            name="ck_crawl_jobs_status",
        ),
    )
