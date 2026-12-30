"""El resumen de los impactos de un sismo."""

from types import SimpleNamespace

from src.modules.impact.rules import SOURCE_MARK, summarize


def impact(level="BAJO", deaths=0, injuries=0, losses=0, sources=None):
    return SimpleNamespace(level=level, deaths=deaths, injuries=injuries, losses_usd=losses, sources=sources or [])


def test_without_impacts_everything_is_empty():
    assert set(summarize([]).values()) == {None}


def test_takes_the_highest_level_and_adds_up():
    found = summarize([impact("BAJO", 1, 2, 10), impact("ALTO", 5, 6, 20), impact("MODERADO")])
    assert found["nivel_destruccion"] == "ALTO"
    assert (found["muertes_estimadas"], found["heridos_estimados"], found["perdidas_monetarias_usd"]) == (6, 8, 30)


def test_recognises_rules_in_new_and_old_rows():
    assert summarize([impact(sources=[SOURCE_MARK])])["estimacion"] == "reglas"
    assert summarize([impact(sources=["Fallback estimation - AI unavailable"])])["estimacion"] == "reglas"
    assert summarize([impact(sources=[SOURCE_MARK]), impact(sources=["USGS PAGER"])])["estimacion"] == "ia"


def test_an_unknown_level_counts_as_low():
    assert summarize([impact("RARO")])["nivel_destruccion"] == "BAJO"
