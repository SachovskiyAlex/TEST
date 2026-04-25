import os

import mysql.connector

from database import init_database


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


def fetch_rows(connection, query: str):
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(query)
        return cursor.fetchall()
    finally:
        cursor.close()


def reset_auto_increment(connection, table_name: str, id_column: str):
    cursor = connection.cursor()
    try:
        cursor.execute(f"SELECT COALESCE(MAX({id_column}), 0) + 1 FROM {table_name}")
        next_id = int(cursor.fetchone()[0])
        cursor.execute(f"ALTER TABLE {table_name} AUTO_INCREMENT = {next_id}")
        connection.commit()
    finally:
        cursor.close()


def migrate_nozzles(source_connection, target_connection):
    nozzles = fetch_rows(
        source_connection,
        "SELECT nozlesID, nozlesName FROM nozles ORDER BY nozlesID",
    )
    parameters = fetch_rows(
        source_connection,
        "SELECT id, nozlesID, pressure, speed, flow_rate FROM parameters ORDER BY id",
    )

    cursor = target_connection.cursor()
    try:
        for row in nozzles:
            cursor.execute(
                """
                INSERT INTO nozles (nozlesID, nozlesName)
                VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE
                    nozlesName = VALUES(nozlesName)
                """,
                (row["nozlesID"], row["nozlesName"]),
            )

        for row in parameters:
            cursor.execute(
                """
                INSERT INTO parameters (id, nozlesID, pressure, speed, flow_rate)
                VALUES (%s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    nozlesID = VALUES(nozlesID),
                    pressure = VALUES(pressure),
                    speed = VALUES(speed),
                    flow_rate = VALUES(flow_rate)
                """,
                (
                    row["id"],
                    row["nozlesID"],
                    row["pressure"],
                    row["speed"],
                    row["flow_rate"],
                ),
            )

        target_connection.commit()
    finally:
        cursor.close()

    reset_auto_increment(target_connection, "nozles", "nozlesID")
    reset_auto_increment(target_connection, "parameters", "id")

    print(f"Перенесено форсунок: {len(nozzles)}")
    print(f"Перенесено параметрів: {len(parameters)}")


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

    init_database()

    source_connection = mysql.connector.connect(**source_config)
    target_connection = mysql.connector.connect(**target_config)
    try:
        migrate_nozzles(source_connection, target_connection)
    finally:
        source_connection.close()
        target_connection.close()


if __name__ == "__main__":
    main()
