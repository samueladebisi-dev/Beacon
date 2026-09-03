from alembic import context
from sqlalchemy import create_engine

from app.config import get_settings
from app.db import Base
from app import models  # noqa: F401  (registers the tables)

target = Base.metadata
url = get_settings().database_url


def run() -> None:
    if context.is_offline_mode():
        context.configure(url=url, target_metadata=target, literal_binds=True)
        with context.begin_transaction():
            context.run_migrations()
        return
    with create_engine(url).connect() as conn:
        context.configure(connection=conn, target_metadata=target, render_as_batch=url.startswith("sqlite"))
        with context.begin_transaction():
            context.run_migrations()


run()
