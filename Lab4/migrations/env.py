import logging

from alembic import context

from weather.models import Base


logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
engine = context.config.attributes["engine"]
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
