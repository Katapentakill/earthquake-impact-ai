"""NestFactory: de un módulo raíz a una aplicación FastAPI lista, como `NestFactory.create(AppModule)` en NestJS."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.exc import InterfaceError, OperationalError

from src.core.config import ConfigError, Settings
from src.core.container import Container
from src.core.database import Database
from src.core.http.registry import register_controller
from src.core.logs import configure_logging

log = logging.getLogger("monitor.http")


def read_settings() -> Settings:
    """La configuración del entorno. Si falta algo, el mensaje dice qué, sin repetir ningún valor."""
    try:
        return Settings()
    except ValidationError as error:
        problems = "; ".join(f"{'.'.join(map(str, e['loc'])) or error.title}: {e['msg']}" for e in error.errors())
        raise ConfigError(f"La configuración no está completa. {problems}") from None


class NestFactory:
    """Arma la aplicación: del módulo raíz al contenedor, y a FastAPI con sus rutas."""

    @staticmethod
    def create_container(root: type, *, settings: Settings | None = None, overrides: Mapping[Any, Any] | None = None) -> Container:
        """El contenedor sin servidor web: lo usan los comandos y las pruebas."""
        settings = settings or read_settings()
        configure_logging(settings.app.log_level)
        container = Container(root, overrides={Settings: settings, **(overrides or {})})
        container.init()
        return container

    @staticmethod
    def create(root: type, *, settings: Settings | None = None, overrides: Mapping[Any, Any] | None = None) -> FastAPI:
        """La API completa. Lo que trabaja solo, como la revisión del USGS, parte al encender y no al crearla."""
        settings = settings or read_settings()
        container = NestFactory.create_container(root, settings=settings, overrides=overrides)

        @asynccontextmanager
        async def lifespan(_: FastAPI) -> AsyncIterator[None]:
            container.bootstrap()
            yield
            container.shutdown()

        app = FastAPI(
            title="Seismic Monitoring System",
            description="Global earthquake evaluation and impact assessment system",
            version="2.0.0",
            lifespan=lifespan,
        )
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.app.origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

        # Una base que despierta o que se cayó no es un error del servidor: se dice con su código, y la pantalla lo intenta de nuevo.
        @app.exception_handler(OperationalError)
        @app.exception_handler(InterfaceError)
        async def _database_down(_: Request, error: OperationalError | InterfaceError) -> JSONResponse:
            log.warning("La base no responde: %s", type(error.orig).__name__)
            return JSONResponse(status_code=503, content={"detail": "Database not available"})

        database = container.get(Database)
        for binding in container.controllers:
            app.include_router(register_controller(binding, database))
        for instance in container.instances():
            if callable(mount := getattr(instance, "mount", None)):
                mount(app)
        app.state.container = container
        return app
