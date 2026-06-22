from __future__ import annotations
import json
import os
import sys
from pathlib import Path
PATH_ENV_KEYS = {"AGRO_DB_SSL_CA"}
FRIENDLY_KEY_MAP = {
    "db_host": "AGRO_DB_HOST",
    "db_port": "AGRO_DB_PORT",
    "db_name": "AGRO_DB_NAME",
    "db_user": "AGRO_DB_USER",
    "db_password": "AGRO_DB_PASSWORD",
    "db_ssl_ca": "AGRO_DB_SSL_CA",
    "db_ssl_verify_cert": "AGRO_DB_SSL_VERIFY_CERT",
    "db_ssl_verify_identity": "AGRO_DB_SSL_VERIFY_IDENTITY",
    "admin_username": "AGRO_ADMIN_USERNAME",
    "admin_password": "AGRO_ADMIN_PASSWORD",
    "admin_full_name": "AGRO_ADMIN_FULL_NAME",
}
def _app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent
def _config_dirs() -> list[Path]:
    app_dir = _app_dir()
    dirs = [app_dir, Path.cwd()]
    if not getattr(sys, "frozen", False) and app_dir.name == "src":
        dirs.append(app_dir.parent)
    unique_dirs: list[Path] = []
    seen: set[str] = set()
    for directory in dirs:
        key = str(directory.resolve()) if directory.exists() else str(directory)
        if key not in seen:
            seen.add(key)
            unique_dirs.append(directory)
    return unique_dirs
def _candidate_files() -> list[Path]:
    candidates: list[Path] = []
    explicit_config = os.getenv("AGROCALC_CONFIG")
    if explicit_config:
        candidates.append(Path(explicit_config).expanduser())
    for filename in ("agrocalc.env", "config.json"):
        for directory in _config_dirs():
            candidates.append(directory / filename)
    unique_candidates: list[Path] = []
    seen: set[str] = set()
    for path in candidates:
        key = str(path.resolve()) if path.exists() else str(path)
        if key not in seen:
            seen.add(key)
            unique_candidates.append(path)
    return unique_candidates
