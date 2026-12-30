"""Lo que se le pide al modelo de IA. Está en inglés porque los modelos lo siguen mejor; sus textos vuelven en español."""

from __future__ import annotations

from .shapes import QuakeFacts


def system_message() -> str:
    """Quién es el modelo y cómo debe contestar."""
    return """You are an expert seismologist and disaster impact assessment specialist with deep knowledge of:
- Global seismic codes and building standards
- Historical earthquake impacts worldwide
- Population density and urban planning
- Infrastructure quality by country/region

Your task is to analyze earthquake data with REAL-WORLD context and provide detailed, realistic impact assessments with EXPLICIT REASONING.

You must respond ONLY with a valid JSON array. The JSON keys stay as specified, but every free-text value
(razonamiento, factores_considerados, codigo_construccion, fuentes_inferidas) must be written in SPANISH, because the
interface that shows it is in Spanish."""


def user_message(facts: QuakeFacts) -> str:
    """El sismo y las instrucciones, sin datos escritos a mano de ningún país."""
    return f"""## EARTHQUAKE TO ANALYZE:

**Location**: {facts.place or "Unknown"}
**Coordinates**: Latitude {facts.latitude}, Longitude {facts.longitude}
**Magnitude**: {facts.magnitude}
**Depth**: {facts.depth_km} km
**Impact Radius**: {facts.radius_km} km

## YOUR TASK (use YOUR knowledge of global seismology):
1. Identify ALL countries and major cities within {facts.radius_km}km radius
2. For EACH affected country, provide:
   - Realistic casualty estimates (deaths, injuries)
   - Economic damage estimates (USD)
   - Destruction level assessment
   - **DETAILED REASONING** explaining your estimates

## MAGNITUDE REFERENCE (use as baseline, then adjust):
- **Mag 4.0-4.9**: Minor damage, 0 deaths, 10-100 injuries, $1-5M damages → "BAJO"
- **Mag 5.0-5.9**: Light damage, 0-50 deaths, 100-500 injuries, $10-50M → "BAJO" or "MODERADO"
- **Mag 6.0-6.9**: Moderate damage, 50-500 deaths, 500-3000 injuries, $100-500M → "MODERADO"
- **Mag 7.0-7.9**: Severe damage, 500-5000 deaths, 3000-20000 injuries, $1-10B → "ALTO"
- **Mag 8.0+**: Catastrophic, 5000+ deaths, 20000+ injuries, $10B+ → "CATASTROFICO"

## ADJUSTMENT FACTORS (apply to baseline):
**Depth Impact**:
- Shallow (<30km): +30% casualties (energy concentrates at surface)
- Medium (30-70km): baseline
- Deep (>70km): -30 to -50% casualties (energy dissipates)

**Population Density**:
- Rural/Low: -50% casualties
- Medium: baseline
- High/Urban: +50% casualties

**Building Codes & Preparedness** (use YOUR knowledge of each country):
- Alta (e.g., Japan, Chile, NZ, USA-CA): -60 to -70% casualties
- Media (e.g., Philippines, Mexico, Turkey): -20 to -40% casualties
- Baja (e.g., Nepal, Haiti, poor rural areas): +40 to +50% casualties

**Time of Day** (assume worst case if unknown):
- Business hours in urban area: +20% casualties

## RESPONSE FORMAT (MANDATORY JSON structure):
Respond with a JSON array. For EACH affected country, include ALL fields below:

```json
[
  {{
    "pais": "Country name",
    "ciudades_afectadas": ["City1", "City2"],
    "muertes_estimadas": <number based on YOUR analysis>,
    "heridos_estimados": <number based on YOUR analysis>,
    "perdidas_monetarias_usd": <number in USD>,
    "nivel_destruccion": "<BAJO|MODERADO|ALTO|CATASTROFICO>",
    "codigo_construccion": "<Description of building code level for this country>",
    "razonamiento": "IN SPANISH. CRITICAL: Start with 'Magnitud {facts.magnitude} a {facts.depth_km} km de profundidad.' Then explain YOUR calculation step by step using the ACTUAL earthquake parameters provided above. Show depth adjustment, preparedness adjustment, density adjustment with actual numbers and calculations.",
    "factores_considerados": [
      "Magnitud <ACTUAL VALUE> - <your assessment, in Spanish>",
      "Profundidad <ACTUAL VALUE> km - <your assessment, in Spanish>",
      "<other factors YOU identify, in Spanish>"
    ],
    "fuentes_inferidas": ["<data sources YOU used, in Spanish>"],
    "nivel_preparacion_sismica": "<Alta|Media|Baja>",
    "densidad_poblacional": "<Alta|Media|Baja>"
  }}
]
```

## CRITICAL RULES:
1. **USE THE ACTUAL EARTHQUAKE DATA PROVIDED ABOVE** - Magnitude {facts.magnitude}, Depth {facts.depth_km}km, Location {facts.place}
2. **NEVER copy example values** - Calculate based on the ACTUAL parameters
3. **NEVER put 0 for all estimates if mag ≥ 6.0**
4. **ALWAYS provide detailed reasoning** - show your calculation steps using the ACTUAL magnitude and depth
5. **Use YOUR knowledge** of that country's infrastructure, historical earthquakes, and preparedness
6. **Reference historical earthquakes** in that region when applicable (e.g., "Similar to X earthquake in Y year")
7. **Be specific in factores_considerados** - list exact factors with ACTUAL values (e.g., "Magnitud {facts.magnitude}")
8. **nivel_destruccion** must be: "BAJO", "MODERADO", "ALTO", or "CATASTROFICO" (all caps)
9. **codigo_construccion**: Describe the building code level for that specific country
10. Respond ONLY with the JSON array, no markdown, no extra text
11. Write razonamiento, factores_considerados, codigo_construccion and fuentes_inferidas in SPANISH (numbers are plain digits, with no thousands separators)
12. Inside any text value NEVER use double quotes: use single quotes or «guillemets» instead, so the JSON stays valid

Analyze now:"""
