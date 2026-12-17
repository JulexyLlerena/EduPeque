from typing import Literal

from pydantic import ConfigDict, Field, StrictBool, field_validator

from app.core.utils import (
    is_valid_aula_code,
    is_valid_birth_date,
    is_valid_ec_cedula,
    is_valid_email,
    is_valid_phone,
)
from app.schemas.common import StrictSchema

VALID_AVATARS = {"menta", "violeta", "sol", "coral", "melocoton", "lila", "cielo"}
EstadoConductaActual = Literal[
    "DESTACADO",
    "ADECUADO",
    "EN_OBSERVACION",
    "REQUIERE_APOYO",
]


class ConductaCreateRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    alumnoId: int = Field(..., gt=0)
    aulaId: int | None = Field(default=None, gt=0)
    categoriaId: int = Field(..., gt=0)
    puntaje: int = Field(..., ge=1, le=5)
    observacion: str = Field(..., min_length=5, max_length=500)
    requiereSeguimientoDece: StrictBool = Field(default=False)
    idempotencyKey: str | None = Field(default=None, max_length=64)


class ConductaIntegralItem(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    categoriaId: int = Field(..., gt=0)
    puntaje: int = Field(..., ge=1, le=5)
    observacion: str = Field(..., min_length=5, max_length=500)
    requiereSeguimientoDece: StrictBool = Field(default=False)


class ConductaIntegralRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    alumnoId: int = Field(..., gt=0)
    aulaId: int | None = Field(default=None, gt=0)
    evaluaciones: list[ConductaIntegralItem] = Field(..., min_length=1, max_length=3)
    idempotencyKey: str | None = Field(default=None, max_length=64)

    @field_validator("evaluaciones")
    @classmethod
    def check_unique_categories(cls, items: list[ConductaIntegralItem]) -> list[ConductaIntegralItem]:
        seen: set[int] = set()
        for item in items:
            if item.categoriaId in seen:
                raise ValueError("No se puede repetir la misma categoría en una evaluación integral.")
            seen.add(item.categoriaId)
        return items


class EstadoConductaUpdateRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    aulaId: int | None = Field(default=None, gt=0)
    estadoConducta: EstadoConductaActual | None = Field(default=None)
    tipoAccion: Literal["ACTUALIZADO", "MANTENIDO"] = Field(default="ACTUALIZADO")
    motivo: str | None = Field(default=None, max_length=255)


class CodigoGenerarRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    alumnoId: int = Field(..., gt=0)
    diasVigencia: int = Field(default=7, ge=1, le=90)


class DocenteCreateRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    nombres: str = Field(..., min_length=2, max_length=100)
    apellidos: str = Field(..., min_length=2, max_length=100)
    cedula: str | None = Field(default=None, max_length=15)
    correo: str = Field(..., min_length=3, max_length=150)
    password: str = Field(..., min_length=8, max_length=72)
    especialidad: str | None = Field(default="", max_length=100)
    telefonoContacto: str | None = Field(default="", max_length=20)
    esAdministrador: StrictBool = Field(default=False)

    @field_validator("cedula")
    @classmethod
    def check_cedula(cls, v: str | None) -> str | None:
        cleaned = (v or "").strip()
        if not cleaned:
            return None
        if not is_valid_ec_cedula(cleaned):
            raise ValueError("La cédula debe tener 10 dígitos ecuatorianos válidos.")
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


class DocenteUpdateRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    nombres: str = Field(..., min_length=2, max_length=100)
    apellidos: str = Field(..., min_length=2, max_length=100)
    cedula: str | None = Field(default=None, max_length=15)
    especialidad: str | None = Field(default="", max_length=100)
    telefonoContacto: str | None = Field(default="", max_length=20)

    @field_validator("cedula")
    @classmethod
    def check_cedula(cls, v: str | None) -> str | None:
        cleaned = (v or "").strip()
        if not cleaned:
            return None
        if not is_valid_ec_cedula(cleaned):
            raise ValueError("La cédula debe tener 10 dígitos ecuatorianos válidos.")
        return cleaned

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

    nombre: str = Field(..., min_length=1, max_length=10)
    nivel: str = Field(..., min_length=2, max_length=50)
    curso: str | None = Field(default=None, max_length=60)
    paralelo: str | None = Field(default=None, max_length=10)
    periodoLectivo: str = Field(..., min_length=2, max_length=30)
    capacidad: int | None = Field(default=None, ge=1, le=500)

    @field_validator("nombre")
    @classmethod
    def check_numeric_aula_code(cls, v: str) -> str:
        cleaned = v.strip()
        if not is_valid_aula_code(cleaned):
            raise ValueError(
                "El código de aula debe ser numérico (por ejemplo 305, 201, 402 o 103), "
                "sin nombres decorativos."
            )
        return cleaned

    @field_validator("curso")
    @classmethod
    def check_curso(cls, v: str | None) -> str | None:
        cleaned = (v or "").strip()
        if not cleaned:
            return None
        if len(cleaned) < 2:
            raise ValueError("El curso o grado debe tener al menos 2 caracteres.")
        return cleaned

    @field_validator("paralelo")
    @classmethod
    def check_paralelo(cls, v: str | None) -> str | None:
        cleaned = (v or "").strip().upper()
        return cleaned or None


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
    cedula: str | None = Field(default=None, max_length=15)
    genero: str | None = Field(default=None, max_length=20)
    ciudad: str | None = Field(default=None, max_length=80)
    fechaNacimiento: str
    avatarCodigo: str | None = Field(default="menta")
    aulaId: int | str | None = Field(default=None)

    @field_validator("cedula")
    @classmethod
    def check_cedula(cls, v: str | None) -> str | None:
        cleaned = (v or "").strip()
        if not cleaned:
            return None
        if not is_valid_ec_cedula(cleaned):
            raise ValueError("La cédula del alumno debe tener 10 dígitos ecuatorianos válidos.")
        return cleaned

    @field_validator("genero")
    @classmethod
    def check_genero(cls, v: str | None) -> str | None:
        cleaned = (v or "").strip()
        return cleaned or None

    @field_validator("ciudad")
    @classmethod
    def check_ciudad(cls, v: str | None) -> str | None:
        cleaned = (v or "").strip()
        return cleaned or None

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
    cedula: str | None = Field(default=None, max_length=15)
    genero: str | None = Field(default=None, max_length=20)
    ciudad: str | None = Field(default=None, max_length=80)
    fechaNacimiento: str
    avatarCodigo: str | None = Field(default="menta")

    @field_validator("cedula")
    @classmethod
    def check_cedula(cls, v: str | None) -> str | None:
        cleaned = (v or "").strip()
        if not cleaned:
            return None
        if not is_valid_ec_cedula(cleaned):
            raise ValueError("La cédula del alumno debe tener 10 dígitos ecuatorianos válidos.")
        return cleaned

    @field_validator("genero")
    @classmethod
    def check_genero(cls, v: str | None) -> str | None:
        cleaned = (v or "").strip()
        return cleaned or None

    @field_validator("ciudad")
    @classmethod
    def check_ciudad(cls, v: str | None) -> str | None:
        cleaned = (v or "").strip()
        return cleaned or None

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
    cedula: str | None = Field(default=None, max_length=15)
    correo: str = Field(..., min_length=3, max_length=150)
    password: str = Field(..., min_length=8, max_length=72)
    cargo: str | None = Field(default="Orientación y Bienestar", min_length=2, max_length=100)
    telefonoContacto: str | None = Field(default="", max_length=20)

    @field_validator("cedula")
    @classmethod
    def check_cedula(cls, v: str | None) -> str | None:
        cleaned = (v or "").strip()
        if not cleaned:
            return None
        if not is_valid_ec_cedula(cleaned):
            raise ValueError("La cédula debe tener 10 dígitos ecuatorianos válidos.")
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


class PersonalDeceEstadoRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore")
    activo: StrictBool

