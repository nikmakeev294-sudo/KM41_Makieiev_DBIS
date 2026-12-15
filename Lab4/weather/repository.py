import hashlib
import json
from datetime import date, datetime, time, timedelta

import sqlalchemy as sa

from .database import get_revision
from .models import RAIN_LIMIT, CsvImport, Precipitation, Weather, initial_weather


WEATHER_FIELDS = ("country", "location_name", "last_updated", "wind_degree", "wind_kph",
                  "wind_direction", "sunrise")
RAIN_FIELDS = ("precip_mm", "precip_in")
BATCH_SIZE = 1000


def rows_query(revision):
    if revision == "0001":
        return sa.select(initial_weather)
    weather = Weather.__table__
    rain = Precipitation.__table__
    return sa.select(weather, rain.c.precip_mm, rain.c.precip_in, rain.c.should_go_out).join(rain)


def payload_digest(session, revision, include_flag=False):
    statement = rows_query(revision).order_by("id").execution_options(yield_per=BATCH_SIZE)
    fields = ("id", *WEATHER_FIELDS, *RAIN_FIELDS)
    if include_flag:
        fields += ("should_go_out",)
    digest = hashlib.sha256()
    count = 0
    with session.execute(statement) as records:
        for row in records.mappings():
            values = [row[field] for field in fields]
            digest.update(json.dumps(values, default=str, ensure_ascii=False).encode("utf-8"))
            digest.update(b"\n")
            count += 1
    return count, digest.hexdigest()


class WeatherRepository:
    def __init__(self, session):
        self.session = session
        self.revision = get_revision(session.connection())

    def add_batch(self, rows):
        if self.revision == "0001":
            self.session.execute(initial_weather.insert(), rows)
            return
        for row in rows:
            weather = {name: row[name] for name in WEATHER_FIELDS}
            rain = {name: row[name] for name in (*RAIN_FIELDS, "should_go_out")}
            self.session.add(Weather(**weather, precipitation=Precipitation(**rain)))
        self.session.flush()

    def find(self, country, day, location=None):
        begin = datetime.combine(day, time.min)
        if self.revision == "0001":
            weather = initial_weather
        else:
            weather = Weather.__table__
        statement = rows_query(self.revision).where(weather.c.last_updated >= begin)
        if day < date.max:
            statement = statement.where(weather.c.last_updated < begin + timedelta(days=1))
        statement = statement.order_by(weather.c.last_updated, weather.c.id)
        # Порівнюємо назви однаково в обох СУБД, незалежно від їхніх правил сортування.
        country_key = country.casefold()
        location_key = location.casefold() if location else None
        return [
            row for row in self.session.execute(statement).mappings()
            if row["country"].casefold() == country_key
            and (location_key is None or row["location_name"].casefold() == location_key)
        ]

    def status(self):
        count, digest = payload_digest(self.session, self.revision)
        result = {"revision": self.revision, "weather": count, "digest": digest}
        if self.revision in {"0002", "0003"}:
            result["precipitation"] = count
            result["should_go_out"] = self.session.scalar(sa.select(sa.func.count()).select_from(
                Precipitation).where(Precipitation.should_go_out.is_(True)))
            weather_count = self.session.scalar(sa.select(sa.func.count()).select_from(Weather))
            if weather_count != count:
                raise ValueError("Є записи погоди без відповідного запису про опади.")
            if self.revision == "0002" and payload_digest(self.session, "0001") != (count, digest):
                raise ValueError("Значення опадів у початковій та новій таблицях не збігаються.")
            wrong_flag = sa.select(Precipitation.weather_id).where(
                Precipitation.should_go_out != (Precipitation.precip_mm <= RAIN_LIMIT)
            ).limit(1)
            if self.session.scalar(wrong_flag) is not None:
                raise ValueError("Значення should_go_out не відповідає кількості опадів.")
        return result

    def add_import(self, digest, source_name, count):
        self.session.add(CsvImport(sha256=digest, source_name=source_name, row_count=count))
