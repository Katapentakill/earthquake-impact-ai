"""La configuración: un objeto por área, leído de variables de entorno al arrancar.

Lo que cambia de un lugar a otro (Docker, Railway o AWS) está aquí y en ninguna otra parte. Las claves también se pueden leer de un archivo,
agregando `_FILE` al nombre, como los secretos de Docker.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ConfigError(Exception):
    """Falta algo para partir. El mensaje dice qué."""


class AppSettings(BaseSettings):
    """El servidor web."""

    model_config = SettingsConfigDict(extra="ignore")

    port: int = 8000
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:3000"
    # `ws` avisa por WebSocket. `poll` es para donde no se puede mantener una conexión: la pantalla pregunta cada pocos segundos.
    live: Literal["ws", "poll"] = "ws"
    migrate_on_start: bool = True
    # Solo en AWS, cuando el servidor duerme: recibe ahí las tareas programadas. Desde internet no se puede llamar.
    tasks_endpoint: bool = False

    @property
    def origins(self) -> list[str]:
        """Desde qué páginas se puede llamar a la API."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


class DatabaseSettings(BaseSettings):
    """La base de datos (`DATABASE_*`)."""

    model_config = SettingsConfigDict(env_prefix="DATABASE_", extra="ignore")

    engine: Literal["postgres", "mariadb"] = "postgres"
    # Una dirección completa, como la que entrega Supabase, o cada parte por separado.
    url: SecretStr | None = None
    host: str = ""
    port: int | None = None
    name: str = "monitor"
    user: str = "monitor"
    password: SecretStr | None = None
    password_file: Path | None = None
    # `iam` entra a AWS con un permiso de 15 minutos en vez de una clave.
    auth: Literal["password", "iam"] = "password"
    # `none` cierra la conexión después de cada pedido: una base que duerme no lo hace mientras quede una abierta.
    pool: Literal["keep", "none"] = "keep"
    ssl: Literal["off", "require", "verify"] = "off"
    echo: bool = False

    @model_validator(mode="after")
    def _complete(self) -> Self:
        if self.url is None and not self.host:
            raise ValueError("falta DATABASE_HOST o DATABASE_URL")
        return self

    def secret(self) -> str | None:
        """La clave, venga del entorno o de un archivo."""
        if self.password_file is not None:
            return self.password_file.read_text(encoding="utf-8").strip()
        return self.password.get_secret_value() if self.password else None


class SourceSettings(BaseSettings):
    """De dónde salen los sismos."""

    model_config = SettingsConfigDict(extra="ignore")

    usgs_api_url: str = "https://earthquake.usgs.gov/fdsnws/event/1/query"
    min_magnitude: float = Field(4.5, alias="MIN_MAGNITUDE_THRESHOLD")
    timeout_s: float = Field(30, alias="USGS_TIMEOUT_SECONDS")


class RefreshSettings(BaseSettings):
    """Cuándo se buscan sismos nuevos."""

    model_config = SettingsConfigDict(extra="ignore")

    # `loop`: el servidor revisa solo, cada cierto rato. `visit`: revisa cuando alguien abre la página, para un servidor que duerme.
    mode: Literal["loop", "visit"] = Field("loop", alias="REFRESH")
    interval_s: int = Field(180, alias="POLLING_INTERVAL_SECONDS", ge=10)


class AiSettings(BaseSettings):
    """El modelo de IA, opcional: sin clave, el impacto se estima por reglas."""

    model_config = SettingsConfigDict(extra="ignore")

    token: SecretStr = Field(SecretStr(""), alias="HUGGINGFACE_API_TOKEN")
    token_file: Path | None = Field(None, alias="HUGGINGFACE_API_TOKEN_FILE")
    # Dónde está la clave en Parameter Store, cuando el servidor duerme en AWS.
    token_parameter: str = Field("", alias="HUGGINGFACE_API_TOKEN_PARAMETER")
    # El modelo debe estar servido por un proveedor de Inference Providers: https://router.huggingface.co/v1/models
    model: str = Field("meta-llama/Llama-3.3-70B-Instruct", alias="HUGGINGFACE_MODEL")
    timeout_s: float = Field(120, alias="AI_TIMEOUT_SECONDS")
    # Cuántas estimaciones por día puede pedir. Pasado el tope, se usan las reglas.
    daily_limit: int = Field(200, alias="AI_DAILY_LIMIT", ge=0)


class Settings:
    """Toda la configuración: un objeto por área."""

    def __init__(
        self,
        app: AppSettings | None = None,
        database: DatabaseSettings | None = None,
        source: SourceSettings | None = None,
        refresh: RefreshSettings | None = None,
        ai: AiSettings | None = None,
    ) -> None:
        self.app = app or AppSettings()
        self.database = database or DatabaseSettings()
        self.source = source or SourceSettings()
        self.refresh = refresh or RefreshSettings()
        self.ai = ai or AiSettings()
