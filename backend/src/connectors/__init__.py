"""Qué herramienta usa cada pieza, según la configuración. Los módulos solo conocen los contratos.

Agregar una herramienta es crear su carpeta y sumarla aquí. Solo se carga la que se usa.
"""

from __future__ import annotations

from src.core.config import AiSettings, AppSettings, ConfigError, DatabaseSettings
from src.core.container import Module, Provide
from src.core.database import DatabaseConnector
from src.modules.impact.contracts import AiModel
from src.modules.live.contracts import LiveChannel


def database_connector(settings: DatabaseSettings) -> DatabaseConnector:
    """La base de datos: `DATABASE_ENGINE`."""
    if settings.engine == "mariadb":
        from src.connectors.mariadb import MariaDbConnector

        return MariaDbConnector()
    from src.connectors.postgres import PostgresConnector

    if settings.auth == "iam":
        from src.connectors.aws import database_token

        return PostgresConnector(database_token)
    return PostgresConnector()


def ai_model(settings: AiSettings) -> AiModel:
    """El modelo de IA. Sin clave, ninguno: el impacto se estima por reglas."""
    token = settings.token.get_secret_value().strip()
    if settings.token_file is not None:
        token = settings.token_file.read_text(encoding="utf-8").strip()
    elif not token and settings.token_parameter:
        from src.connectors.aws import read_parameter

        token = read_parameter(settings.token_parameter)
    if not token:
        from src.connectors.without_ai import WithoutAi

        return WithoutAi()
    if not token.startswith("hf_") or token == "hf_your_token_here":  # noqa: S105  (el texto de ejemplo, no una clave)
        raise ConfigError("HUGGINGFACE_API_TOKEN no parece una clave de Hugging Face. Vacía, se estima por reglas.")
    from src.connectors.huggingface import HuggingFace

    return HuggingFace(token, settings)


def live_channel(settings: AppSettings) -> LiveChannel:
    """Cómo se avisa lo nuevo: `LIVE`."""
    if settings.live == "poll":
        from src.connectors.poll import Poll

        return Poll()
    from src.connectors.websocket import WebSockets

    return WebSockets()


@Module(
    providers=[
        Provide(DatabaseConnector, use_factory=database_connector, inject=(DatabaseSettings,)),
        Provide(AiModel, use_factory=ai_model, inject=(AiSettings,)),
        Provide(LiveChannel, use_factory=live_channel, inject=(AppSettings,)),
    ],
    exports=[DatabaseConnector, AiModel, LiveChannel],
    is_global=True,
)
class ConnectorsModule:
    """Global: los módulos piden el contrato y reciben la herramienta configurada."""
