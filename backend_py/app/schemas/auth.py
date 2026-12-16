from typing import Literal

from pydantic import ConfigDict, Field, field_validator

from app.schemas.common import StrictSchema

AllowedRole = Literal["DOCENTE", "REPRESENTANTE", "DECE"]


class LoginRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    correo: str = Field(..., min_length=3, max_length=150)
    password: str = Field(..., min_length=1, max_length=256)
    rol: str | None = Field(default=None)
    recordarme: bool = Field(default=False)

    @field_validator("correo")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise ValueError("Ingresa un correo electrónico válido.")
        return cleaned

    @field_validator("rol")
    @classmethod
    def normalize_role(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().upper()
        if not cleaned:
            return None
        if cleaned not in {"DOCENTE", "REPRESENTANTE", "DECE"}:
            raise ValueError("El perfil seleccionado no es válido.")
        return cleaned
