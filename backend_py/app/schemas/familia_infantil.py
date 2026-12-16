from pydantic import ConfigDict, Field, field_validator

from app.core.utils import is_valid_email, is_valid_phone
from app.schemas.common import StrictSchema
from app.schemas.docente import VALID_AVATARS


class RegistroFamiliarRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    codigo: str = Field(..., min_length=8, max_length=8)
    nombres: str = Field(..., min_length=2, max_length=100)
    apellidos: str = Field(..., min_length=2, max_length=100)
    correo: str = Field(..., min_length=3, max_length=150)
    password: str = Field(..., min_length=8, max_length=72)
    telefonoContacto: str | None = Field(default="", max_length=20)
    parentesco: str = Field(default="Representante", min_length=2, max_length=40)

    @field_validator("codigo")
    @classmethod
    def check_codigo(cls, v: str) -> str:
        cleaned = v.strip().upper()
        if len(cleaned) != 8 or not cleaned.isalnum():
            raise ValueError("El código debe tener exactamente 8 caracteres alfanuméricos.")
        return cleaned

    @field_validator("correo")
    @classmethod
    def check_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not is_valid_email(cleaned):
            raise ValueError("Ingresa un correo electrónico válido (máximo 150 caracteres).")
        return cleaned

    @field_validator("telefonoContacto")
    @classmethod
    def check_phone(cls, v: str | None) -> str:
        cleaned = (v or "").strip()
        if not is_valid_phone(cleaned):
            raise ValueError("El teléfono de contacto debe tener entre 7 y 20 caracteres válidos.")
        return cleaned


class VincularCodigoRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    codigo: str = Field(..., min_length=8, max_length=8)
    parentesco: str = Field(default="Representante", min_length=2, max_length=40)

    @field_validator("codigo")
    @classmethod
    def check_codigo(cls, v: str) -> str:
        cleaned = v.strip().upper()
        if len(cleaned) != 8 or not cleaned.isalnum():
            raise ValueError("El código debe tener exactamente 8 caracteres alfanuméricos.")
        return cleaned


class AvatarUpdateRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    avatarCodigo: str

    @field_validator("avatarCodigo")
    @classmethod
    def check_avatar(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if cleaned not in VALID_AVATARS:
            raise ValueError("El avatar seleccionado no es válido.")
        return cleaned


class ResultadoJuegoRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    juegoCodigo: str = Field(default="BOSQUE_PAREJAS", min_length=2, max_length=40)
    parejasEncontradas: int = Field(..., ge=0, le=50)
    intentosTotales: int = Field(default=0, ge=0, le=500)
    estrellas: int = Field(default=3, ge=1, le=3)
    completado: bool = Field(default=True)
    puntosOtorgados: int = Field(default=10, ge=0, le=100)
