"""La API: `uvicorn src.main:app`, o `python -m src.cli serve`, que además prepara la base."""

from __future__ import annotations

from src.app_module import AppModule
from src.core.http import NestFactory

app = NestFactory.create(AppModule)
