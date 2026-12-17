import re
import secrets
from datetime import date

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 8

EMAIL_REGEX = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")
PHONE_REGEX = re.compile(r"^[0-9+\-\s()]{7,20}$")
INVITATION_CODE_REGEX = re.compile(r"^[A-Z0-9]{8}$")
DATE_REGEX = re.compile(r"^\d{4}-\d{2}-\d{2}$")
AULA_CODE_REGEX = re.compile(r"^\d{1,10}$")


def is_valid_ec_cedula(value: str | None) -> bool:
    """Valida una cédula ecuatoriana de 10 dígitos usando el algoritmo módulo 10."""
    if value is None:
        return True
    cleaned = value.strip()
    if not cleaned:
        return True
    if not cleaned.isdigit() or len(cleaned) != 10:
        return False
    provincia = int(cleaned[:2])
    if not (1 <= provincia <= 24 or provincia == 30):
        return False
    tercer_digito = int(cleaned[2])
    if tercer_digito >= 6:
        return False
    total = 0
    for idx in range(9):
        dig = int(cleaned[idx])
        if idx % 2 == 0:
            dig *= 2
            if dig >= 10:
                dig -= 9
        total += dig
    verificador = (10 - (total % 10)) % 10
    return verificador == int(cleaned[9])


def is_valid_aula_code(value: str) -> bool:
    return bool(AULA_CODE_REGEX.match(value.strip()))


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
