"""Contenedor de inyección de dependencias al estilo NestJS (lo reutiliza también el worker).

    @Injectable()
    class UsersService:
        def __init__(self, db: Database): ...

    @Module(imports=[DatabaseModule], providers=[UsersService], exports=[UsersService])
    class UsersModule: ...

Reglas (las mismas de Nest):
  * Un provider se resuelve por el TIPO de cada parámetro del constructor (type hints reales).
  * Un módulo solo ve sus propios providers y lo que los módulos importados EXPORTAN (o lo que exporta un módulo
    global).
  * Todo es singleton. Lo que cambia por request (sesión de BD, usuario) no se inyecta: se obtiene del contexto.
  * `Container.init()` construye TODO al arrancar: si falta un provider, no está exportado o hay un ciclo, la app
    no parte y el mensaje dice qué clase, en qué módulo y por qué.
"""

from __future__ import annotations

import contextlib
import inspect
import typing
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

_NO_VALUE: Any = object()


class ContainerError(Exception):
    """Error de configuración del contenedor (se detecta al arrancar)."""


class ProviderNotFound(ContainerError):
    """Se pidió algo que ningún módulo provee, o que el módulo no exporta."""

    pass


class CircularDependency(ContainerError):
    """Dos proveedores se necesitan entre sí; el mensaje muestra el ciclo."""

    pass


@dataclass(frozen=True)
class Provide:
    """Un provider explícito: por clase, por fábrica (`use_factory`) o por valor.

    El token puede ser una clase abstracta (así se elige el adaptador según la configuración) o un texto.
    """

    token: Any
    use_class: type | None = None
    use_factory: Callable[..., Any] | None = None
    use_value: Any = _NO_VALUE
    inject: tuple[Any, ...] = ()

    def __post_init__(self) -> None:
        used = sum(1 for x in (self.use_class, self.use_factory) if x is not None) + (1 if self.use_value is not _NO_VALUE else 0)
        if used != 1:
            raise ContainerError(f"Provide({_name(self.token)}): indica exactamente uno de use_class, use_factory o use_value")


ProviderDef = type | Provide


@dataclass
class ModuleMeta:
    """Lo que @Module anota sobre una clase: sus imports, controladores, proveedores y exports."""

    imports: tuple[type, ...] = ()
    controllers: tuple[type, ...] = ()
    providers: tuple[ProviderDef, ...] = ()
    exports: tuple[Any, ...] = ()
    is_global: bool = False


def Injectable() -> Callable[[type], type]:
    """Marca una clase como inyectable (documenta la intención; el contenedor resuelve cualquier clase listada)."""

    def decorator(cls: type) -> type:
        cls.__injectable__ = True  # type: ignore[attr-defined]
        return cls

    return decorator


def Module(
    *,
    imports: tuple[type, ...] | list[type] = (),
    controllers: tuple[type, ...] | list[type] = (),
    providers: tuple[ProviderDef, ...] | list[ProviderDef] = (),
    exports: tuple[Any, ...] | list[Any] = (),
    is_global: bool = False,
) -> Callable[[type], type]:
    """Declara un módulo: qué importa, qué controladores y proveedores tiene y qué exporta."""

    def decorator(cls: type) -> type:
        cls.__module_meta__ = ModuleMeta(  # type: ignore[attr-defined]
            tuple(imports), tuple(controllers), tuple(providers), tuple(exports), is_global
        )
        return cls

    return decorator


def _name(token: Any) -> str:
    return getattr(token, "__qualname__", None) or str(token)


@dataclass
class _Node:
    cls: type
    meta: ModuleMeta
    providers: dict[Any, Provide] = field(default_factory=dict)
    imports: list[_Node] = field(default_factory=list)

    @property
    def name(self) -> str:
        return self.cls.__qualname__


@dataclass(frozen=True)
class ControllerBinding:
    """Un controlador ya construido, con su clase y su instancia."""

    module: type
    cls: type
    instance: Any


