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
