from pydantic import ConfigDict, Field, StrictBool, field_validator

from app.core.utils import is_valid_birth_date, is_valid_email, is_valid_phone
from app.schemas.common import StrictSchema

VALID_AVATARS = {"menta", "violeta", "sol", "coral", "melocoton", "lila", "cielo"}


class ConductaCreateRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    alumnoId: int = Field(..., gt=0)
    categoriaId: int = Field(..., gt=0)
    puntaje: int = Field(..., ge=1, le=5)
    observacion: str = Field(..., min_length=5, max_length=500)
    requiereSeguimientoDece: StrictBool = Field(default=False)


class CodigoGenerarRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    alumnoId: int = Field(..., gt=0)
    diasVigencia: int = Field(default=7, ge=1, le=90)


class DocenteCreateRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    nombres: str = Field(..., min_length=2, max_length=100)
    apellidos: str = Field(..., min_length=2, max_length=100)
    correo: str = Field(..., min_length=3, max_length=150)
    password: str = Field(..., min_length=8, max_length=72)
    especialidad: str | None = Field(default="", max_length=100)
    telefonoContacto: str | None = Field(default="", max_length=20)
    esAdministrador: StrictBool = Field(default=False)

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


class DocenteUpdateRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    nombres: str = Field(..., min_length=2, max_length=100)
    apellidos: str = Field(..., min_length=2, max_length=100)
    especialidad: str | None = Field(default="", max_length=100)
    telefonoContacto: str | None = Field(default="", max_length=20)

    @field_validator("telefonoContacto")
    @classmethod
    def check_phone(cls, v: str | None) -> str:
        cleaned = (v or "").strip()
        if not is_valid_phone(cleaned):
            raise ValueError("El teléfono de contacto debe tener entre 7 y 20 caracteres válidos.")
        return cleaned


class DocenteEstadoRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore")
    activo: StrictBool


class AulaPayloadRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    nombre: str = Field(..., min_length=2, max_length=80)
    nivel: str = Field(..., min_length=2, max_length=50)
    periodoLectivo: str = Field(..., min_length=2, max_length=30)
    capacidad: int | None = Field(default=None, ge=1, le=500)


class AulaEstadoRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore")
    activa: StrictBool


class AsignacionCreateRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore")

    docenteId: int = Field(..., gt=0)
    aulaId: int = Field(..., gt=0)
    esTitular: StrictBool = Field(default=True)


class AsignacionEstadoRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore")
    activo: StrictBool


class AlumnoCreateRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    nombres: str = Field(..., min_length=2, max_length=100)
    apellidos: str = Field(..., min_length=2, max_length=100)
    fechaNacimiento: str
    avatarCodigo: str | None = Field(default="menta")
    aulaId: int | str | None = Field(default=None)

    @field_validator("fechaNacimiento")
    @classmethod
    def check_birth_date(cls, v: str) -> str:
        if not is_valid_birth_date(v):
            raise ValueError(
                "La fecha de nacimiento debe tener formato YYYY-MM-DD válido y no ser futura."
            )
        return v

    @field_validator("avatarCodigo")
    @classmethod
    def check_avatar(cls, v: str | None) -> str:
        cleaned = (v or "").strip() or "menta"
        if cleaned not in VALID_AVATARS:
            raise ValueError("El avatar seleccionado no es válido.")
        return cleaned


class AlumnoUpdateRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    nombres: str = Field(..., min_length=2, max_length=100)
    apellidos: str = Field(..., min_length=2, max_length=100)
    fechaNacimiento: str
    avatarCodigo: str | None = Field(default="menta")

    @field_validator("fechaNacimiento")
    @classmethod
    def check_birth_date(cls, v: str) -> str:
        if not is_valid_birth_date(v):
            raise ValueError(
                "La fecha de nacimiento debe tener formato YYYY-MM-DD válido y no ser futura."
            )
        return v

    @field_validator("avatarCodigo")
    @classmethod
    def check_avatar(cls, v: str | None) -> str:
        cleaned = (v or "").strip() or "menta"
        if cleaned not in VALID_AVATARS:
            raise ValueError("El avatar seleccionado no es válido.")
        return cleaned


class AlumnoEstadoRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore")
    activo: StrictBool


class AlumnoMatriculaRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore")
    aulaId: int | str | None = Field(default=None)


class PersonalDeceCreateRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    nombres: str = Field(..., min_length=2, max_length=100)
    apellidos: str = Field(..., min_length=2, max_length=100)
    correo: str = Field(..., min_length=3, max_length=150)
    password: str = Field(..., min_length=8, max_length=72)
    cargo: str | None = Field(default="Orientación y Bienestar", min_length=2, max_length=100)

    @field_validator("correo")
    @classmethod
    def check_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not is_valid_email(cleaned):
            raise ValueError("Ingresa un correo electrónico válido (máximo 150 caracteres).")
        return cleaned


class PersonalDeceEstadoRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore")
    activo: StrictBool

