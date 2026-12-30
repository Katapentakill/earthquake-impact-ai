"""El resumen de los impactos de un sismo, para la lista."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Protocol

from .shapes import LEVELS

# La marca en inglés quedó en estimaciones antiguas.
RULE_MARKS = ("fallback", "respaldo")


class ImpactLike(Protocol):
    """Lo que hace falta de un impacto para resumirlo."""

    level: Any
    deaths: Any
    injuries: Any
    losses_usd: Any
    sources: Any


def summarize(impacts: Sequence[ImpactLike]) -> dict[str, Any]:
    """El nivel más alto, las sumas, y si la estimación salió de reglas o de la IA."""
    if not impacts:
        return dict.fromkeys(("nivel_destruccion", "muertes_estimadas", "heridos_estimados", "perdidas_monetarias_usd", "estimacion"))
    highest = max(LEVELS.index(level) if (level := str(i.level or "").upper()) in LEVELS else 0 for i in impacts)
    return {
        "nivel_destruccion": LEVELS[highest],
        "muertes_estimadas": sum(int(i.deaths or 0) for i in impacts),
        "heridos_estimados": sum(int(i.injuries or 0) for i in impacts),
        "perdidas_monetarias_usd": sum(int(i.losses_usd or 0) for i in impacts),
        "estimacion": "reglas" if all(_by_rules(i) for i in impacts) else "ia",
    }


def _by_rules(impact: ImpactLike) -> bool:
    return any(mark in str(source).lower() for source in impact.sources or [] for mark in RULE_MARKS)
