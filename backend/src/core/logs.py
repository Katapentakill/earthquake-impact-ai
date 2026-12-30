"""El formato de los registros: una línea por suceso, a la salida del programa. Docker, Railway y AWS los recogen de ahí."""

from __future__ import annotations

import logging


def configure_logging(level: str) -> None:
    """Configura el registro raíz una sola vez."""
    logging.basicConfig(level=level.upper(), format="%(asctime)s %(levelname)s %(name)s %(message)s", force=True)
    for noisy in ("httpx", "httpcore", "botocore", "alembic.runtime.plugins"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
