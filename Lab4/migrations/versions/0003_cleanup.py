"""Видалення старих колонок після перевірки, що значення перенесено."""

from decimal import Decimal

import sqlalchemy as sa
from alembic import op


revision = "0003"
down_revision = "0002"


def upgrade():
    connection = op.get_bind()
    columns = {column["name"] for column in sa.inspect(connection).get_columns("weather")}
    if {"precip_mm", "precip_in"}.isdisjoint(columns):
        return
    weather = sa.table("weather", sa.column("id"), sa.column("precip_mm"), sa.column("precip_in"))
    precipitation = sa.table("weather_precipitation", sa.column("weather_id"),
                             sa.column("precip_mm"), sa.column("precip_in"),
                             sa.column("should_go_out", sa.Boolean()))
    joined = weather.outerjoin(precipitation, weather.c.id == precipitation.c.weather_id)
    mismatch = sa.select(weather.c.id).select_from(joined).where(sa.or_(
        precipitation.c.weather_id.is_(None),
        weather.c.precip_mm != precipitation.c.precip_mm,
        weather.c.precip_in != precipitation.c.precip_in,
        precipitation.c.should_go_out != (weather.c.precip_mm <= Decimal("0.5")),
    )).limit(1)
    if connection.execute(mismatch).first():
        raise RuntimeError("Старі колонки збережено: дані про опади не збігаються.")
    op.execute(sa.text("ALTER TABLE weather DROP COLUMN precip_mm, DROP COLUMN precip_in"))


def downgrade():
    op.add_column("weather", sa.Column("precip_mm", sa.Numeric(10, 3)))
    op.add_column("weather", sa.Column("precip_in", sa.Numeric(10, 3)))
    op.execute(sa.text("""
        UPDATE weather SET
            precip_mm = (SELECT precip_mm FROM weather_precipitation WHERE weather_id = weather.id),
            precip_in = (SELECT precip_in FROM weather_precipitation WHERE weather_id = weather.id)
    """))
    for name in ("precip_mm", "precip_in"):
        op.alter_column("weather", name, existing_type=sa.Numeric(10, 3), nullable=False)
