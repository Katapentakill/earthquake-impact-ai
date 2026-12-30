"""Decoradores al estilo de NestJS. Solo guardan metadatos; el trabajo lo hace `NestFactory` al registrar las rutas.

@Controller("/api/events", tags=["events"])
class EarthquakesController:
    def __init__(self, catalog: EarthquakeCatalog): ...

    @Get("/{event_id}")
    def detail(self, event_id: str): ...
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from src.core.container import Injectable

type Route = Callable[..., Any]


@dataclass
class RouteMeta:
    """Lo que los decoradores anotan sobre una ruta."""

    method: str = ""
    path: str = ""
    summary: str | None = None
    public: bool = True
    transactional: bool = True


@dataclass(frozen=True)
class ControllerMeta:
    """Lo que `@Controller` anota sobre una clase."""

    prefix: str
    tags: list[str]


def meta_of(function: Route) -> RouteMeta:
    """Los metadatos de una ruta, creándolos si todavía no hay: así los decoradores se apilan en cualquier orden."""
    meta: RouteMeta | None = getattr(function, "__route_meta__", None)
    if meta is None:
        meta = RouteMeta()
        function.__route_meta__ = meta  # type: ignore[attr-defined]
    return meta


def Controller(prefix: str = "", *, tags: list[str] | None = None) -> Callable[[type], type]:
    """Marca una clase como controlador."""

    def decorator(cls: type) -> type:
        cls.__controller_meta__ = ControllerMeta(prefix, tags or [])  # type: ignore[attr-defined]
        return Injectable()(cls)

    return decorator


def _verb(method: str, path: str, summary: str | None, public: bool) -> Callable[[Route], Route]:
    def decorator(function: Route) -> Route:
        meta = meta_of(function)
        meta.method, meta.path, meta.summary, meta.public = method, path, summary, public
        return function

    return decorator


def Get(path: str = "", *, summary: str | None = None) -> Callable[[Route], Route]:
    """Declara una ruta GET."""
    return _verb("GET", path, summary, public=True)


def Post(path: str = "", *, summary: str | None = None, public: bool = True) -> Callable[[Route], Route]:
    """Declara una ruta POST. Con `public=False` no aparece en la documentación."""
    return _verb("POST", path, summary, public)


def WithoutTransaction() -> Callable[[Route], Route]:
    """No abre una transacción: para lo que no usa la base, o la abre por partes."""

    def decorator(function: Route) -> Route:
        meta_of(function).transactional = False
        return function

    return decorator
