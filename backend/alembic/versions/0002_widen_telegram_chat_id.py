"""Allow a list of Telegram chat IDs in user settings."""

import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def _resize(old: int, new: int) -> None:
    if op.get_context().dialect.name == "postgresql":
        # Don't queue application traffic behind a long-running transaction.
        op.execute("SET LOCAL lock_timeout = '2s'")
    # Direct ALTER on PostgreSQL; Alembic's table-copy fallback on SQLite.
    with op.batch_alter_table("user_settings") as table:
        table.alter_column("telegram_chat_id", existing_type=sa.String(old), type_=sa.String(new))


def upgrade() -> None:
    _resize(50, 500)


def downgrade() -> None:
    _resize(500, 50)
