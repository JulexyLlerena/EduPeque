from pydantic import ConfigDict, Field, field_validator

from app.schemas.common import StrictSchema

ESTADOS_SEGUIMIENTO = {"PENDIENTE_REVISION", "EN_ACOMPANAMIENTO", "CERRADO"}


class DeceEstadoUpdateRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    estado: str

    @field_validator("estado")
    @classmethod
    def check_estado(cls, v: str) -> str:
        cleaned = v.strip().upper()
        if cleaned not in ESTADOS_SEGUIMIENTO:
            raise ValueError(
                "El estado debe ser PENDIENTE_REVISION, EN_ACOMPANAMIENTO o CERRADO."
            )
        return cleaned


class DeceObservacionCreateRequest(StrictSchema):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    notaInterna: str = Field(..., min_length=5, max_length=2000)
    proximoPaso: str | None = Field(default=None, max_length=300)

    @field_validator("proximoPaso")
    @classmethod
    def normalize_proximo_paso(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None
