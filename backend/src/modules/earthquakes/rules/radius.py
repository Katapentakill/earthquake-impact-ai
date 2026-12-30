"""Hasta dónde se siente un sismo con fuerza."""

from __future__ import annotations

SMALLEST_KM, LARGEST_KM = 10, 5000


def impact_radius(magnitude: float, depth_km: float) -> float:
    """El radio en kilómetros. Crece con la magnitud y se achica con la profundidad (Wells y Coppersmith, 1994)."""
    radius = 10 ** (0.5 * magnitude - 0.8)
    if depth_km < 70:
        radius *= 1.0 + (70 - depth_km) / 100
    elif depth_km > 300:
        radius *= 0.5 + (700 - depth_km) / 800
    if magnitude >= 8.0:
        radius *= 1.5
    elif magnitude >= 7.0:
        radius *= 1.2
    elif magnitude < 5.0:
        radius *= 0.7
    return round(max(SMALLEST_KM, min(radius, LARGEST_KM)), 2)
