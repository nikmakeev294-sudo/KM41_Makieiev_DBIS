from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine


DATABASES = {
    "postgres": "postgresql+psycopg://weather:weather@127.0.0.1:5434/weather_lab",
    "mysql": "mysql+pymysql://weather:weather@127.0.0.1:3307/weather_lab?charset=utf8mb4",
}
ROOT = Path(__file__).resolve().parent.parent


def make_engine(name, url=None):
    return create_engine(url or DATABASES[name], pool_pre_ping=True)


def upgrade(engine, revision):
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    config.attributes["engine"] = engine
    command.upgrade(config, revision)


def get_revision(connection):
    revision = MigrationContext.configure(connection).get_current_revision()
    if revision not in {"0001", "0002", "0003"}:
        raise ValueError("Схему не знайдено. Для початкової таблиці виконайте upgrade 0001.")
    return revision
