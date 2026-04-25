import os
from collections.abc import Iterable

import mysql.connector

from database import init_database


TABLES = [
    {"name": "users", "pk": "user_id"},
    {"name": "farms", "pk": "farm_id"},
    {"name": "fields", "pk": "id"},
    {"name": "chemicals", "pk": "id"},
    {"name": "nozles", "pk": "nozlesID"},
    {"name": "parameters", "pk": "id"},
    {"name": "crops", "pk": "crop_id"},
    {"name": "fertilizers", "pk": "fertilizer_id"},
    {"name": "history", "pk": "id"},
    {"name": "calculations_norms", "pk": "calc_id"},
    {"name": "yield_forecasts", "pk": "forecast_id"},
    {"name": "financials", "pk": "fin_id"},
]


def _env_flag(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def load_config(prefix: str, defaults: dict[str, str]) -> dict[str, object]:
    config: dict[str, object] = {
        "host": os.getenv(f"{prefix}HOST", defaults["host"]),
        "port": int(os.getenv(f"{prefix}PORT", defaults["port"])),
        "user": os.getenv(f"{prefix}USER", defaults["user"]),
        "password": os.getenv(f"{prefix}PASSWORD", defaults["password"]),
        "database": os.getenv(f"{prefix}NAME", defaults["database"]),
    }

    ssl_ca = os.getenv(f"{prefix}SSL_CA")
    if ssl_ca:
        config["ssl_ca"] = ssl_ca
        config["ssl_verify_cert"] = _env_flag(f"{prefix}SSL_VERIFY_CERT", True)
        config["ssl_verify_identity"] = _env_flag(f"{prefix}SSL_VERIFY_IDENTITY", True)
    elif _env_flag(f"{prefix}SSL_DISABLED", False):
        config["ssl_disabled"] = True

    return config


def fetch_rows(connection, query: str, params: tuple | None = None):
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(query, params or ())
        return cursor.fetchall()
    finally:
        cursor.close()


def fetch_table_columns(connection, table_name: str) -> list[str]:
    rows = fetch_rows(
        connection,
        """
        SELECT COLUMN_NAME
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = %s
        ORDER BY ORDINAL_POSITION
        """,
        (table_name,),
    )
    return [row["COLUMN_NAME"] for row in rows]


def chunked(items: list[dict], size: int) -> Iterable[list[dict]]:
    for start in range(0, len(items), size):
        yield items[start:start + size]


def upsert_table(source_connection, target_connection, table_name: str, pk_column: str):
    columns = fetch_table_columns(target_connection, table_name)
    if not columns:
        raise RuntimeError(f"Не вдалося знайти колонки таблиці {table_name}.")

    rows = fetch_rows(
        source_connection,
        f"SELECT {', '.join(columns)} FROM {table_name} ORDER BY {pk_column}",
    )
    if not rows:
        print(f"{table_name}: 0 рядків")
        return 0

    column_sql = ", ".join(columns)
    placeholders = ", ".join(["%s"] * len(columns))
    update_columns = [column for column in columns if column != pk_column]
    update_sql = ", ".join(f"{column} = VALUES({column})" for column in update_columns)
    query = (
        f"INSERT INTO {table_name} ({column_sql}) VALUES ({placeholders}) "
        f"ON DUPLICATE KEY UPDATE {update_sql}"
    )

    cursor = target_connection.cursor()
    try:
        for batch in chunked(rows, 500):
            values = [tuple(row[column] for column in columns) for row in batch]
            cursor.executemany(query, values)
        target_connection.commit()
    finally:
        cursor.close()

    reset_auto_increment(target_connection, table_name, pk_column)
    print(f"{table_name}: {len(rows)} рядків")
    return len(rows)


def reset_auto_increment(connection, table_name: str, id_column: str):
    cursor = connection.cursor()
    try:
        cursor.execute(f"SELECT COALESCE(MAX({id_column}), 0) + 1 FROM {table_name}")
        next_id = int(cursor.fetchone()[0])
        cursor.execute(f"ALTER TABLE {table_name} AUTO_INCREMENT = {next_id}")
        connection.commit()
    finally:
        cursor.close()


def migrate_all(source_connection, target_connection):
    totals: dict[str, int] = {}
    for table in TABLES:
        totals[table["name"]] = upsert_table(
            source_connection,
            target_connection,
            table["name"],
            table["pk"],
        )

    print()
    print("Підсумок міграції:")
    for table_name, row_count in totals.items():
        print(f"- {table_name}: {row_count}")


def main():
    source_defaults = {
        "host": "localhost",
        "port": "3306",
        "user": "root",
        "password": "1111",
        "database": "agro_calc",
    }
    target_defaults = {
        "host": "localhost",
        "port": "3306",
        "user": "root",
        "password": "1111",
        "database": "agro_calc",
    }

    source_config = load_config("SRC_AGRO_DB_", source_defaults)
    target_config = load_config("AGRO_DB_", target_defaults)

    print("Локальна база:", source_config["host"], source_config["database"])
    print("Онлайн база:", target_config["host"], target_config["database"])
    print()

    init_database()

    source_connection = mysql.connector.connect(**source_config)
    target_connection = mysql.connector.connect(**target_config)
    try:
        migrate_all(source_connection, target_connection)
    finally:
        source_connection.close()
        target_connection.close()


if __name__ == "__main__":
    main()
