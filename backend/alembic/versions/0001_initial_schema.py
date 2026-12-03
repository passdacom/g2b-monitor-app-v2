"""initial_schema

Revision ID: 0001
Revises:
Create Date: 2026-12-03 00:01:02.688281

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "bid_notices",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("bid_ntce_no", sa.String(length=20), nullable=False),
        sa.Column("bid_ntce_ord", sa.String(length=10), nullable=True),
        sa.Column("bid_ntce_nm", sa.Text(), nullable=True),
        sa.Column("bid_ntce_sttus_nm", sa.String(length=50), nullable=True),
        sa.Column("bsns_div_nm", sa.String(length=20), nullable=True),
        sa.Column("bid_ntce_date", sa.String(length=10), nullable=True),
        sa.Column("bid_ntce_bgn", sa.String(length=10), nullable=True),
        sa.Column("bid_begin_date", sa.String(length=10), nullable=True),
        sa.Column("bid_begin_tm", sa.String(length=10), nullable=True),
        sa.Column("bid_clse_date", sa.String(length=10), nullable=True),
        sa.Column("bid_clse_tm", sa.String(length=10), nullable=True),
        sa.Column("openg_date", sa.String(length=10), nullable=True),
        sa.Column("openg_tm", sa.String(length=10), nullable=True),
        sa.Column("asign_bdgt_amt", sa.BigInteger(), nullable=True),
        sa.Column("presmpt_prce", sa.BigInteger(), nullable=True),
        sa.Column("ntce_instt_nm", sa.String(length=200), nullable=True),
        sa.Column("ntce_instt_cd", sa.String(length=20), nullable=True),
        sa.Column("ntce_instt_ofcl_nm", sa.String(length=50), nullable=True),
        sa.Column("ntce_instt_ofcl_tel", sa.String(length=30), nullable=True),
        sa.Column("ntce_instt_ofcl_email", sa.String(length=100), nullable=True),
        sa.Column("dmnd_instt_nm", sa.String(length=200), nullable=True),
        sa.Column("dmnd_instt_cd", sa.String(length=20), nullable=True),
        sa.Column("intrntnl_bid_yn", sa.String(length=5), nullable=True),
        sa.Column("elctrn_bid_yn", sa.String(length=5), nullable=True),
        sa.Column("cntrct_cncls_sttus_nm", sa.String(length=50), nullable=True),
        sa.Column("cntrct_cncls_mthd_nm", sa.String(length=50), nullable=True),
        sa.Column("bidwinr_dcsn_mthd_nm", sa.String(length=50), nullable=True),
        sa.Column("bid_ntce_url", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_bid_agency_notice_date",
        "bid_notices",
        ["ntce_instt_nm", sa.literal_column("bid_ntce_date DESC")],
        unique=False,
    )
    op.create_index(
        "ix_bid_close_date_id",
        "bid_notices",
        [sa.literal_column("bid_clse_date DESC"), sa.literal_column("id DESC")],
        unique=False,
    )
    op.create_index(
        "ix_bid_div_close_date",
        "bid_notices",
        ["bsns_div_nm", sa.literal_column("bid_clse_date DESC")],
        unique=False,
    )
    op.create_index(
        "ix_bid_notice_date_id",
        "bid_notices",
        [sa.literal_column("bid_ntce_date DESC"), sa.literal_column("id DESC")],
        unique=False,
    )
    op.create_index(
        op.f("ix_bid_notices_bid_clse_date"), "bid_notices", ["bid_clse_date"], unique=False
    )
    op.create_index(
        op.f("ix_bid_notices_bid_ntce_date"), "bid_notices", ["bid_ntce_date"], unique=False
    )
    op.create_index(op.f("ix_bid_notices_bid_ntce_no"), "bid_notices", ["bid_ntce_no"], unique=True)
    op.create_index(
        op.f("ix_bid_notices_bsns_div_nm"), "bid_notices", ["bsns_div_nm"], unique=False
    )
    op.create_index(
        op.f("ix_bid_notices_ntce_instt_nm"), "bid_notices", ["ntce_instt_nm"], unique=False
    )
    op.create_table(
        "crawl_jobs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("job_type", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="queued", nullable=False),
        sa.Column("params_json", sa.JSON(), nullable=False),
        sa.Column("progress_json", sa.JSON(), nullable=False),
        sa.Column("cancel_requested", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=True),
        sa.CheckConstraint(
            "job_type IN ('manual','batch','historical','scheduled','retry')",
            name="ck_crawl_jobs_type",
        ),
        sa.CheckConstraint(
            "status IN ('queued','running','completed','stopped','failed')",
            name="ck_crawl_jobs_status",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_crawl_jobs_status"), "crawl_jobs", ["status"], unique=False)
    op.create_table(
        "successful_bids",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("bid_ntce_no", sa.String(length=20), nullable=False),
        sa.Column("bid_ntce_ord", sa.String(length=10), nullable=True),
        sa.Column("bid_ntce_nm", sa.Text(), nullable=True),
        sa.Column("bsns_div_nm", sa.String(length=20), nullable=True),
        sa.Column("sucsfbid_cmpny_nm", sa.String(length=200), nullable=True),
        sa.Column("sucsfbid_amt", sa.BigInteger(), nullable=True),
        sa.Column("sucsfbid_rate", sa.Float(), nullable=True),
        sa.Column("ntce_instt_nm", sa.String(length=200), nullable=True),
        sa.Column("ntce_instt_cd", sa.String(length=20), nullable=True),
        sa.Column("openg_date", sa.String(length=10), nullable=True),
        sa.Column("openg_tm", sa.String(length=10), nullable=True),
        sa.Column("cntrct_cncls_sttus_nm", sa.String(length=50), nullable=True),
        sa.Column("cntrct_cncls_mthd_nm", sa.String(length=50), nullable=True),
        sa.Column("bidwinr_dcsn_mthd_nm", sa.String(length=50), nullable=True),
        sa.Column("fail_reason", sa.String(length=200), nullable=True),
        sa.Column("prtcpt_cnum", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=True),
        sa.Column("participation_retry_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("participation_last_tried_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_success_open_date_id",
        "successful_bids",
        [sa.literal_column("openg_date DESC"), sa.literal_column("id DESC")],
        unique=False,
    )
    op.create_index(
        op.f("ix_successful_bids_bid_ntce_no"), "successful_bids", ["bid_ntce_no"], unique=True
    )
    op.create_table(
        "system_settings",
        sa.Column("key", sa.String(length=50), nullable=False),
        sa.Column("value", sa.String(length=500), nullable=True),
        sa.Column("description", sa.String(length=200), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=True),
        sa.PrimaryKeyConstraint("key"),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(length=50), nullable=False),
        sa.Column("password_hash", sa.String(length=256), nullable=False),
        sa.Column("display_name", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=True),
        sa.Column("role", sa.String(length=20), server_default="user", nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("username"),
    )
    op.create_table(
        "bid_participations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("bid_ntce_no", sa.String(length=20), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=True),
        sa.Column("bsns_no", sa.String(length=20), nullable=True),
        sa.Column("cmpny_nm", sa.String(length=200), nullable=True),
        sa.Column("ceo_nm", sa.String(length=50), nullable=True),
        sa.Column("bid_amt", sa.BigInteger(), nullable=True),
        sa.Column("bid_rate", sa.Float(), nullable=True),
        sa.Column("sucsf_yn", sa.String(length=5), nullable=True),
        sa.Column("note", sa.String(length=200), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=True),
        sa.ForeignKeyConstraint(
            ["bid_ntce_no"], ["successful_bids.bid_ntce_no"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_bid_participations_bid_ntce_no"),
        "bid_participations",
        ["bid_ntce_no"],
        unique=False,
    )
    op.create_index(
        "ix_participation_notice_rank", "bid_participations", ["bid_ntce_no", "rank"], unique=False
    )
    op.create_table(
        "favorites",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("bid_ntce_no", sa.String(length=50), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "bid_ntce_no"),
    )
    op.create_table(
        "keyword_groups",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("group_name", sa.String(length=50), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "user_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("default_bsns_div", sa.String(length=20), nullable=True),
        sa.Column("default_status", sa.String(length=20), nullable=True),
        sa.Column("default_sort", sa.String(length=20), nullable=True),
        sa.Column("default_use_keywords", sa.Boolean(), nullable=True),
        sa.Column("default_date_range", sa.Integer(), nullable=True),
        sa.Column("telegram_chat_id", sa.String(length=50), nullable=True),
        sa.Column("telegram_enabled", sa.Boolean(), nullable=True),
        sa.Column("telegram_group_id", sa.Integer(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=True),
        sa.Column("theme", sa.String(length=20), server_default="dark", nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_table(
        "filter_keywords",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("group_id", sa.Integer(), nullable=True),
        sa.Column("keyword", sa.String(length=100), nullable=False),
        sa.Column("keyword_type", sa.String(length=20), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=True),
        sa.CheckConstraint(
            "keyword_type IN ('include', 'exclude')", name="ck_filter_keywords_type"
        ),
        sa.ForeignKeyConstraint(["group_id"], ["keyword_groups.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
        for table in ("bid_notices", "successful_bids"):
            for suffix, column in (
                ("nm", "bid_ntce_nm"),
                ("instt", "ntce_instt_nm"),
                ("no", "bid_ntce_no"),
            ):
                op.execute(
                    f"CREATE INDEX ix_{table}_{suffix}_trgm ON {table} USING gin ({column} gin_trgm_ops)"
                )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("filter_keywords")
    op.drop_table("user_settings")
    op.drop_table("keyword_groups")
    op.drop_table("favorites")
    op.drop_index("ix_participation_notice_rank", table_name="bid_participations")
    op.drop_index(op.f("ix_bid_participations_bid_ntce_no"), table_name="bid_participations")
    op.drop_table("bid_participations")
    op.drop_table("users")
    op.drop_table("system_settings")
    op.drop_index(op.f("ix_successful_bids_bid_ntce_no"), table_name="successful_bids")
    op.drop_index("ix_success_open_date_id", table_name="successful_bids")
    op.drop_table("successful_bids")
    op.drop_index(op.f("ix_crawl_jobs_status"), table_name="crawl_jobs")
    op.drop_table("crawl_jobs")
    op.drop_index(op.f("ix_bid_notices_ntce_instt_nm"), table_name="bid_notices")
    op.drop_index(op.f("ix_bid_notices_bsns_div_nm"), table_name="bid_notices")
    op.drop_index(op.f("ix_bid_notices_bid_ntce_no"), table_name="bid_notices")
    op.drop_index(op.f("ix_bid_notices_bid_ntce_date"), table_name="bid_notices")
    op.drop_index(op.f("ix_bid_notices_bid_clse_date"), table_name="bid_notices")
    op.drop_index("ix_bid_notice_date_id", table_name="bid_notices")
    op.drop_index("ix_bid_div_close_date", table_name="bid_notices")
    op.drop_index("ix_bid_close_date_id", table_name="bid_notices")
    op.drop_index("ix_bid_agency_notice_date", table_name="bid_notices")
    op.drop_table("bid_notices")
