"""Початкова схема. Опади зберігаються разом із погодою."""

from alembic import op

from weather.models import CsvImport, initial_weather


revision = "0001"
down_revision = None


def upgrade():
    connection = op.get_bind()
    initial_weather.create(connection, checkfirst=True)
    CsvImport.__table__.create(connection, checkfirst=True)


def downgrade():
    op.drop_table("csv_imports")
    op.drop_table("weather")
