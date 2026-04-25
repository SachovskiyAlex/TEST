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