class Container:
    """Construye los módulos y sus proveedores, resuelve las dependencias por type hints y las entrega."""

    def __init__(self, root: type, overrides: Mapping[Any, Any] | None = None) -> None:
        self._overrides: dict[Any, Any] = dict(overrides or {})
        self._nodes: dict[type, _Node] = {}
        self._cache: dict[tuple[type, Any], Any] = {}
        self._order: list[Any] = []
        self._controllers: list[ControllerBinding] = []
        self._global_: list[_Node] = []
        self._root = self._build_graph(root)

    def _build_graph(self, cls: type) -> _Node:
        if cls in self._nodes:
            return self._nodes[cls]
        meta: ModuleMeta | None = getattr(cls, "__module_meta__", None)
        if meta is None:
            raise ContainerError(f"{_name(cls)} no está decorada con @Module()")
        node = _Node(cls, meta)
        self._nodes[cls] = node
        for definition in meta.providers:
            provide = definition if isinstance(definition, Provide) else Provide(definition, use_class=definition)
            if provide.token in node.providers:
                raise ContainerError(f"{node.name}: el provider {_name(provide.token)} está repetido")
            node.providers[provide.token] = provide
        for imported in meta.imports:
            node.imports.append(self._build_graph(imported))
        if meta.is_global:
            self._global_.append(node)
        return node

    def _exports(self, node: _Node, token: Any, seen: set[type]) -> tuple[Provide, _Node] | None:
        """¿`node` expone `token` hacia afuera? (lo exporta y lo tiene, o lo re-exporta desde un módulo que importa)."""
        if node.cls in seen:
            return None
        seen.add(node.cls)
        for exported in node.meta.exports:
            if exported is token and token in node.providers:
                return node.providers[token], node
            if exported is token:  # re-exporta un token que viene de un módulo importado
                for imported in node.imports:
                    found = self._exports(imported, token, seen)
                    if found:
                        return found
            if isinstance(exported, type) and hasattr(exported, "__module_meta__"):  # re-exporta un módulo entero
                found = self._exports(self._nodes[exported], token, seen)
                if found:
                    return found
        return None

    def _locate(self, token: Any, origin: _Node) -> tuple[Provide, _Node] | None:
        if token in origin.providers:
            return origin.providers[token], origin
        for imported in origin.imports:
            found = self._exports(imported, token, set())
            if found:
                return found
        for global_ in self._global_:
            if global_ is origin:
                continue
            found = self._exports(global_, token, set())
            if found:
                return found
        return None

    def _resolve(self, token: Any, origin: _Node, requested_by: str, string: tuple[tuple[type, Any], ...]) -> Any:
        if token in self._overrides:
            return self._overrides[token]
        located = self._locate(token, origin)
        if located is None:
            raise ProviderNotFound(
                f"{requested_by} (módulo {origin.name}) necesita {_name(token)}, pero ese provider no existe en el módulo "
                f"ni lo exporta ningún módulo importado. Agrégalo a providers/exports o importa el módulo que lo exporta."
            )
        provide, owner = located
        return self._instantiate(provide, owner, string)

    def _instantiate(self, provide: Provide, node: _Node, string: tuple[tuple[type, Any], ...]) -> Any:
        key = (node.cls, provide.token)
        if key in self._cache:
            return self._cache[key]
        if key in string:
            route = " -> ".join(f"{_name(t)}" for _, t in (*string, key))
            raise CircularDependency(f"Dependencia circular: {route}")
        string = (*string, key)

        if provide.use_value is not _NO_VALUE:
            instance = provide.use_value
        elif provide.use_factory is not None:
            arguments = [self._resolve(t, node, f"fábrica de {_name(provide.token)}", string) for t in provide.inject]
            instance = provide.use_factory(*arguments)
        else:
            assert provide.use_class is not None
            instance = self._build_class(provide.use_class, node, string)

        self._cache[key] = instance
        self._order.append(instance)
        return instance

    def _build_class(self, cls: type, node: _Node, string: tuple[tuple[type, Any], ...]) -> Any:
        arguments: dict[str, Any] = {}
        constructor: Any = cls.__init__  # type: ignore[misc]
        if constructor is not object.__init__:
            try:
                hints = typing.get_type_hints(constructor)
            except Exception as error:
                raise ContainerError(f"{_name(cls)}: no se pudieron leer los type hints del constructor ({error})") from error
            for name, parameter in inspect.signature(constructor).parameters.items():
                if name == "self" or parameter.kind in (parameter.VAR_POSITIONAL, parameter.VAR_KEYWORD):
                    continue
                annotation = hints.get(name)
                if annotation is None:
                    if parameter.default is not inspect.Parameter.empty:
                        continue
                    raise ContainerError(f"{_name(cls)}.__init__: el parámetro '{name}' necesita un type hint para inyectarse")
                goal = self._unwrap(annotation)
                try:
                    arguments[name] = self._resolve(goal, node, _name(cls), string)
                except ProviderNotFound:
                    if parameter.default is inspect.Parameter.empty:
                        raise
        return cls(**arguments)

    @staticmethod
    def _unwrap(annotation: Any) -> Any:
        """`X | None` -> X."""
        arguments = typing.get_args(annotation)
        if arguments and type(None) in arguments:
            remaining = [a for a in arguments if a is not type(None)]
            if len(remaining) == 1:
                return remaining[0]
        return annotation

    def init(self) -> None:
        """Construye todos los providers y controladores (falla rápido) y llama a `on_module_init` en orden de creación."""
        for node in self._nodes.values():
            for provide in node.providers.values():
                if provide.token in self._overrides:
                    continue  # reemplazado (tests): no se construye el original
                self._instantiate(provide, node, ())
            for controller in node.meta.controllers:
                key = (node.cls, controller)
                if key not in self._cache:
                    instance = self._build_class(controller, node, ())
                    self._cache[key] = instance
                    self._controllers.append(ControllerBinding(node.cls, controller, instance))
        for instance in list(self._order):
            hook = getattr(instance, "on_module_init", None)
            if callable(hook):
                hook()

    def bootstrap(self) -> None:
        """Llama a `on_application_bootstrap` en orden de creación.

        Es el hermano de `on_module_init` para lo que necesita la base ya lista (el esquema creado): lo corre `startup()`,
        tanto en la API como en el worker, y cada gancho tiene que ser idempotente y seguro con varios procesos a la vez.
        """
        for instance in self.instances():
            hook = getattr(instance, "on_application_bootstrap", None)
            if callable(hook):
                hook()

    def shutdown(self) -> None:
        """Llama a `on_application_shutdown` en orden inverso al de creación."""
        for instance in reversed(self._order):
            hook = getattr(instance, "on_application_shutdown", None)
            if callable(hook):
                with contextlib.suppress(Exception):  # el cierre debe seguir con el resto
                    hook()

    def get(self, token: Any) -> Any:
        """Un provider por token, buscando desde el módulo raíz y, si no, en cualquier módulo (útil en tests y en el
        arranque).
        """
        if token in self._overrides:
            return self._overrides[token]
        located = self._locate(token, self._root)
        if located is None:
            for node in self._nodes.values():
                if token in node.providers:
                    located = (node.providers[token], node)
                    break
        if located is None:
            raise ProviderNotFound(f"No existe el provider {_name(token)}")
        return self._instantiate(located[0], located[1], ())

    def instances(self) -> list[Any]:
        """Todas las instancias creadas (providers y controladores), cada una una sola vez y en orden de creación.

        Sirve para recorrer sus ganchos: si un mismo objeto estuviera registrado bajo dos tokens, correrían dos veces.
        """
        seen: set[int] = set()
        unique: list[Any] = []
        for instance in [*self._order, *(c.instance for c in self._controllers)]:
            if id(instance) not in seen:
                seen.add(id(instance))
                unique.append(instance)
        return unique

    @property
    def controllers(self) -> list[ControllerBinding]:
        """Los controladores construidos, listos para registrar sus rutas."""
        return list(self._controllers)

    @property
    def modules(self) -> list[type]:
        """Los módulos que forman la aplicación."""
        return list(self._nodes)
