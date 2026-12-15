import argparse
import csv
import os
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from dataclasses import asdict, dataclass
from pathlib import Path
from threading import Barrier
from time import perf_counter

import psycopg


DEFAULT_DSN = "postgresql://counter:counter@127.0.0.1:5435/counter_lab"
TABLE_LOCK = 31001003
SCENARIOS = {"single": 1, "first": 100_000, "random": 100_000}


def lost_update(cursor, user_id):
    cursor.execute("SELECT counter FROM lab3.user_counter WHERE user_id = %s", (user_id,))
    (counter,) = cursor.fetchone()
    cursor.execute("UPDATE lab3.user_counter SET counter = %s WHERE user_id = %s",
                   (counter + 1, user_id))
    return True


def in_place(cursor, user_id):
    cursor.execute("UPDATE lab3.user_counter SET counter = counter + 1 WHERE user_id = %s",
                   (user_id,))
    return True


def row_lock(cursor, user_id):
    cursor.execute("SELECT counter FROM lab3.user_counter WHERE user_id = %s FOR UPDATE",
                   (user_id,))
    (counter,) = cursor.fetchone()
    cursor.execute("UPDATE lab3.user_counter SET counter = %s WHERE user_id = %s",
                   (counter + 1, user_id))
    return True


def optimistic(cursor, user_id):
    cursor.execute("SELECT counter, version FROM lab3.user_counter WHERE user_id = %s", (user_id,))
    counter, version = cursor.fetchone()
    cursor.execute("""
        UPDATE lab3.user_counter SET counter = %s, version = %s
        WHERE user_id = %s AND version = %s
    """, (counter + 1, version + 1, user_id, version))
    return cursor.rowcount == 1


METHODS = {
    "lost_update": lost_update,
    "in_place": in_place,
    "row_lock": row_lock,
    "optimistic": optimistic,
}


@dataclass
class Result:
    scenario: str
    method: str
    workers: int
    iterations: int
    table_rows: int
    expected: int
    total: int
    lost: int
    touched_rows: int
    retries: int
    seconds: float


def reset_table(connection, count):
    with connection.transaction(), connection.cursor() as cursor:
        cursor.execute("CREATE SCHEMA IF NOT EXISTS lab3")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS lab3.user_counter (
                user_id INTEGER PRIMARY KEY,
                counter INTEGER NOT NULL,
                version INTEGER NOT NULL
            )
        """)
        cursor.execute("TRUNCATE lab3.user_counter")
        cursor.execute("""
            INSERT INTO lab3.user_counter (user_id, counter, version)
            SELECT id, 0, 0 FROM generate_series(1, %s) AS entries(id)
        """, (count,))
        if count > 1:
            cursor.execute("CLUSTER lab3.user_counter USING user_counter_pkey")
        cursor.execute("ANALYZE lab3.user_counter")


def user_ids(scenario, workers, iterations, seed):
    if scenario == "random":
        rng = random.Random(seed)
        return [tuple(rng.randint(1, SCENARIOS[scenario]) for _ in range(iterations))
                for _ in range(workers)]
    return [(1,) * iterations for _ in range(workers)]


def worker(connection, advance, ids, start):
    retries = 0
    with connection.cursor() as cursor:
        start.wait()
        for user_id in ids:
            while True:
                updated = advance(cursor, user_id)
                connection.commit()
                if updated:
                    break
                retries += 1
    return retries


def measure(connection, dsn, scenario, name, ids, iterations):
    count = SCENARIOS[scenario]
    reset_table(connection, count)
    started = 0.0

    def mark_start():
        nonlocal started
        started = perf_counter()

    start = Barrier(len(ids) + 1, action=mark_start, timeout=20)
    with ExitStack() as stack:
        connections = []
        for _ in ids:
            client = stack.enter_context(psycopg.connect(dsn, connect_timeout=5))
            client.isolation_level = psycopg.IsolationLevel.READ_COMMITTED
            connections.append(client)
        with ThreadPoolExecutor(max_workers=len(ids)) as pool:
            tasks = [pool.submit(worker, client, METHODS[name], sequence, start)
                     for client, sequence in zip(connections, ids)]
            start.wait()
            retries = sum(task.result() for task in tasks)
            seconds = perf_counter() - started
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT COALESCE(SUM(counter), 0), COUNT(*) FILTER (WHERE counter > 0),
                   COALESCE(SUM(version), 0)
            FROM lab3.user_counter
        """)
        total, touched, versions = cursor.fetchone()
    expected = len(ids) * iterations
    if (not 0 <= total <= expected or (name != "lost_update" and total != expected)
            or versions != (total if name == "optimistic" else 0)):
        raise RuntimeError(f"Некоректний результат {scenario}/{name}: {total} із {expected}, версії {versions}.")
    return Result(scenario, name, len(ids), iterations, count, expected,
                  total, expected - total, touched, retries, round(seconds, 6))


def positive_int(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("Потрібне ціле число більше за нуль.")
    return number


def arguments():
    parser = argparse.ArgumentParser(description="ЛР № 3. Каунтер у PostgreSQL")
    parser.add_argument("--dsn", default=os.environ.get("LAB3_DSN", DEFAULT_DSN),
                        help="Підключення до навчальної бази PostgreSQL")
    parser.add_argument("--scenario", choices=(*SCENARIOS, "all"), default="single",
                        help="single — один рядок, first/random — 100 000 рядків")
    parser.add_argument("--method", choices=(*METHODS, "all"), default="all")
    parser.add_argument("--workers", type=positive_int, default=10)
    parser.add_argument("--iterations", type=positive_int, default=10_000, help="Оновлень на потік")
    parser.add_argument("--seed", type=int, default=11, help="Початкове число генератора для random")
    parser.add_argument("--csv", type=Path, help="Файл для збереження результатів")
    return parser.parse_args()


def main():
    args = arguments()
    scenarios = SCENARIOS if args.scenario == "all" else (args.scenario,)
    methods = METHODS if args.method == "all" else (args.method,)
    results = []
    try:
        with psycopg.connect(args.dsn, autocommit=True, connect_timeout=5) as connection:
            if not connection.execute("SELECT pg_try_advisory_lock(%s)", (TABLE_LOCK,)).fetchone()[0]:
                raise RuntimeError("Експеримент уже виконується в цій базі.")
            print(f"PostgreSQL {connection.info.parameter_status('server_version')}", flush=True)
            print(f"Потоків: {args.workers}. Оновлень на потік: {args.iterations}.", flush=True)
            for scenario in scenarios:
                ids = user_ids(scenario, args.workers, args.iterations, args.seed)
                for name in methods:
                    result = measure(connection, args.dsn, scenario, name, ids, args.iterations)
                    results.append(result)
                    print(f"{scenario:6} {name:11} | {result.seconds:8.3f} с | "
                          f"{result.total:6}/{result.expected:<6} | втрати {result.lost:6} | "
                          f"повтори {result.retries:6} | змінено рядків {result.touched_rows}", flush=True)
        if args.csv:
            with args.csv.open("w", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=list(asdict(results[0])))
                writer.writeheader()
                writer.writerows(asdict(result) for result in results)
    except (OSError, RuntimeError, psycopg.Error) as error:
        print(f"Помилка: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
