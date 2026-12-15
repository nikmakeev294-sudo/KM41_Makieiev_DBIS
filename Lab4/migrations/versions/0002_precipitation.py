"""Створення таблиці опадів і копіювання даних за ідентифікатором."""

from decimal import Decimal

import sqlalchemy as sa
from alembic import op


revision = "0002"
down_revision = "0001"


def upgrade():
    connection = op.get_bind()
    if not sa.inspect(connection).has_table("weather_precipitation"):
        op.create_table(
            "weather_precipitation",
            sa.Column("weather_id", sa.BigInteger(), primary_key=True),
            sa.Column("precip_mm", sa.Numeric(10, 3), nullable=False),
            sa.Column("precip_in", sa.Numeric(10, 3), nullable=False),
            sa.Column("should_go_out", sa.Boolean(), nullable=False),
            sa.ForeignKeyConstraint(["weather_id"], ["weather.id"], ondelete="CASCADE"),
        )
    weather = sa.table("weather", sa.column("id"), sa.column("precip_mm"), sa.column("precip_in"))
    precipitation = sa.table("weather_precipitation", sa.column("weather_id"),
                             sa.column("precip_mm"), sa.column("precip_in"), sa.column("should_go_out"))
    missing = weather.outerjoin(precipitation, weather.c.id == precipitation.c.weather_id)
    rows = sa.select(weather.c.id, weather.c.precip_mm, weather.c.precip_in,
                     weather.c.precip_mm <= Decimal("0.5"))
    rows = rows.select_from(missing).where(precipitation.c.weather_id.is_(None))
    connection.execute(precipitation.insert().from_select(
        ["weather_id", "precip_mm", "precip_in", "should_go_out"], rows
    ))


def downgrade():
    op.drop_table("weather_precipitation")
