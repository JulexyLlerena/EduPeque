import re
import secrets
from datetime import date

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 8

EMAIL_REGEX = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")
PHONE_REGEX = re.compile(r"^[0-9+\-\s()]{7,20}$")
INVITATION_CODE_REGEX = re.compile(r"^[A-Z0-9]{8}$")
DATE_REGEX = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def generate_invitation_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


def parse_positive_int(value: str | int | None) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    text = str(value).strip()
    if not text or not text.isdigit():
        return None
    num = int(text)
    return num if num > 0 else None


def parse_iso_date(value: str) -> date | None:
    if not isinstance(value, str) or not DATE_REGEX.match(value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def is_valid_birth_date(value: str, min_year: int = 1900) -> bool:
    parsed = parse_iso_date(value)
    if not parsed:
        return False
    if parsed.year < min_year:
        return False
    return parsed <= date.today()


def is_valid_email(value: str) -> bool:
    cleaned = value.strip().lower()
    return 0 < len(cleaned) <= 150 and bool(EMAIL_REGEX.match(cleaned))


def is_valid_phone(value: str | None) -> bool:
    if value is None:
        return True
    cleaned = value.strip()
    if not cleaned:
        return True
    return len(cleaned) <= 20 and bool(PHONE_REGEX.match(cleaned))
