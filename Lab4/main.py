import argparse
import sys
from datetime import date
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from weather.database import make_engine, upgrade
from weather.repository import WeatherRepository
from weather.service import import_csv, transfer


def arguments():
    parser = argparse.ArgumentParser(description="ЛР № 4. Міграція погодної бази даних")
    parser.add_argument("--db", choices=("postgres", "mysql"), default="postgres", help="СУБД")
    parser.add_argument("--url", help="Адреса SQLAlchemy для власного сервера")
    actions = parser.add_subparsers(dest="action", required=True)
    migrate = actions.add_parser("upgrade", help="Підняти схему до потрібної ревізії")
    migrate.add_argument("revision", choices=("0001", "0002", "0003", "head"), default="head", nargs="?")
    load = actions.add_parser("import", help="Завантажити спостереження з CSV")
    load.add_argument("csv", type=Path)
    show = actions.add_parser("show", help="Знайти погоду за країною і датою")
    show.add_argument("country")
    show.add_argument("date", type=date.fromisoformat, metavar="РРРР-ММ-ДД")
    show.add_argument("--location", help="Фільтр за населеним пунктом")
    actions.add_parser("status", help="Показати ревізію, кількість рядків і SHA-256")
    copy = actions.add_parser("copy-to-mysql", help="Скопіювати PostgreSQL у порожню MySQL")
    copy.add_argument("--target-url", help="Адреса SQLAlchemy для цільової MySQL")
    return parser.parse_args()


def print_weather(rows):
    print(f"Знайдено спостережень: {len(rows)}")
    for row in rows:
        updated = row["last_updated"]
        stamp = updated.isoformat(" ", timespec="seconds" if updated.second else "minutes")
        print(f"{row['country']}, {row['location_name']} | {stamp}")
        print(f"  Вітер: {row['wind_kph']:g} км/год, {row['wind_degree']}°, {row['wind_direction'].value}")
        print(f"  Схід сонця: {row['sunrise']:%H:%M}")
        print(f"  Опади: {row['precip_mm']:g} мм / {row['precip_in']:g} дюйма")
        if "should_go_out" in row:
            print("  Чи варто виходити: " + ("так" if row["should_go_out"] else "ні"))


def print_status(status):
    print(f"Ревізія: {status['revision']}")
    print(f"Спостереження: {status['weather']}")
    if "precipitation" in status:
        print(f"Рядки про опади: {status['precipitation']}")
        print(f"Відповідь «так»: {status['should_go_out']}")
    print(f"SHA-256 вибраних полів: {status['digest']}")


def main():
    args = arguments()
    engine = make_engine(args.db, args.url)
    try:
        if args.action == "upgrade":
            upgrade(engine, args.revision)
        elif args.action == "import":
            count, previous = import_csv(engine, args.csv)
            if previous is None:
                print(f"Імпортовано спостережень: {count}")
            else:
                print(f"Цей файл уже імпортовано. Рядків у попередньому імпорті: {previous}")
        elif args.action == "copy-to-mysql":
            target = make_engine("mysql", args.target_url)
            try:
                count, digest = transfer(engine, target)
                print(f"Скопійовано спостережень: {count}")
                print(f"SHA-256 даних із булевою колонкою в обох базах: {digest}")
            finally:
                target.dispose()
        else:
            with Session(engine) as session:
                repository = WeatherRepository(session)
                if args.action == "show":
                    print_weather(repository.find(args.country, args.date, args.location))
                else:
                    print_status(repository.status())
    except (ValueError, OSError, RuntimeError, SQLAlchemyError) as error:
        print(f"Помилка: {error}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())
