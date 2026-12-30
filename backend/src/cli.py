"""Los comandos.

python -m src.cli serve      enciende el servidor; antes deja la base al día
python -m src.cli migrate    deja la base al día
python -m src.cli refresh    busca sismos nuevos y estima su impacto, una vez
"""

from __future__ import annotations

import argparse
import sys

import uvicorn

from src.app_module import AppModule
from src.core.config import ConfigError
from src.core.http import NestFactory
from src.core.http.factory import read_settings
from src.core.logs import configure_logging
from src.migrations import migrate
from src.modules.monitoring import MonitoringService


def main(arguments: list[str] | None = None) -> int:
    """Corre un comando; 0 si terminó bien."""
    parser = argparse.ArgumentParser(prog="python -m src.cli", description="Monitor sísmico")
    parser.add_argument("command", choices=("serve", "migrate", "refresh"))
    command = parser.parse_args(arguments).command
    try:
        settings = read_settings()
    except ConfigError as error:
        print(error, file=sys.stderr)
        return 1
    configure_logging(settings.app.log_level)
    if command == "migrate" or (command == "serve" and settings.app.migrate_on_start):
        migrate(settings.database)
    if command == "serve":
        # Delante siempre hay un repartidor de pedidos (Caddy, Railway o CloudFront): se confía en lo que dice de quien llama.
        uvicorn.run("src.main:app", host="0.0.0.0", port=settings.app.port, proxy_headers=True, forwarded_allow_ips="*", log_config=None)  # noqa: S104
    if command == "refresh":
        container = NestFactory.create_container(AppModule, settings=settings)
        try:
            print(f"{len(container.get(MonitoringService).run())} sismos estimados")
        finally:
            container.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
