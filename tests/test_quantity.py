from decimal import Decimal

import pytest

from fhirpathpy import evaluate
from fhirpathpy.engine.nodes import FP_Quantity


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        # Equality compares the exact values
        ("500 'mg' = 1 'g'", [False]),
        ("400 'mg' = 0 'g'", [False]),
        ("1000 'mg' = 1 'g'", [True]),
        ("1 'kg' = 1000 'g'", [True]),
        ("1 'L' = 1000 'mL'", [True]),
        ("2.5 'cm' = 25 'mm'", [True]),
        ("1 '[lb_av]' = 453.59237 'g'", [True]),
        ("1 'g' = 1 'cm'", [False]),
        # Equivalence ignores digits beyond the less precise value
        ("1 'g' ~ 1000 'mg'", [True]),
        ("1.000 'g' ~ 999 'mg'", [False]),
        ("4 'g' ~ 4040 'mg'", [True]),
        ("4040 'mg' ~ 4 'g'", [True]),
        ("0 'g' ~ 5 'mg'", [True]),
        ("1 'g' ~ 5 'mg'", [False]),
        ("500 'mg' ~ 1 'g'", [False]),
        ("185 '[lb_av]' ~ 84 'kg'", [True]),
        ("185 '[lb_av]' ~ 85 'kg'", [False]),
        ("1 'g' ~ 1 'cm'", [False]),
        # Comparison
        ("2 'g' > 1 'g'", [True]),
        ("1 'g' > 999 'mg'", [True]),
        ("1 'g' < 999 'mg'", [False]),
        ("1 'g' >= 1000 'mg'", [True]),
        ("1 'm' <= 99 'cm'", [False]),
        ("10 seconds > 1 's'", [True]),
        ("1 year > 11 months", [True]),
        ("1 'a' > 11 'mo'", [True]),
        # Units that can't be compared give an empty result
        ("1 'g' > 1 'cm'", []),
        ("1 month > 1 day", []),
        ("1 year > 11 'mo'", []),
    ],
)
def quantities_with_different_units_test(expression, expected):
    assert evaluate({}, expression) == expected


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("(150 '[lb_av]').toQuantity('kg').value = 68.0388555", [True]),
        ("(500 'mg').toQuantity('g').value = 0.5", [True]),
        ("(2 'L').toQuantity('mL').value = 2000", [True]),
    ],
)
def conversion_is_not_rounded_test(expression, expected):
    assert evaluate({}, expression) == expected


def equal_quantities_have_equal_hashes_test():
    assert len({FP_Quantity(1, "'g'"), FP_Quantity(Decimal("1000"), "'mg'")}) == 1
