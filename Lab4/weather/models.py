from datetime import datetime, time
from decimal import Decimal
from enum import Enum

import sqlalchemy as sa
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


RAIN_LIMIT = Decimal("0.5")


class WindDirection(str, Enum):
    N = "N"
    NNE = "NNE"
    NE = "NE"
    ENE = "ENE"
    E = "E"
    ESE = "ESE"
    SE = "SE"
    SSE = "SSE"
    S = "S"
    SSW = "SSW"
    SW = "SW"
    WSW = "WSW"
    W = "W"
    WNW = "WNW"
    NW = "NW"
    NNW = "NNW"


def wind_type():
    return sa.Enum(WindDirection, name="wind_direction_values", native_enum=False,
                   create_constraint=True, validate_strings=True)


class Base(DeclarativeBase):
    pass


class Weather(Base):
    __tablename__ = "weather"
    __table_args__ = (sa.Index("ix_weather_country_date", "country", "last_updated"),)

    id: Mapped[int] = mapped_column(sa.BigInteger, primary_key=True)
    country: Mapped[str] = mapped_column(sa.String(100))
    location_name: Mapped[str] = mapped_column(sa.String(100))
    last_updated: Mapped[datetime] = mapped_column(sa.DateTime())
    wind_degree: Mapped[int] = mapped_column(sa.Integer())
    wind_kph: Mapped[Decimal] = mapped_column(sa.Numeric(10, 3))
    wind_direction: Mapped[WindDirection] = mapped_column(wind_type())
    sunrise: Mapped[time] = mapped_column(sa.Time())
    precipitation: Mapped["Precipitation"] = relationship(back_populates="weather")


class Precipitation(Base):
    __tablename__ = "weather_precipitation"

    weather_id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.ForeignKey("weather.id", ondelete="CASCADE"), primary_key=True
    )
    precip_mm: Mapped[Decimal] = mapped_column(sa.Numeric(10, 3))
    precip_in: Mapped[Decimal] = mapped_column(sa.Numeric(10, 3))
    should_go_out: Mapped[bool] = mapped_column(sa.Boolean())
    weather: Mapped[Weather] = relationship(back_populates="precipitation")


class CsvImport(Base):
    __tablename__ = "csv_imports"

    sha256: Mapped[str] = mapped_column(sa.String(64), primary_key=True)
    source_name: Mapped[str] = mapped_column(sa.String(255))
    row_count: Mapped[int] = mapped_column(sa.Integer())


# Опис першої схеми потрібен, щоб завантажити CSV до рефакторингу.
initial_weather = Weather.__table__.to_metadata(sa.MetaData())
initial_weather.append_column(sa.Column("precip_mm", sa.Numeric(10, 3), nullable=False))
initial_weather.append_column(sa.Column("precip_in", sa.Numeric(10, 3), nullable=False))
