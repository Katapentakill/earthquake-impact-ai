"""La lectura de la respuesta de la IA tolera lo que los modelos devuelven de verdad."""

import json

from src.modules.impact.rules import fill_zeros, read_answer
from src.modules.impact.rules.answer import extract_list, read_estimate


def item(**changes):
    base = {
        "pais": "Vanuatu",
        "ciudades_afectadas": ["Port Vila"],
        "muertes_estimadas": 15,
        "heridos_estimados": 120,
        "perdidas_monetarias_usd": 15_000_000,
        "nivel_destruccion": "MODERADO",
    }
    return {**base, **changes}


def without(key):
    return {k: v for k, v in item().items() if k != key}


# ———————— sacar la lista ————————
def test_reads_a_clean_list():
    assert extract_list(json.dumps([item()])) == [item()]


def test_reads_it_inside_markdown_and_with_text_around():
    assert extract_list("Claro, aquí está:\n```json\n" + json.dumps([item()]) + "\n```\nEspero que sirva.") == [item()]


def test_repairs_the_extra_comma_of_small_models():
    text = '[{"pais": "Chile", "ciudades_afectadas": ["Santiago",], "muertes_estimadas": 1,}]'
    assert extract_list(text) == [{"pais": "Chile", "ciudades_afectadas": ["Santiago"], "muertes_estimadas": 1}]


def test_without_a_list_or_with_broken_json_there_is_nothing():
    assert extract_list("No puedo ayudar con eso.") is None
    assert extract_list('[{"pais": "Chile" "muertes": 1}]') is None


# ———————— leer una estimación ————————
def test_a_complete_one_gets_its_optional_values():
    estimate = read_estimate(item())
    assert estimate.sources == ["Análisis por IA"]
    assert estimate.factors == ["Análisis sísmico estándar"]
    assert (estimate.preparedness, estimate.population_density) == ("Media", "Media")


def test_a_missing_field_makes_it_useless():
    assert read_estimate(without("heridos_estimados")) is None
    assert read_estimate("texto suelto") is None


def test_figures_written_as_text_become_whole_numbers():
    estimate = read_estimate(
        item(muertes_estimadas="15", heridos_estimados="1,200", perdidas_monetarias_usd="$75 000 000", ciudades_afectadas="Port Vila")
    )
    assert (estimate.deaths, estimate.injuries, estimate.losses_usd) == (15, 1200, 75_000_000)
    assert estimate.cities == ["Port Vila"]


def test_a_figure_that_is_not_a_number_makes_it_useless():
    for wrong in ("muchas", -3, None, True):
        assert read_estimate(item(muertes_estimadas=wrong)) is None


def test_the_level_is_normalised_and_an_unknown_one_is_low():
    assert read_estimate(item(nivel_destruccion="alto")).level == "ALTO"
    assert read_estimate(item(nivel_destruccion="Extremo")).level == "BAJO"


def test_only_the_useless_ones_are_dropped():
    assert [e.country for e in read_answer(json.dumps([item(pais="Chile"), without("pais"), "texto suelto"]))] == ["Chile"]
    assert read_answer("Lo siento, no puedo.") == []


# ———————— corregir los ceros ————————
def zeros(**changes):
    return read_estimate(item(muertes_estimadas=0, heridos_estimados=0, perdidas_monetarias_usd=0, **changes))


def test_zeros_are_replaced_when_the_magnitude_is_6_or_more():
    [estimate] = fill_zeros([zeros()], 6.5, 40)
    assert min(estimate.deaths, estimate.injuries, estimate.losses_usd) > 0
    assert "Corrección automática" in estimate.reasoning
    assert "Corrección por magnitud" in estimate.sources


def test_the_correction_is_softer_for_a_deep_quake():
    [shallow], [deep] = fill_zeros([zeros()], 6.5, 10), fill_zeros([zeros()], 6.5, 600)
    assert deep.deaths < shallow.deaths


def test_what_the_ai_did_say_is_not_touched():
    [estimate] = fill_zeros([read_estimate(item())], 7.2, 10)
    assert (estimate.deaths, estimate.injuries, estimate.reasoning) == (15, 120, None)


def test_zeros_of_a_small_quake_stay():
    [estimate] = fill_zeros([zeros(nivel_destruccion="BAJO")], 4.8, 10)
    assert (estimate.deaths, estimate.injuries) == (0, 0)
