"""Lectura y saneamiento de lo que contesta el modelo de IA. Las claves en español son las que se le piden en `prompt.py`."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from .shapes import LEVELS, Estimate

log = logging.getLogger("monitor.ai")

REQUIRED = ("pais", "ciudades_afectadas", "muertes_estimadas", "heridos_estimados", "perdidas_monetarias_usd", "nivel_destruccion")
DEFAULT_SOURCES = ["Análisis por IA"]
DEFAULT_FACTORS = ["Análisis sísmico estándar"]
CORRECTION_MARK = "Corrección por magnitud"


def read_answer(text: str) -> list[Estimate]:
    """El texto del modelo convertido en estimaciones. Vacía si ninguna sirve."""
    found = extract_list(text)
    estimates = [estimate for item in found or [] if (estimate := read_estimate(item))]
    log.info("Sirven %s de %s impactos de la IA", len(estimates), len(found or []))
    return estimates


def extract_list(text: str) -> list[Any] | None:
    """Saca la lista JSON de la respuesta, aunque venga entre comillas de Markdown o con texto alrededor.

    Repara un error frecuente de los modelos chicos: la coma sobrante antes de un cierre (`[1, 2,]`).
    """
    start, end = text.find("["), text.rfind("]") + 1
    if start == -1 or end == 0:
        return None
    candidate = text[start:end]
    for attempt in (candidate, re.sub(r",\s*([\]}])", r"\1", candidate)):
        try:
            found = json.loads(attempt)
        except json.JSONDecodeError:
            continue
        return found if isinstance(found, list) else None
    log.warning("La IA devolvió un JSON que no se puede leer")
    return None


def read_estimate(item: Any) -> Estimate | None:
    """Una estimación con sus tipos corregidos, o `None` si le falta un dato o una cifra no es un número."""
    if not isinstance(item, dict) or any(key not in item for key in REQUIRED):
        return None
    deaths, injuries, losses = (_whole(item[key]) for key in REQUIRED[2:5])
    if deaths is None or injuries is None or losses is None or min(deaths, injuries, losses) < 0:
        log.warning("La IA devolvió una cifra que no es un número")
        return None
    level = str(item["nivel_destruccion"]).upper()
    return Estimate(
        country=str(item["pais"]),
        cities=_texts(item["ciudades_afectadas"], []),
        deaths=deaths,
        injuries=injuries,
        losses_usd=losses,
        level=level if level in LEVELS else "BAJO",
        sources=_texts(item.get("fuentes_inferidas"), DEFAULT_SOURCES),
        reasoning=item.get("razonamiento"),
        factors=_texts(item.get("factores_considerados"), DEFAULT_FACTORS),
        building_code=item.get("codigo_construccion"),
        preparedness=item.get("nivel_preparacion_sismica") or "Media",
        population_density=item.get("densidad_poblacional") or "Media",
    )


def fill_zeros(estimates: list[Estimate], magnitude: float, depth_km: float) -> list[Estimate]:
    """Reemplaza por un mínimo calculado lo que la IA dejó todo en cero, si el sismo no lo justifica.

    No lo justifica una magnitud de 6 o más, ni un nivel de destrucción que no sea BAJO. Las cifras que la IA sí dio no se tocan.
    """
    for estimate in estimates:
        empty = not (estimate.deaths or estimate.injuries or estimate.losses_usd)
        if not empty or (magnitude < 6.0 and estimate.level == "BAJO"):
            continue
        deaths, injuries, losses = _minimum(magnitude)
        # Un sismo profundo daña menos la superficie; uno superficial, más.
        depth = 0.5 if depth_km > 100 else 0.7 if depth_km > 70 else 1.3 if depth_km < 30 else 1.0
        prepared = {"Alta": 0.6, "Baja": 1.5}.get(estimate.preparedness, 1.0)
        density = {"Alta": 1.5, "Baja": 0.5}.get(estimate.population_density, 1.0)
        estimate.deaths = int(deaths * depth * prepared * density)
        estimate.injuries = int(injuries * depth * prepared * density)
        estimate.losses_usd = int(losses * depth * density)
        note = (
            f"Corrección automática: la IA devolvió ceros, así que las cifras se ajustaron por profundidad ({depth_km} km, factor {depth}), "
            f"preparación sísmica ({estimate.preparedness}, factor {prepared}) y densidad de población ({estimate.population_density}, factor {density})."
        )
        estimate.reasoning = f"{estimate.reasoning} {note}" if estimate.reasoning else note
        if CORRECTION_MARK not in estimate.sources:
            estimate.sources = [*estimate.sources, CORRECTION_MARK]
    return estimates


def _minimum(magnitude: float) -> tuple[int, int, int]:
    """Muertes, heridos y pérdidas en dólares que se esperan como mínimo de una magnitud."""
    if magnitude >= 7.0:
        deaths = int(500 * (magnitude - 6))
        return deaths, deaths * 4, int(1e9 * magnitude)
    if magnitude >= 6.0:
        deaths = int(100 * (magnitude - 5))
        return deaths, deaths * 3, int(1e8 * magnitude)
    if magnitude >= 5.0:
        return 0 if magnitude < 5.5 else int(10 * (magnitude - 5)), int(50 * magnitude), int(1e7 * magnitude)
    return 0, int(10 * magnitude), int(1e6 * magnitude)


def _whole(value: Any) -> int | None:
    """Un entero, aunque el modelo lo escriba como texto («1,200», «$15 000») o con decimales."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return int(value)
    if isinstance(value, str):
        try:
            return int(float(re.sub(r"[^\d.\-]", "", value.replace(",", ""))))
        except ValueError:
            return None
    return None


def _texts(value: Any, default: list[str]) -> list[str]:
    if value is None:
        return list(default)
    return [str(item) for item in value] if isinstance(value, list) else [str(value)]
