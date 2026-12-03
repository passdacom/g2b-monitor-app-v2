import sqlite3
from io import StringIO
from pathlib import Path

from alembic.config import Config
from sqlalchemy import inspect, select
from sqlalchemy.orm import Session
from werkzeug.security import check_password_hash, generate_password_hash

from alembic import command
from app.db.models import BidNotice, BidParticipation, FilterKeyword, SuccessfulBid, User
from app.db.session import make_engine
from scripts.migrate_from_sqlite import migrate


def config(url, **kw):
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"), **kw)
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


def test_revision_and_repeatable_legacy_import(tmp_path):
    source = tmp_path / "v1 # copy.db"
    hash_value = generate_password_hash("secret", method="pbkdf2:sha256:1000")
    long_title = "가" * 671
    with sqlite3.connect(source) as db:
        db.executescript("""
          CREATE TABLE users (id integer primary key, username, password_hash, created_at);
          CREATE TABLE keyword_groups (id integer primary key, user_id, group_name);
          CREATE TABLE filter_keywords (id integer primary key, user_id, group_id, keyword, keyword_type);
          CREATE TABLE user_settings (id integer primary key, user_id);
          CREATE TABLE favorites (id integer primary key, user_id, bid_ntce_no);
          CREATE TABLE system_settings (key text primary key, value);
          CREATE TABLE bid_notices (id integer primary key, bid_ntce_no, bid_ntce_date);
          CREATE TABLE successful_bids (id integer primary key, bid_ntce_no);
          CREATE TABLE bid_participations (id integer primary key, bid_ntce_no, rank);
          INSERT INTO keyword_groups VALUES (91, 5, '전체');
          INSERT INTO filter_keywords VALUES (61, 5, 91, '보험', 'include');
          INSERT INTO bid_notices VALUES (55, 'notice', 'invalid');
          INSERT INTO successful_bids VALUES (56, 'notice');
          INSERT INTO bid_participations VALUES (22, 'notice', 1);
        """)
        for table in ("bid_notices", "successful_bids"):
            db.execute(f"ALTER TABLE {table} ADD COLUMN bid_ntce_nm TEXT")
            db.execute(f"UPDATE {table} SET bid_ntce_nm = ?", (long_title,))
        db.executemany(
            "INSERT INTO users VALUES (?, ?, ?, ?)",
            [(5, "admin", hash_value, ""), (9, "reader", hash_value, "broken")],
        )
    original = source.read_bytes()
    url = f"sqlite:///{tmp_path}/target.db"
    cfg = config(url)
    command.upgrade(cfg, "head")
    engine = make_engine(url)
    for _ in range(2):
        counts = migrate(source, engine, batch_size=1)
        assert counts["users"] == (2, 2)
    assert source.read_bytes() == original
    with Session(engine) as db:
        admin = db.get(User, 5)
        assert admin.role == "admin" and check_password_hash(admin.password_hash, "secret")
        assert db.get(User, 9).role == "user"
        assert db.get(FilterKeyword, 61).group_id == 91
        assert db.get(BidNotice, 55).bid_ntce_date is None
        assert (
            db.get(BidNotice, 55).bid_ntce_nm == db.get(SuccessfulBid, 56).bid_ntce_nm == long_title
        )
        assert db.scalar(select(BidParticipation.id)) == 22
    command.downgrade(cfg, "base")
    assert inspect(engine).get_table_names() == ["alembic_version"]
    engine.dispose()


def test_postgresql_revision_sql():
    out = StringIO()
    command.upgrade(
        config("postgresql+psycopg://localhost/test", output_buffer=out), "head", sql=True
    )
    sql = out.getvalue()
    assert sql.count("bid_ntce_nm TEXT") == 2
    for name in ("ck_filter_keywords_type", "ck_crawl_jobs_type", "ck_crawl_jobs_status"):
        assert f"CONSTRAINT {name} CHECK" in sql
    assert "CREATE EXTENSION IF NOT EXISTS pg_trgm" in sql
    for table in ("bid_notices", "successful_bids"):
        for suffix, column in (
            ("nm", "bid_ntce_nm"),
            ("instt", "ntce_instt_nm"),
            ("no", "bid_ntce_no"),
        ):
            assert (
                f"CREATE INDEX ix_{table}_{suffix}_trgm ON {table} USING gin ({column} gin_trgm_ops);"
                in sql
            )
    assert "ON bid_notices (bid_ntce_date DESC, id DESC)" in sql
    assert "REFERENCES successful_bids (bid_ntce_no) ON DELETE CASCADE" in sql
