"""La estimación por reglas atenúa con la profundidad."""

import pytest

from src.modules.impact.rules import SOURCE_MARK, estimate_by_rules
from src.modules.impact.rules.by_rules import depth_class, depth_factor


@pytest.mark.parametrize(
    ("km", "kind"),
    [
        (0, "superficial"),
        (10, "superficial"),
        (69.9, "superficial"),
        (70, "intermedia"),
        (300, "intermedia"),
        (300.1, "profunda"),
        (601, "profunda"),
    ],
)
def test_depth_class(km, kind):
    assert depth_class(km) == kind


def test_the_factor_drops_with_depth():
    assert depth_factor(10) == 1.0
    assert 0 < depth_factor(600) < depth_factor(150) < 1.0


def test_a_deep_quake_does_much_less_than_a_shallow_one():
    [shallow], [deep] = estimate_by_rules(6.5, 10), estimate_by_rules(6.5, 601)
    assert shallow.deaths == 150
    assert deep.deaths < shallow.deaths / 10
    assert deep.losses_usd < shallow.losses_usd / 10


@pytest.mark.parametrize(
    ("magnitude", "km", "level"), [(6.5, 10, "MODERADO"), (6.5, 601, "BAJO"), (7.4, 20, "ALTO"), (7.4, 150, "MODERADO"), (4.7, 40, "BAJO")]
)
def test_the_level_drops_when_it_is_not_shallow(magnitude, km, level):
    assert estimate_by_rules(magnitude, km)[0].level == level


def test_a_small_quake_kills_nobody():
    assert estimate_by_rules(4.7, 40)[0].deaths == 0


def test_the_text_says_it_is_by_rules_and_uses_decimal_commas():
    [estimate] = estimate_by_rules(5.4, 117.396)
    assert estimate.sources == [SOURCE_MARK]
    for piece in ("magnitud 5,4", "117 km", "x0,4", "intermedia"):
        assert piece in estimate.reasoning
    assert {"Magnitud 5,4", "Atenuación por profundidad x0,4"} <= set(estimate.factors)
