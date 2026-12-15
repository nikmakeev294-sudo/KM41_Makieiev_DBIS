import csv
import hashlib
from datetime import datetime
from decimal import Decimal, InvalidOperation

import sqlalchemy as sa
from sqlalchemy.orm import Session

from .models import RAIN_LIMIT, CsvImport, Precipitation, Weather, WindDirection
from .repository import BATCH_SIZE, RAIN_FIELDS, WEATHER_FIELDS, WeatherRepository, payload_digest, rows_query


def decimal_value(value):
    number = Decimal(value)
    if not number.is_finite() or number < 0 or number != number.quantize(Decimal("0.001")):
        raise ValueError(f"Потрібне невід’ємне число з точністю до 0,001: {value!r}")
    if number >= 10_000_000:
        raise ValueError(f"Число завелике для Numeric(10, 3): {value!r}")
    return number


def parse_weather(row):
    missing = [name for name in (*WEATHER_FIELDS, *RAIN_FIELDS) if row[name] is None]
    if missing:
        raise ValueError("У рядку бракує значень для полів: " + ", ".join(missing))
    country, location = row["country"], row["location_name"]
    if not country.strip() or not location.strip() or max(len(country), len(location)) > 100:
        raise ValueError("Перевірте назву країни або населеного пункту.")
    wind_degree = int(row["wind_degree"])
    if not 0 <= wind_degree <= 360:
        raise ValueError("Кут напряму вітру має бути від 0 до 360.")
    updated = datetime.fromisoformat(row["last_updated"])
    if " " not in row["last_updated"] and "T" not in row["last_updated"]:
        raise ValueError("У last_updated очікується дата і час.")
    if updated.tzinfo is not None or updated.microsecond:
        raise ValueError("У last_updated очікується місцевий час із точністю до секунди.")
    return {
        "country": country,
        "location_name": location,
        "last_updated": updated,
        "wind_degree": wind_degree,
        "wind_kph": decimal_value(row["wind_kph"]),
        "wind_direction": WindDirection(row["wind_direction"]),
        "sunrise": datetime.strptime(row["sunrise"], "%I:%M %p").time(),
        "precip_mm": decimal_value(row["precip_mm"]),
        "precip_in": decimal_value(row["precip_in"]),
    }


def import_csv(engine, path):
    with path.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    with Session(engine) as session, session.begin():
        repository = WeatherRepository(session)
        if repository.revision == "0002":
            raise ValueError("Перед імпортом завершіть міграцію командою upgrade head.")
        previous = session.get(CsvImport, digest)
        if previous is not None:
            return 0, previous.row_count
        batch = []
        count = 0
        with path.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            missing = set((*WEATHER_FIELDS, *RAIN_FIELDS)) - set(reader.fieldnames or [])
            if missing:
                raise ValueError("У CSV бракує колонок: " + ", ".join(sorted(missing)))
            for raw in reader:
                try:
                    row = parse_weather(raw)
                except (ValueError, TypeError, InvalidOperation) as error:
                    raise ValueError(f"Рядок CSV {reader.line_num}: {error}") from error
                if repository.revision == "0003":
                    row["should_go_out"] = row["precip_mm"] <= RAIN_LIMIT
                batch.append(row)
                count += 1
                if len(batch) == BATCH_SIZE:
                    repository.add_batch(batch)
                    batch.clear()
        if not count:
            raise ValueError("CSV не містить спостережень.")
        if batch:
            repository.add_batch(batch)
        repository.add_import(digest, path.name, count)
        return count, None


def transfer(source, target):
    if (source.dialect.name, target.dialect.name) != ("postgresql", "mysql"):
        raise ValueError("Для копіювання виберіть джерело PostgreSQL і ціль MySQL.")
    consistent_source = source.execution_options(isolation_level="REPEATABLE READ")
    with Session(consistent_source) as src, Session(target) as dst, dst.begin():
        src_repo, dst_repo = WeatherRepository(src), WeatherRepository(dst)
        if src_repo.revision != "0003" or dst_repo.revision != "0003":
            raise ValueError("Перед копіюванням оновіть обидві схеми до 0003.")
        if dst.scalar(sa.select(Weather.id).limit(1)) is not None or dst.scalar(sa.select(CsvImport.sha256).limit(1)):
            raise ValueError("Для копіювання потрібна порожня цільова база MySQL.")
        source_result = payload_digest(src, "0003", include_flag=True)
        total = src.scalar(sa.select(sa.func.count()).select_from(Weather))
        if total != source_result[0]:
            raise ValueError("Джерело містить записи погоди без відомостей про опади.")
        statement = rows_query("0003").order_by("id").execution_options(yield_per=BATCH_SIZE)
        with src.execute(statement) as result:
            for batch in result.mappings().partitions(BATCH_SIZE):
                weather_rows = [{name: row[name] for name in ("id", *WEATHER_FIELDS)} for row in batch]
                rain_rows = [dict(weather_id=row["id"], precip_mm=row["precip_mm"],
                                  precip_in=row["precip_in"], should_go_out=row["should_go_out"]) for row in batch]
                dst.execute(Weather.__table__.insert(), weather_rows)
                dst.execute(Precipitation.__table__.insert(), rain_rows)
        imports = src.execute(sa.select(CsvImport.__table__).order_by(CsvImport.sha256)).mappings().all()
        if imports:
            dst.execute(CsvImport.__table__.insert(), [dict(row) for row in imports])
        if payload_digest(dst, "0003", include_flag=True) != source_result:
            raise ValueError("Після копіювання дані відрізняються. Транзакцію скасовано.")
        return source_result
