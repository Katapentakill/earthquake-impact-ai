"""Estimación de impacto por reglas, para cuando el modelo de IA no está disponible.

La regla es simple a propósito: parte de la magnitud y la atenúa según la profundidad, porque un sismo profundo libera su energía lejos de la
superficie y casi no se siente en ella.
"""

from __future__ import annotations

from .shapes import LEVELS, Estimate

# Marca una estimación por reglas. También la reconoce el resumen de impactos.
SOURCE_MARK = "Estimación por reglas (respaldo) - modelo de IA no disponible"

SHALLOW_UP_TO_KM = 70
INTERMEDIATE_UP_TO_KM = 300
REACHES_THE_SURFACE = {"superficial": 1.0, "intermedia": 0.4, "profunda": 0.02}


def depth_class(depth_km: float) -> str:
    """Superficial (menos de 70 km), intermedia (70 a 300 km) o profunda (más de 300 km)."""
    if depth_km < SHALLOW_UP_TO_KM:
        return "superficial"
    return "intermedia" if depth_km <= INTERMEDIATE_UP_TO_KM else "profunda"


def depth_factor(depth_km: float) -> float:
    """Cuánto del efecto llega a la superficie: 1 si es superficial, y menos mientras más profundo."""
    return REACHES_THE_SURFACE[depth_class(depth_km)]


def estimate_by_rules(magnitude: float, depth_km: float) -> list[Estimate]:
    """Una sola estimación, sin país: las reglas no saben dónde ocurrió."""
    if magnitude >= 7.0:
        level, deaths = 2, 1000 * (magnitude - 6)
        injuries, losses = deaths * 5, 1e9 * magnitude
    elif magnitude >= 6.0:
        level, deaths = 1, 100 * (magnitude - 5)
        injuries, losses = deaths * 3, 1e8 * magnitude
    else:
        level, deaths = 0, 0.0
        injuries, losses = 10 * magnitude, 1e6 * magnitude

    factor, kind = depth_factor(depth_km), depth_class(depth_km)
    if factor < 0.5:
        level = max(0, level - 1)  # uno que no es superficial baja un nivel
    return [
        Estimate(
            country="Región sin identificar",
            cities=[],
            deaths=int(deaths * factor),
            injuries=int(injuries * factor),
            losses_usd=int(losses * factor),
            level=LEVELS[level],
            reasoning=(
                f"Estimación por reglas con magnitud {_written(magnitude, 1)} y {_written(depth_km, 0)} km de profundidad ({kind}). "
                f"La profundidad atenúa el efecto en superficie (x{_written(factor, 2)}). No hay modelo de IA disponible, "
                "así que no se conoce el país ni su contexto."
            ),
            factors=[
                f"Magnitud {_written(magnitude, 1)}",
                f"Profundidad {_written(depth_km, 0)} km ({kind})",
                f"Atenuación por profundidad x{_written(factor, 2)}",
                "Cálculo por reglas",
            ],
            sources=[SOURCE_MARK],
        )
    ]


def _written(value: float, decimals: int) -> str:
    """Un número con coma decimal, como se lee en español: 5,4 · 117 · 0,4."""
    text = f"{value:.{decimals}f}"
    return text.rstrip("0").rstrip(".").replace(".", ",") if decimals else text
