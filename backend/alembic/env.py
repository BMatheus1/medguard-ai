from alembic import context
from app.core.config import DATABASE_URL
from app.db.session import engine
from app.models.clinical import Base


def run():
    if context.is_offline_mode():
        context.configure(url=DATABASE_URL, target_metadata=Base.metadata, literal_binds=True)
        with context.begin_transaction():
            context.run_migrations()
    else:
        with engine.connect() as connection:
            context.configure(
                connection=connection, target_metadata=Base.metadata, compare_type=True
            )
            with context.begin_transaction():
                context.run_migrations()


run()
