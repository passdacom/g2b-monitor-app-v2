from sqlalchemy import create_engine, pool

from alembic import context
from app.core.config import get_settings
from app.db.models import Base

config = context.config
url = config.get_main_option("sqlalchemy.url") or get_settings().DATABASE_URL

# Revision 0001 manages the PostgreSQL trigram indexes outside the ORM metadata.
TRIGRAM_INDEXES = {
    f"ix_{table}_{suffix}_trgm"
    for table in ("bid_notices", "successful_bids")
    for suffix in ("nm", "instt", "no")
}


def include_object(obj, name, type_, reflected, compare_to):
    return not (type_ == "index" and name in TRIGRAM_INDEXES)


if context.is_offline_mode():
    context.configure(url=url, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(
            connection=connection, target_metadata=Base.metadata, include_object=include_object
        )
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
