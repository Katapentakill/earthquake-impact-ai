"""Por cada método de un controlador arma su ruta de FastAPI, envuelta en una transacción."""

from __future__ import annotations

import functools
import inspect
import typing
from collections.abc import Callable
from contextlib import nullcontext
from typing import Any

from fastapi import APIRouter

from src.common.decorators import ControllerMeta, RouteMeta
from src.core.container import ContainerError, ControllerBinding
from src.core.database import Database


def register_controller(binding: ControllerBinding, database: Database) -> APIRouter:
    """El router de un controlador, con sus rutas fijas antes que las que llevan un parámetro."""
    meta: ControllerMeta | None = getattr(binding.cls, "__controller_meta__", None)
    if meta is None:
        raise ContainerError(f"{binding.cls.__qualname__} está en controllers pero no tiene @Controller()")
    router = APIRouter(prefix=meta.prefix, tags=list(meta.tags))
    routes: list[tuple[RouteMeta, str]] = [
        (value.__route_meta__, name) for name, value in vars(binding.cls).items() if hasattr(value, "__route_meta__")
    ]
    for route, name in sorted(routes, key=lambda pair: _specificity(pair[0].path)):
        router.add_api_route(
            route.path,
            _wrap(getattr(binding.instance, name), route, database),
            methods=[route.method],
            summary=route.summary,
            include_in_schema=route.public,
            name=name,
        )
    return router


def _specificity(path: str) -> tuple[int, ...]:
    return tuple(1 if segment.startswith("{") else 0 for segment in path.strip("/").split("/") if segment)


def _wrap(bound: Callable[..., Any], meta: RouteMeta, database: Database) -> Callable[..., Any]:
    """El método del controlador dentro de su transacción, en el mismo hilo que la usa."""

    @functools.wraps(bound)
    def endpoint(*args: Any, **kwargs: Any) -> Any:
        with database.unit_of_work() if meta.transactional else nullcontext():
            return bound(*args, **kwargs)

    # Las anotaciones ya evaluadas: así `from __future__ import annotations` no confunde a FastAPI.
    signature, hints = inspect.signature(bound), typing.get_type_hints(bound, include_extras=True)
    parameters = [p.replace(annotation=hints.get(p.name, p.annotation)) for p in signature.parameters.values()]
    endpoint.__signature__ = signature.replace(  # type: ignore[attr-defined]
        parameters=parameters, return_annotation=hints.get("return", signature.return_annotation)
    )
    return endpoint