def _strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value
def _parse_env_file(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key:
            continue
        data[key] = _strip_quotes(value)
    return data
def _stringify(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)
def _flatten_json(data: dict) -> dict[str, str]:
    flat: dict[str, str] = {}
    db_section = data.get("db")
    if isinstance(db_section, dict):
        for key, value in db_section.items():
            mapped_key = FRIENDLY_KEY_MAP.get(f"db_{key}")
            if mapped_key and value is not None:
                flat[mapped_key] = _stringify(value)
    admin_section = data.get("bootstrap_admin")
    if isinstance(admin_section, dict):
        for key, value in admin_section.items():
            mapped_key = FRIENDLY_KEY_MAP.get(f"admin_{key}")
            if mapped_key and value is not None:
                flat[mapped_key] = _stringify(value)
    for key, value in data.items():
        if key in {"db", "bootstrap_admin"} or value is None:
            continue
        mapped_key = FRIENDLY_KEY_MAP.get(key, key)
        flat[mapped_key] = _stringify(value)
    return flat
def _parse_json_file(path: Path) -> dict[str, str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("config.json має містити JSON-об'єкт.")
    return _flatten_json(data)
def _resolve_value(key: str, value: str, base_dir: Path) -> str:
    if key not in PATH_ENV_KEYS or not value:
        return value
    path = Path(value).expanduser()
    if path.is_absolute():
        return str(path)
    return str((base_dir / path).resolve())
def load_runtime_config(override: bool = False) -> str | None:
    for config_path in _candidate_files():
        if not config_path.exists():
            continue
        if config_path.suffix.lower() == ".json":
            config_data = _parse_json_file(config_path)
        else:
            config_data = _parse_env_file(config_path)
        base_dir = config_path.resolve().parent
        for key, value in config_data.items():
            if not override and os.getenv(key):
                continue
            os.environ[key] = _resolve_value(key, value, base_dir)
        return str(config_path.resolve())
    return None
import base64
import hashlib
import hmac
import secrets
PASSWORD_SALT_BYTES = 16
PASSWORD_HASH_BYTES = 64
SCRYPT_N = 2 ** 14
SCRYPT_R = 8
SCRYPT_P = 1
def normalize_username(username: str) -> str:
    return username.strip()
def validate_password(password: str) -> None:
    if len(password) < 8:
        raise ValueError("Пароль має містити щонайменше 8 символів.")
def hash_password(password: str, salt_b64: str | None = None) -> tuple[str, str]:
    validate_password(password)
    if salt_b64:
        salt = base64.b64decode(salt_b64.encode("ascii"))
    else:
        salt = secrets.token_bytes(PASSWORD_SALT_BYTES)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=PASSWORD_HASH_BYTES,
    )
    return (
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(digest).decode("ascii"),
    )
def verify_password(password: str, salt_b64: str, expected_hash_b64: str) -> bool:
    try:
        _, actual_hash_b64 = hash_password(password, salt_b64)
    except ValueError:
        return False
    return hmac.compare_digest(actual_hash_b64, expected_hash_b64)
import os
from typing import Any
import mysql.connector
from mysql.connector import IntegrityError, pooling
from security import hash_password, normalize_username, verify_password
_POOL = None
_POOL_KEY = None
_POOL_NAME = "agrocalc_pool"
_POOL_SIZE = int(os.getenv("AGRO_DB_POOL_SIZE", "6"))
def _env_flag(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}
def load_db_config() -> dict[str, Any]:
    config: dict[str, Any] = {
        "host": os.getenv("AGRO_DB_HOST", "localhost"),
        "port": int(os.getenv("AGRO_DB_PORT", "3306")),
        "user": os.getenv("AGRO_DB_USER", "root"),
        "password": os.getenv("AGRO_DB_PASSWORD", "1111"),
        "database": os.getenv("AGRO_DB_NAME", "agro_calc"),
    }
    ssl_ca = os.getenv("AGRO_DB_SSL_CA")
    if ssl_ca:
        config["ssl_ca"] = ssl_ca
        config["ssl_verify_cert"] = _env_flag("AGRO_DB_SSL_VERIFY_CERT", True)
        config["ssl_verify_identity"] = _env_flag("AGRO_DB_SSL_VERIFY_IDENTITY", True)
    elif _env_flag("AGRO_DB_SSL_DISABLED", False):
        config["ssl_disabled"] = True
    return config
def get_connection(with_database: bool = True):
    config = load_db_config()
    if not with_database:
        config.pop("database", None)
        return mysql.connector.connect(**config)
    return _get_pooled_connection(config)
def _pool_config_key(config: dict[str, Any]) -> tuple[Any, ...]:
    return tuple(sorted(config.items()))
def _get_pooled_connection(config: dict[str, Any]):
    global _POOL, _POOL_KEY
    pool_key = _pool_config_key(config)
    if _POOL is None or _POOL_KEY != pool_key:
        _POOL = pooling.MySQLConnectionPool(
            pool_name=_POOL_NAME,
            pool_size=max(1, _POOL_SIZE),
            pool_reset_session=True,
            **config,
        )
        _POOL_KEY = pool_key
    return _POOL.get_connection()
підключитись = get_connection
def _execute(query: str, params: tuple[Any, ...] | None = None, *, fetch: bool = False,
             dictionary: bool = False, with_database: bool = True):
    conn = get_connection(with_database=with_database)
    cursor = conn.cursor(dictionary=dictionary)
    try:
        cursor.execute(query, params or ())
        if fetch:
            return cursor.fetchall()
        conn.commit()
        return cursor.lastrowid
    finally:
        cursor.close()
        conn.close()
def _execute_many(query: str, params_list: list[tuple[Any, ...]]):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.executemany(query, params_list)
        conn.commit()
    finally:
        cursor.close()
        conn.close()
def _column_exists(conn, table_name: str, column_name: str) -> bool:
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE()
              AND TABLE_NAME = %s
              AND COLUMN_NAME = %s
            """,
            (table_name, column_name),
        )
        count = cursor.fetchone()[0]
        return count > 0
    finally:
        cursor.close()
def _ensure_column(conn, table_name: str, column_name: str, definition: str):
    if _column_exists(conn, table_name, column_name):
        return
    cursor = conn.cursor()
    try:
        cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}")
        conn.commit()
    finally:
        cursor.close()
def init_database():
    db_name = load_db_config()["database"]
    conn = get_connection(with_database=False)
    cursor = conn.cursor()
    try:
        cursor.execute(
            f"CREATE DATABASE IF NOT EXISTS {db_name} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
        conn.commit()
    finally:
        cursor.close()
        conn.close()
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS fields (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                area DECIMAL(10,2) NOT NULL DEFAULT 0
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS chemicals (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                rate_min DECIMAL(10,3) NOT NULL DEFAULT 0,
                rate_max DECIMAL(10,3) NOT NULL DEFAULT 0
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS nozles (
                nozlesID INT AUTO_INCREMENT PRIMARY KEY,
                nozlesName VARCHAR(255) NOT NULL
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS parameters (
                id INT AUTO_INCREMENT PRIMARY KEY,
                nozlesID INT NOT NULL,
                pressure DECIMAL(10,2) NOT NULL DEFAULT 0,
                speed DECIMAL(10,2) NOT NULL DEFAULT 0,
                flow_rate DECIMAL(10,3) NOT NULL DEFAULT 0
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS history (
                id INT AUTO_INCREMENT PRIMARY KEY,
                field_name VARCHAR(255) NOT NULL,
                area DECIMAL(10,2) NOT NULL,
                pesticide_name VARCHAR(255) NOT NULL,
                rate DECIMAL(10,3) NOT NULL,
                nozzle_type VARCHAR(255) NOT NULL,
                pressure DECIMAL(10,2) NOT NULL,
                speed DECIMAL(10,2) NOT NULL,
                water_flow DECIMAL(10,2) NOT NULL,
                total_pesticide DECIMAL(10,3) NOT NULL,
                total_water DECIMAL(10,2) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """
        )
        _ensure_column(conn, "fields", "area_ha", "DECIMAL(10,2) NULL")
        _ensure_column(conn, "fields", "farm_id", "INT NULL")
        _ensure_column(conn, "fields", "cadastral_number", "VARCHAR(255) NULL")
        _ensure_column(conn, "fields", "bonitet", "INT NULL DEFAULT 100")
        cursor.execute(
            "UPDATE fields SET area_ha = ROUND(area / 100, 2) WHERE area_ha IS NULL"
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS farms (
                farm_id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                tax_id VARCHAR(32) NULL UNIQUE,
                area_total DECIMAL(10,2) NOT NULL DEFAULT 0
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS crops (
                crop_id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                yield_expected DECIMAL(10,2) DEFAULT 0,
                n_removal DECIMAL(10,2) DEFAULT 0,
                p_removal DECIMAL(10,2) DEFAULT 0,
                k_removal DECIMAL(10,2) DEFAULT 0,
                price_per_centner DECIMAL(10,2) DEFAULT 0
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS fertilizers (
                fertilizer_id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                n_content DECIMAL(10,2) DEFAULT 0,
                p_content DECIMAL(10,2) DEFAULT 0,
                k_content DECIMAL(10,2) DEFAULT 0,
                price_per_kg DECIMAL(10,2) DEFAULT 0
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS calculations_norms (
                calc_id INT AUTO_INCREMENT PRIMARY KEY,
                field_id INT NOT NULL,
                crop_id INT NOT NULL,
                fertilizer_id INT NULL,
                n_dose DECIMAL(10,2) DEFAULT 0,
                p_dose DECIMAL(10,2) DEFAULT 0,
                k_dose DECIMAL(10,2) DEFAULT 0,
                estimated_cost_per_ha DECIMAL(10,2) DEFAULT 0,
                calc_date DATE NOT NULL
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS yield_forecasts (
                forecast_id INT AUTO_INCREMENT PRIMARY KEY,
                field_id INT NOT NULL,
                crop_id INT NOT NULL,
                yield_predicted DECIMAL(10,2) DEFAULT 0,
                far DECIMAL(10,2) DEFAULT 0,
                moisture DECIMAL(10,2) DEFAULT 0,
                method VARCHAR(255),
                forecast_date DATE NOT NULL
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS financials (
                fin_id INT AUTO_INCREMENT PRIMARY KEY,
                forecast_id INT NOT NULL,
                cost_per_ha DECIMAL(10,2) DEFAULT 0,
                revenue_per_ha DECIMAL(10,2) DEFAULT 0,
                profit_per_ha DECIMAL(10,2) DEFAULT 0,
                roi_percent DECIMAL(10,2) DEFAULT 0,
                period YEAR NOT NULL
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(191) NOT NULL UNIQUE,
                full_name VARCHAR(255) NULL,
                password_salt VARCHAR(255) NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                is_active TINYINT(1) NOT NULL DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                last_login_at TIMESTAMP NULL DEFAULT NULL
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """
        )
        conn.commit()
    finally:
        cursor.close()
        conn.close()
    ensure_bootstrap_admin()
def get_user_by_username(username: str):
    normalized_username = normalize_username(username)
    rows = _execute(
        """
        SELECT
            user_id,
            username,
            full_name,
            password_salt,
            password_hash,
            is_active,
            created_at,
            updated_at,
            last_login_at
        FROM users
        WHERE username = %s
        LIMIT 1
        """,
        (normalized_username,),
        fetch=True,
        dictionary=True,
    )
    return rows[0] if rows else None
def count_users() -> int:
    rows = _execute(
        "SELECT COUNT(*) AS total FROM users",
        fetch=True,
        dictionary=True,
    )
    return int(rows[0]["total"]) if rows else 0
def create_user(username: str, password: str, full_name: str | None = None, is_active: bool = True):
    normalized_username = normalize_username(username)
    if not normalized_username:
        raise ValueError("Логін не може бути порожнім.")
    salt_b64, password_hash_b64 = hash_password(password)
    cleaned_full_name = (full_name or "").strip() or None
    return _execute(
        """
        INSERT INTO users (username, full_name, password_salt, password_hash, is_active)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (normalized_username, cleaned_full_name, salt_b64, password_hash_b64, 1 if is_active else 0),
    )
def ensure_bootstrap_admin():
    username = normalize_username(os.getenv("AGRO_ADMIN_USERNAME", ""))
    password = os.getenv("AGRO_ADMIN_PASSWORD", "")
    full_name = os.getenv("AGRO_ADMIN_FULL_NAME", "Administrator")
    if count_users() > 0 or not username or not password:
        return None
    try:
        return create_user(username, password, full_name=full_name, is_active=True)
    except IntegrityError:
        return None
def authenticate_user(username: str, password: str):
    user = get_user_by_username(username)
    if not user or not bool(user.get("is_active")):
        return None
    if not verify_password(password, user["password_salt"], user["password_hash"]):
        return None
    _execute(
        "UPDATE users SET last_login_at = CURRENT_TIMESTAMP WHERE user_id = %s",
        (user["user_id"],),
    )
    user["last_login_at"] = None
    user.pop("password_salt", None)
    user.pop("password_hash", None)
    return user
def додати_поле(name: str, area: float, farm_id: int | None = None,
                cadastral_number: str | None = None, bonitet: int | None = 100,
                is_hectares: bool = False):
    area_value = float(area)
    area_ares = round(area_value * 100, 2) if is_hectares else round(area_value, 2)
    area_ha = round(area_value, 2) if is_hectares else round(area_value / 100, 2)
    return _execute(
        """
        INSERT INTO fields (name, area, area_ha, farm_id, cadastral_number, bonitet)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (name, area_ares, area_ha, farm_id, cadastral_number, bonitet),
    )
def додати_препарат(name: str, rate_min: float, rate_max: float):
    return _execute(
        "INSERT INTO chemicals (name, rate_min, rate_max) VALUES (%s, %s, %s)",
        (name, rate_min, rate_max),
    )
def отримати_поля():
    return _execute(
        "SELECT id, name, area FROM fields ORDER BY name",
        fetch=True,
    )
def отримати_препарати():
    return _execute(
        "SELECT id, name, rate_min, rate_max FROM chemicals ORDER BY name",
        fetch=True,
    )
def отримати_форсунки():
    return _execute(
        """
        SELECT
            parameters.id,
            nozles.nozlesName,
            parameters.pressure,
            parameters.speed,
            parameters.flow_rate
        FROM parameters
        JOIN nozles ON parameters.nozlesID = nozles.nozlesID
        ORDER BY nozles.nozlesName, parameters.pressure, parameters.speed
        """,
        fetch=True,
    )
def видалити_поле(name: str):
    _execute("DELETE FROM fields WHERE name = %s", (name,))
def видалити_поле_за_id(field_id: int):
    _execute("DELETE FROM fields WHERE id = %s", (field_id,))
def видалити_препарат(name: str):
    _execute("DELETE FROM chemicals WHERE name = %s", (name,))
def зберегти_в_історію(field_name: str, area: float, pesticide_name: str, rate: float,
                       nozzle_type: str, pressure: float, speed: float,
                       water_flow: float, total_pesticide: float, total_water: float):
    _execute(
        """
        INSERT INTO history (
            field_name, area, pesticide_name, rate, nozzle_type,
            pressure, speed, water_flow, total_pesticide, total_water
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (field_name, area, pesticide_name, rate, nozzle_type, pressure,
         speed, water_flow, total_pesticide, total_water),
    )
def отримати_історію():
    return _execute(
        """
        SELECT id, field_name, area, pesticide_name, rate, nozzle_type,
               pressure, speed, water_flow, total_pesticide, total_water, created_at
        FROM history
        ORDER BY created_at DESC, id DESC
        """,
        fetch=True,
    )
def видалити_з_історії(record_id: int):
    _execute("DELETE FROM history WHERE id = %s", (record_id,))
def додати_господарство(name: str, tax_id: str | None, area_total: float):
    cleaned_tax_id = tax_id.strip() if tax_id and tax_id.strip() else None
    return _execute(
        "INSERT INTO farms (name, tax_id, area_total) VALUES (%s, %s, %s)",
        (name, cleaned_tax_id, area_total),
    )
def отримати_господарства():
    return _execute(
        "SELECT farm_id, name, tax_id, area_total FROM farms ORDER BY name",
        fetch=True,
        dictionary=True,
    )
def видалити_господарство(farm_id: int):
    _execute("UPDATE fields SET farm_id = NULL WHERE farm_id = %s", (farm_id,))
    _execute("DELETE FROM farms WHERE farm_id = %s", (farm_id,))
def отримати_агро_поля():
    return _execute(
        """
        SELECT
            f.id AS field_id,
            f.name,
            f.area AS area_ares,
            COALESCE(f.area_ha, ROUND(f.area / 100, 2)) AS area_ha,
            COALESCE(f.bonitet, 100) AS bonitet,
            f.cadastral_number,
            f.farm_id,
            farms.name AS farm_name
        FROM fields f
        LEFT JOIN farms ON farms.farm_id = f.farm_id
        ORDER BY f.name
        """,
        fetch=True,
        dictionary=True,
    )
def отримати_агро_поле_за_id(field_id: int):
    rows = _execute(
        """
        SELECT
            f.id AS field_id,
            f.name,
            f.area AS area_ares,
            COALESCE(f.area_ha, ROUND(f.area / 100, 2)) AS area_ha,
            COALESCE(f.bonitet, 100) AS bonitet,
            f.cadastral_number,
            f.farm_id,
            farms.name AS farm_name
        FROM fields f
        LEFT JOIN farms ON farms.farm_id = f.farm_id
        WHERE f.id = %s
        """,
        (field_id,),
        fetch=True,
        dictionary=True,
    )
    return rows[0] if rows else None
def додати_культуру(name: str, yield_expected: float, n_removal: float,
                   p_removal: float, k_removal: float, price_per_centner: float):
    return _execute(
        """
        INSERT INTO crops (
            name, yield_expected, n_removal, p_removal, k_removal, price_per_centner
        ) VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (name, yield_expected, n_removal, p_removal, k_removal, price_per_centner),
    )
def отримати_культури():
    return _execute(
        """
        SELECT crop_id, name, yield_expected, n_removal, p_removal, k_removal, price_per_centner
        FROM crops
        ORDER BY name
        """,
        fetch=True,
        dictionary=True,
    )
def отримати_культуру_за_id(crop_id: int):
    rows = _execute(
        "SELECT crop_id, name, yield_expected, n_removal, p_removal, k_removal, price_per_centner FROM crops WHERE crop_id = %s",
        (crop_id,),
        fetch=True,
        dictionary=True,
    )
    return rows[0] if rows else None
def видалити_культуру(crop_id: int):
    _execute("DELETE FROM crops WHERE crop_id = %s", (crop_id,))
def додати_добриво(name: str, n_content: float, p_content: float,
                   k_content: float, price_per_kg: float):
    return _execute(
        """
        INSERT INTO fertilizers (name, n_content, p_content, k_content, price_per_kg)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (name, n_content, p_content, k_content, price_per_kg),
    )
def отримати_добрива():
    return _execute(
        """
        SELECT fertilizer_id, name, n_content, p_content, k_content, price_per_kg
        FROM fertilizers
        ORDER BY name
        """,
        fetch=True,
        dictionary=True,
    )
def отримати_добриво_за_id(fertilizer_id: int):
    rows = _execute(
        "SELECT fertilizer_id, name, n_content, p_content, k_content, price_per_kg FROM fertilizers WHERE fertilizer_id = %s",
        (fertilizer_id,),
        fetch=True,
        dictionary=True,
    )
    return rows[0] if rows else None
def видалити_добриво(fertilizer_id: int):
    _execute("DELETE FROM fertilizers WHERE fertilizer_id = %s", (fertilizer_id,))
def зберегти_розрахунок_норми(field_id: int, crop_id: int, fertilizer_id: int | None,
                             n_dose: float, p_dose: float, k_dose: float,
                             estimated_cost_per_ha: float, calc_date: str):
    return _execute(
        """
        INSERT INTO calculations_norms (
            field_id, crop_id, fertilizer_id, n_dose, p_dose, k_dose,
            estimated_cost_per_ha, calc_date
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (field_id, crop_id, fertilizer_id, n_dose, p_dose, k_dose, estimated_cost_per_ha, calc_date),
    )
def отримати_історію_норм():
    return _execute(
        """
        SELECT
            cn.calc_id,
            cn.calc_date,
            f.name AS field_name,
            f.cadastral_number,
            COALESCE(f.area_ha, ROUND(f.area / 100, 2)) AS area_ha,
            COALESCE(f.bonitet, 100) AS bonitet,
            c.name AS crop_name,
            fert.name AS fertilizer_name,
            cn.n_dose,
            cn.p_dose,
            cn.k_dose,
            cn.estimated_cost_per_ha
        FROM calculations_norms cn
        LEFT JOIN fields f ON f.id = cn.field_id
        LEFT JOIN crops c ON c.crop_id = cn.crop_id
        LEFT JOIN fertilizers fert ON fert.fertilizer_id = cn.fertilizer_id
        ORDER BY cn.calc_date DESC, cn.calc_id DESC
        """,
        fetch=True,
        dictionary=True,
    )
def видалити_розрахунок_норми(calc_id: int):
    _execute("DELETE FROM calculations_norms WHERE calc_id = %s", (calc_id,))
def зберегти_прогноз(field_id: int, crop_id: int, yield_predicted: float,
                    far: float, moisture: float, method: str, forecast_date: str):
    return _execute(
        """
        INSERT INTO yield_forecasts (
            field_id, crop_id, yield_predicted, far, moisture, method, forecast_date
        ) VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (field_id, crop_id, yield_predicted, far, moisture, method, forecast_date),
    )
def отримати_прогнози():
    return _execute(
        "SELECT forecast_id, field_id, crop_id, yield_predicted, far, moisture, method, forecast_date FROM yield_forecasts ORDER BY forecast_date DESC, forecast_id DESC",
        fetch=True,
        dictionary=True,
    )
def отримати_прогнози_розширені():
    return _execute(
        """
        SELECT
            yf.forecast_id,
            yf.field_id,
            yf.crop_id,
            yf.yield_predicted,
            yf.far,
            yf.moisture,
            yf.method,
            yf.forecast_date,
            f.name AS field_name,
            f.cadastral_number,
            COALESCE(f.area_ha, ROUND(f.area / 100, 2)) AS area_ha,
            COALESCE(f.bonitet, 100) AS bonitet,
            c.name AS crop_name,
            c.price_per_centner
        FROM yield_forecasts yf
        LEFT JOIN fields f ON f.id = yf.field_id
        LEFT JOIN crops c ON c.crop_id = yf.crop_id
        ORDER BY yf.forecast_date DESC, yf.forecast_id DESC
        """,
        fetch=True,
        dictionary=True,
    )
def отримати_прогноз_за_id(forecast_id: int):
    rows = _execute(
        """
        SELECT
            yf.forecast_id,
            yf.field_id,
            yf.crop_id,
            yf.yield_predicted,
            yf.far,
            yf.moisture,
            yf.method,
            yf.forecast_date,
            f.name AS field_name,
            f.cadastral_number,
            COALESCE(f.area_ha, ROUND(f.area / 100, 2)) AS area_ha,
            COALESCE(f.bonitet, 100) AS bonitet,
            c.name AS crop_name,
            c.price_per_centner
        FROM yield_forecasts yf
        LEFT JOIN fields f ON f.id = yf.field_id
        LEFT JOIN crops c ON c.crop_id = yf.crop_id
        WHERE yf.forecast_id = %s
        """,
        (forecast_id,),
        fetch=True,
        dictionary=True,
    )
    return rows[0] if rows else None
def видалити_прогноз_за_id(forecast_id: int):
    _execute("DELETE FROM financials WHERE forecast_id = %s", (forecast_id,))
    _execute("DELETE FROM yield_forecasts WHERE forecast_id = %s", (forecast_id,))
def зберегти_фінансовий_розрахунок(forecast_id: int, cost_per_ha: float,
                                 revenue_per_ha: float, profit_per_ha: float,
                                 roi_percent: float, period: int):
    return _execute(
        """
        INSERT INTO financials (
            forecast_id, cost_per_ha, revenue_per_ha, profit_per_ha, roi_percent, period
        ) VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (forecast_id, cost_per_ha, revenue_per_ha, profit_per_ha, roi_percent, period),
    )
def отримати_фінансові_розрахунки():
    return _execute(
        """
        SELECT
            fin.fin_id,
            fin.period,
            fin.cost_per_ha,
            fin.revenue_per_ha,
            fin.profit_per_ha,
            fin.roi_percent,
            yf.forecast_id,
            yf.yield_predicted,
            f.name AS field_name,
            f.cadastral_number,
            COALESCE(f.area_ha, ROUND(f.area / 100, 2)) AS area_ha,
            c.name AS crop_name
        FROM financials fin
        LEFT JOIN yield_forecasts yf ON yf.forecast_id = fin.forecast_id
        LEFT JOIN fields f ON f.id = yf.field_id
        LEFT JOIN crops c ON c.crop_id = yf.crop_id
        ORDER BY fin.period DESC, fin.fin_id DESC
        """,
        fetch=True,
        dictionary=True,
    )
def видалити_фінансовий_розрахунок(fin_id: int):
    _execute("DELETE FROM financials WHERE fin_id = %s", (fin_id,))
from __future__ import annotations
import calendar
import ctypes
import math
import os
import re
import tkinter as tk
import webbrowser
from datetime import datetime
from html import unescape
from tkinter import messagebox, ttk
import requests
try:
    from tkintermapview import TkinterMapView
except ImportError:
    TkinterMapView = None
try:
    import mapbox_vector_tile
except ImportError:
    mapbox_vector_tile = None
from config_loader import load_runtime_config
load_runtime_config()
from database import (
    authenticate_user,
    count_users,
    create_user,
    init_database,
    load_db_config,
    додати_господарство,
    додати_поле,
    додати_препарат,
    додати_культуру,
    додати_добриво,
    видалити_господарство,
    видалити_поле_за_id,
    видалити_препарат,
    видалити_культуру,
    видалити_добриво,
    видалити_розрахунок_норми,
    видалити_прогноз_за_id,
    видалити_фінансовий_розрахунок,
    отримати_історію,
    отримати_препарати,
    отримати_форсунки,
    отримати_господарства,
    отримати_агро_поля,
    отримати_агро_поле_за_id,
    отримати_культури,
    отримати_культуру_за_id,
    отримати_добрива,
    отримати_добриво_за_id,
    отримати_історію_норм,
    отримати_прогнози_розширені,
    отримати_прогноз_за_id,
    отримати_фінансові_розрахунки,
    зберегти_в_історію,
    зберегти_розрахунок_норми,
    зберегти_прогноз,
    зберегти_фінансовий_розрахунок,
)
from security import validate_password
def показати_екранну_клавіатуру(event=None):
    path = r"C:\\PROGRA~1\\COMMON~1\\MICROS~1\\ink\\tabtip.exe"
    if os.path.exists(path):
        try:
            ctypes.windll.shell32.ShellExecuteW(None, "open", path, None, None, 1)
        except Exception as exc:
            print(f"Не вдалося запустити клавіатуру: {exc}")
def _safe_float(value, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default
def _haversine_distance_m(point_a: tuple[float, float], point_b: tuple[float, float]) -> float:
    lat1, lon1 = map(math.radians, point_a)
    lat2, lon2 = map(math.radians, point_b)
    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1
    sin_lat = math.sin(delta_lat / 2)
    sin_lon = math.sin(delta_lon / 2)
    arc = sin_lat ** 2 + math.cos(lat1) * math.cos(lat2) * sin_lon ** 2
    return 2 * 6371008.8 * math.asin(min(1.0, math.sqrt(arc)))
def _path_length_m(points: list[tuple[float, float]], closed: bool = False) -> float:
    if len(points) < 2:
        return 0.0
    segments = list(zip(points, points[1:]))
    if closed and len(points) > 2:
        segments.append((points[-1], points[0]))
    return sum(_haversine_distance_m(start, end) for start, end in segments)
def _polygon_area_m2(points: list[tuple[float, float]]) -> float:
    if len(points) < 3:
        return 0.0
    avg_lat_rad = math.radians(sum(lat for lat, _ in points) / len(points))
    projected = [
        (
            6371008.8 * math.radians(lon) * math.cos(avg_lat_rad),
            6371008.8 * math.radians(lat),
        )
        for lat, lon in points
    ]
    area = 0.0
    for index, (x1, y1) in enumerate(projected):
        x2, y2 = projected[(index + 1) % len(projected)]
        area += x1 * y2 - x2 * y1
    return abs(area) / 2
def _geocode_location(query: str) -> tuple[float, float] | None:
    url = "https://nominatim.openstreetmap.org/search"
    headers = {
        "User-Agent": "AgroCalcFieldArea/1.0 (desktop field measurement app)",
        "Accept-Language": "uk,en;q=0.9",
    }
    params_variants = [
        {
            "q": query,
            "format": "jsonv2",
            "limit": 1,
            "addressdetails": 1,
        }
    ]
    if "україна" not in query.lower() and "ukraine" not in query.lower():
        params_variants.append(
            {
                "q": f"{query}, Україна",
                "format": "jsonv2",
                "limit": 1,
                "addressdetails": 1,
            }
        )
    for params in params_variants:
        response = requests.get(url, params=params, headers=headers, timeout=10)
        response.raise_for_status()
        payload = response.json()
        if payload:
            return float(payload[0]["lat"]), float(payload[0]["lon"])
    return None
def _lookup_cadastral_location(query: str) -> dict[str, str | float] | None:
    url = "https://kadastrova-karta.com/search"
    headers = {
        "User-Agent": "AgroCalcCadastre/1.0 (desktop cadastral lookup)",
        "Accept-Language": "uk,en;q=0.9",
    }
    response = requests.get(
        url,
        params={"q": query},
        headers=headers,
        timeout=12,
    )
    response.raise_for_status()
    payload = response.text
    coordinates_match = re.search(r'data-lat="([^"]+)"\s+data-lng="([^"]+)"', payload)
    if not coordinates_match:
        return None
    cadastral_match = re.search(r'<div class="mb-1 font-bold">([^<]+)</div>', payload)
    address_match = re.search(r'<span class="font-bold">[^<]*</span>\s*([^<]+)', payload)
    cadastral_number = unescape(cadastral_match.group(1).strip()) if cadastral_match else query
    address = unescape(address_match.group(1).strip()) if address_match else "Адреса відсутня"
    return {
        "cadastral_number": cadastral_number,
        "address": address,
        "latitude": float(coordinates_match.group(1)),
        "longitude": float(coordinates_match.group(2)),
    }

