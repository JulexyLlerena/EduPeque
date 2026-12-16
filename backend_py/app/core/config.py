from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]
ENV_FILE_PATH = ROOT_DIR / ".env"
FRONTEND_DIR = ROOT_DIR / "frontend"


class Settings(BaseSettings):
    """Configuración centralizada cargada desde el archivo .env en la raíz del proyecto."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE_PATH,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    port: int = Field(default=3000, alias="PORT")
    node_env: str = Field(default="development", alias="NODE_ENV")

    db_host: str = Field(default="localhost", alias="DB_HOST")
    db_port: int = Field(default=5432, alias="DB_PORT")
    db_user: str = Field(default="", alias="DB_USER")
    db_password: SecretStr = Field(default=SecretStr(""), alias="DB_PASSWORD")
    db_name: str = Field(default="edupeque", alias="DB_NAME")

    session_secret: SecretStr = Field(default=SecretStr(""), alias="SESSION_SECRET")
    session_max_age_ms: int = Field(default=28_800_000, alias="SESSION_MAX_AGE_MS")

    client_origin: str = Field(default="http://localhost:3000", alias="CLIENT_ORIGIN")

    @property
    def is_production(self) -> bool:
        return self.node_env.lower() == "production"

    @property
    def allowed_origins(self) -> list[str]:
        base = [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "https://julexyllerena.github.io",
        ]
        extra = [item.strip() for item in self.client_origin.split(",") if item.strip()]
        seen: set[str] = set()
        result: list[str] = []
        for origin in [*base, *extra]:
            if origin not in seen:
                seen.add(origin)
                result.append(origin)
        return result

    @property
    def session_ttl_seconds(self) -> int:
        return max(60, self.session_max_age_ms // 1000)

    def validate_startup(self) -> None:
        missing: list[str] = []
        if not self.db_user:
            missing.append("DB_USER")
        if not self.db_password.get_secret_value():
            missing.append("DB_PASSWORD")
        if len(self.session_secret.get_secret_value()) < 16:
            missing.append("SESSION_SECRET (mínimo 16 caracteres)")
        if self.db_port <= 0:
            missing.append("DB_PORT válido")
        if missing:
            raise RuntimeError(
                f"Variables de entorno faltantes o inválidas en .env: {', '.join(missing)}"
            )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
