import json
import re
import time
from collections.abc import Mapping
from dataclasses import dataclass, fields
from datetime import datetime, timezone
from decimal import Decimal
from unittest import mock

import pytest

from fhirpathpy import evaluate
from fhirpathpy.engine.nodes import FP_DateTime, FP_Quantity
from fhirpathpy.models import models


@pytest.mark.parametrize(
    ("resource", "path", "expected"),
    [
        ({"a": 42}, "a + 2", [44]),
        ({"a": 42}, "a - 2", [40]),
        ({"a": 42}, "a * 2", [84]),
        ({"a": 42}, "a / 2", [21.0]),
        ({"a": 42}, "a mod 2", [0]),
        ({"a": 42}, "a div 2", [21]),
    ],
)
def infix_math_functions_test(resource, path, expected):
    assert evaluate(resource, path) == expected


@pytest.mark.parametrize(
    ("resource", "path", "expected"),
    [
        # or
        ({"a": True, "b": True}, "a or b", [True]),
        ({"a": True, "b": False}, "a or b", [True]),
        ({"a": False, "b": False}, "a or b", [False]),
        # and
        ({"a": True, "b": True}, "a and b", [True]),
        ({"a": True, "b": False}, "a and b", [False]),
        ({"a": False, "b": False}, "a and b", [False]),
        # xor
        ({"a": True, "b": True}, "a xor b", [False]),
        ({"a": True, "b": False}, "a xor b", [True]),
        ({"a": False, "b": False}, "a xor b", [False]),
        # implies
        ({"a": True, "b": True}, "a implies b", [True]),
        ({"a": True, "b": False}, "a implies b", [False]),
        ({"a": False, "b": False}, "a implies b", [True]),
    ],
)
def simple_logic_expressions_test(resource, path, expected):
    assert evaluate(resource, path) == expected


@pytest.mark.parametrize(
    ("resource", "path", "expected"),
    [
        ({"a": -42}, "a.abs()", [42]),
        ({"a": 42.25}, "a.ceiling()", [43]),
        ({"a": 42.75}, "a.ceiling()", [43]),
        ({"a": 42.25}, "a.floor()", [42]),
        ({"a": 42.75}, "a.floor()", [42]),
        ({"a": 42.25}, "a.round(-1)", [40]),
        ({"a": 42.25}, "a.round(0)", [42]),
        ({"a": 42.25}, "a.round(1)", [Decimal("42.2")]),
        ({"a": 9}, "a.sqrt()", [3]),
        ({"a": 3}, "a.exp()", [Decimal(3).exp()]),
        ({"a": 3}, "a.ln()", [Decimal(3).ln()]),
        ({"a": 3}, "a.log(3)", [Decimal(3).ln() / Decimal(3).ln()]),
        (
            {"a": 3},
            "a.truncate()",
            [Decimal(3).to_integral_value(rounding="ROUND_DOWN")],
        ),
    ],
)
def math_functions_test(resource, path, expected):
    assert evaluate(resource, path) == expected


@pytest.mark.parametrize(
    ("resource", "path", "expected"),
    [
        ({"a": "lorem ipsum"}, "a.indexOf('ipsum')", [6]),
        ({"a": "lorem ipsum"}, "a.substring(6, 2)", ["ip"]),
        ({"a": "lorem ipsum"}, "a.startsWith('lorem')", [True]),
        ({"a": "lorem ipsum"}, "a.endsWith('ipsum')", [True]),
        ({}, "''.startsWith('')", [True]),
        ({}, "''.endsWith('')", [True]),
        ({"a": "lorem ipsum"}, "a.contains('sum')", [True]),
        ({"a": "lorem ipsum"}, "a.replace('rem', 'l')", ["lol ipsum"]),
        ({"a": "lorem ipsum"}, "a.matches('l.+')", [True]),
        ({"a": "lorem ipsum"}, "a.matches('k.+')", [False]),
        ({"a": "lorem ipsum"}, "a.replaceMatches('lorem|ipsum', 'go')", ["go go"]),
        ({"a": "lorem ipsum"}, "a.length()", [11]),
    ],
)
def string_functions_test(resource, path, expected):
    assert evaluate(resource, path) == expected


"""
'select'
'ofType'
"""


@pytest.mark.parametrize(
    ("resource", "path", "expected"),
    [
        ({"list": []}, "list.single()", []),
        ({"list": [1]}, "list.single()", [1]),
        ({"list": [2, 3]}, "list.first()", [2]),
        ({"list": [2, 3]}, "list.last()", [3]),
        # ({"list": [{"list": {"attr":1}}]}, "list.repeat(attr)", [1]),
        # ({"list": [{"attr": True}, {"attr": True}]}, "list.repeat(attr)", [3]),
        ({"list": [1, 2, 3, 4]}, "list.tail()", [2, 3, 4]),
        ({"list": [1, 2, 3, 4]}, "list.take(2)", [1, 2]),
        ({"list": [1, 2, 3, 4]}, "list.skip(2)", [3, 4]),
        ({"list": [1, 2, 3, 4]}, "list.where($this <= 2)", [1, 2]),
        # ({"list": [{"a": 1}, {"a": 2}, {"a": 3}, {"a": 4}]}, "list.select(a)", [1, 2, 3, 4]),
    ],
)
def filtering_functions_test(resource, path, expected):
    assert evaluate(resource, path) == expected


def where_boolean_field_test():
    patients = [
        {"resourceType": "Patient", "id": "off", "active": False},
        {"resourceType": "Patient", "id": "on", "active": True},
        {"resourceType": "Patient", "id": "missing"},
    ]

    assert evaluate(patients, "where(active).id") == ["on"]


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("telecom.where(rank).id", ["zero", "one"]),
        ("telecom.where(value).id", ["empty"]),
        ("contact.where(name).id", ["emptyname"]),
        ("contact.exists(name)", [True]),
        ("communication.exists(preferred)", [False]),
    ],
)
def where_non_boolean_values_are_true_test(path, expected):
    patient = {
        "resourceType": "Patient",
        "telecom": [
            {"id": "zero", "rank": 0},
            {"id": "one", "rank": 1},
            {"id": "empty", "value": ""},
        ],
        "contact": [{"id": "emptyname", "name": {}}],
        "communication": [{"preferred": False}],
    }
    assert evaluate(patient, f"Patient.{path}") == expected


@pytest.mark.parametrize(
    ("resource", "path", "expected"),
    [
        ({"list_1": [1, 2, 3, 4], "list_2": [3, 5]}, "list_1.intersect([list_2])", [3]),
        ({"list_1": [1, 2, 3, 4], "list_2": [0, 10]}, "list_1.intersect(list_2)", []),
        ({}, "(1 | 2 | 3).intersect(2 | 4)", [2]),
    ],
)
def subsetting_functions_test(resource, path, expected):
    assert evaluate(resource, path) == expected


@pytest.mark.parametrize(
    ("resource", "path", "expected"),
    [
        ({"a": 42}, "a > 42", [False]),
        ({"a": 42}, "a >= 42", [True]),
        ({"a": 42}, "a < 42", [False]),
        ({"a": 42}, "a <= 42", [True]),
        ({"a": 42}, "a != 41.0", [True]),
        ({"a": 42}, "a != 42.0", [False]),
        ({"a": 42}, "a != 42", [False]),
        ({"a": 42}, "a = 41.0", [False]),
        ({"a": 42}, "a = 42", [True]),
        ({"a": 42}, "a = 42.0", [True]),
        ({"a": 42}, "a ~ 42", [True]),
        ({"a": 42}, "a !~ 42", [False]),
        ({"a": 1, "b": True}, "a = b", [False]),
        ({"a": 1, "b": True}, "a != b", [True]),
        ({"a": 0, "b": False}, "a ~ b", [False]),
        ({"a": 1.0, "b": True}, "a = b", [False]),
        ({"a": 1.5, "b": True}, "a ~ b", [False]),
        ({"a": [1, 0], "b": [True, False]}, "a = b", [False]),
        ({"a": [1, 0], "b": [True, False]}, "a ~ b", [False]),
        ({"b": True}, "b = true", [True]),
        ({"b": [True, False]}, "b ~ (false | true)", [True]),
        ({"a": 1, "b": [True, False]}, "a in b", [False]),
        ({"a": 1, "b": [True, False]}, "b contains a", [False]),
        ({"b": [True, False]}, "true in b", [True]),
        ({"a": 1, "b": True}, "a.subsetOf(b)", [False]),
        ({"a": 1, "b": True}, "b.supersetOf(a)", [False]),
        ({"b": True}, "b.subsetOf(true | false)", [True]),
        ({"a": [1, 2], "b": [True, False]}, "a.intersect(b)", []),
        ({}, "(1 | true).intersect(1 | true)", [1, True]),
        ({"a": [1, 2], "b": True}, "a.exclude(b)", [1, 2]),
        ({"b": [True, False]}, "b.exclude(true)", [False]),
    ],
)
def equality_functions_test(resource, path, expected):
    assert evaluate(resource, path) == expected


def boolean_and_integer_choice_values_are_not_equal_test():
    patient = {"resourceType": "Patient", "active": True, "multipleBirthInteger": 1}

    assert evaluate(patient, "Patient.multipleBirth = true", {}, models["r4"]) == [False]
    assert evaluate(patient, "Patient.multipleBirth ~ true", {}, models["r4"]) == [False]
    assert evaluate(patient, "Patient.active = 1", {}, models["r4"]) == [False]
    assert evaluate(patient, "Patient.multipleBirth = 1", {}, models["r4"]) == [True]
    assert evaluate(patient, "Patient.active = true", {}, models["r4"]) == [True]


@pytest.mark.parametrize(
    ("resource", "path", "expected"),
    [
        # list
        ({"a": [1, 2, 3]}, "a.exists()", [True]),
        ({"a": [3, 4, 5]}, "a.exists($this > 1.0)", [True]),
        ({"a": [0, 1]}, "a.exists($this > 1.0)", [False]),
        ({"a": []}, "a.empty()", [True]),
        ({"a": True}, "a.not()", [False]),
        ({"a": [1, 2, 3], "b": [1, 2, 3, 4]}, "a.subsetOf(b)", [True]),
        ({"a": [1, 2, 3], "b": [1, 2, 3, 4]}, "b.subsetOf(a)", [False]),
        ({"a": [1, 2, 3], "b": [1, 2, 3, 4]}, "a.supersetOf(b)", [False]),
        ({"a": [1, 2, 3], "b": [1, 2, 3, 4]}, "b.supersetOf(a)", [True]),
        ({"a": [0, 1.0, 2]}, "a.all($this > 0)", [False]),
        ({"a": [0, 1, 2]}, "a.all($this >= 0)", [True]),
        # true
        ({"a": [True, True]}, "a.allTrue()", [True]),
        ({"a": [True, False]}, "a.allTrue()", [False]),
        ({"a": [False, False]}, "a.allTrue()", [False]),
        ({"a": [True, True]}, "a.anyTrue()", [True]),
        ({"a": [True, False]}, "a.anyTrue()", [True]),
        ({"a": [False, False]}, "a.anyTrue()", [False]),
        # false
        ({"a": [True, True]}, "a.allFalse()", [False]),
        ({"a": [True, False]}, "a.allFalse()", [False]),
        ({"a": [False, False]}, "a.allFalse()", [True]),
        ({"a": [True, True]}, "a.anyFalse()", [False]),
        ({"a": [True, False]}, "a.anyFalse()", [True]),
        ({"a": [False, False]}, "a.anyFalse()", [True]),
    ],
)
def existence_functions_test(resource, path, expected):
    assert evaluate(resource, path) == expected


@pytest.mark.parametrize(
    ("resource", "path", "expected"),
    [
        ({}, "iif(true, 'a', 'b')", ["a"]),
        ({"a": {"b": [1, 2, 3]}}, "a.b.trace('t')", [1, 2, 3]),
        ({"a": True}, "a.toInteger()", [1]),
        ({"a": False}, "a.toInteger()", [0]),
        ({"a": True}, "a.toDecimal()", [1.0]),
        ({"a": False}, "a.toDecimal()", [0]),
        ({"a": False}, "a.toString()", ["false"]),
        ({"a": True}, "a.toString()", ["true"]),
        ({}, "true.toString()", ["true"]),
        ({}, "true.toString() = 'true'", [True]),
        ({"a": 101.99}, "a.toString()", ["101.99"]),
    ],
)
def misc_functions_test(resource, path, expected):
    assert evaluate(resource, path) == expected


@pytest.fixture
def server_timezone(request, monkeypatch):
    monkeypatch.setenv("TZ", getattr(request, "param", "UTC"))
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


@pytest.mark.usefixtures("server_timezone")
@pytest.mark.parametrize(
    ("expression", "expected_json"),
    [
        ("now()", '["2020-08-20T17:52:15.123Z"]'),
        ("now() + 1 year", '["2021-08-20T17:52:15.123Z"]'),
        ("now() + 1 month", '["2020-09-20T17:52:15.123Z"]'),
        ("now() + 1 day", '["2020-08-21T17:52:15.123Z"]'),
        ("now() + 1 hour", '["2020-08-20T18:52:15.123Z"]'),
        ("now() + 1 minute", '["2020-08-20T17:53:15.123Z"]'),
        ("now() + 1 second", '["2020-08-20T17:52:16.123Z"]'),
        ("now().toString()", '["2020-08-20T17:52:15.123Z"]'),
        ("timeOfDay()", '["17:52:15.123"]'),
        ("today()", '["2020-08-20"]'),
        ("today() + 1 day", '["2020-08-21"]'),
    ],
)
def datetime_json_serialization_test(expression: str, expected_json: str):
    with mock.patch("fhirpathpy.engine.invocations.datetime.systemtime") as datetime_mock:
        datetime_mock.now.return_value = datetime(
            2020, 8, 20, 17, 52, 15, 123000, tzinfo=timezone.utc
        )
        assert json.dumps(evaluate({}, expression)) == expected_json


@pytest.mark.parametrize("server_timezone", ["America/New_York"], indirect=True)
def now_plus_months_keeps_now_offset_test(server_timezone):
    with mock.patch("fhirpathpy.engine.invocations.datetime.systemtime") as datetime_mock:
        datetime_mock.now.return_value = datetime(
            2020, 12, 20, 17, 52, 15, 123000, tzinfo=timezone.utc
        )
        assert json.dumps(evaluate({}, "now() + 6 months")) == '["2021-06-20T12:52:15.123-05:00"]'


@pytest.mark.parametrize(
    "server_timezone",
    ["UTC", "Asia/Tokyo", "America/New_York", "Europe/Berlin"],
    indirect=True,
)
@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("@T14:30", ["14:30"]),
        ("@2026-12-01T12:30Z", ["2026-12-01T12:30Z"]),
        ("@2026-12-01T12:00:00Z + 30 minutes", ["2026-12-01T12:30:00Z"]),
        ("@2026-12-01T12:00:00+00:00 + 30 minutes", ["2026-12-01T12:30:00+00:00"]),
        ("@2026-12-01T12:00:00 + 30 minutes", ["2026-12-01T12:30:00"]),
        ("@2026-12-01T12:00:00.000Z + 30 minutes", ["2026-12-01T12:30:00.000Z"]),
        ("@2026-12-01T12:00:00Z - 1.5 seconds", ["2026-12-01T11:59:58.500Z"]),
        ("@2026-12-01T12:00Z + 30 minutes", ["2026-12-01T12:30Z"]),
        ("@2026-12-01T12:00:00+02:00 + 1 hour", ["2026-12-01T13:00:00+02:00"]),
        ("@2024-03-01T05:00:00+10:00 + 1 month", ["2024-04-01T05:00:00+10:00"]),
        ("@2024-03-09T12:00:00-06:00 + 1 day", ["2024-03-10T12:00:00-06:00"]),
        ("@2026-03-28T12:00:00+01:00 + 1 day", ["2026-03-29T12:00:00+01:00"]),
        ("@2026-03-28T12:00:00+01:00 + 24 hours", ["2026-03-29T12:00:00+01:00"]),
        ("@2026-10-24T12:00:00+02:00 - 1 week", ["2026-10-17T12:00:00+02:00"]),
        ("@2026-10-24T12:00:00+02:00 + 1 year", ["2027-10-24T12:00:00+02:00"]),
    ],
)
def datetime_output_text_test(server_timezone, expression: str, expected: list):
    assert json.dumps(evaluate({}, expression)) == json.dumps(expected)


@pytest.mark.parametrize(
    ("server_timezone", "expression", "expected"),
    [
        ("Asia/Tokyo", "@2026-12-03T01:58+09:00 > @2026-12-03", []),
        ("Asia/Tokyo", "@2026-12-03T01:58+09:00 < @2026-12-03", []),
        ("Asia/Tokyo", "@2026-12-02 < @2026-12-03T01:00+09:00", [True]),
        ("Asia/Tokyo", "@2026-12-03T00:30 <= @2026-12-03T00Z", [True]),
        ("America/New_York", "@2026-12-02T19 < @2026-12-03T00:00Z", []),
        ("America/New_York", "@2026-12-02T19:00 > @2026-12-03T00:00:30Z", []),
        ("America/New_York", "@2026-12-02T19:00:30 >= @2026-12-03T00:00Z", []),
        ("UTC", "@2026-12-03T00:30 >= @2026-12-03T00Z", []),
    ],
    indirect=["server_timezone"],
)
def compare_mixed_offsets_test(server_timezone, expression: str, expected: list):
    assert evaluate({}, expression) == expected


def drop_extension_only_primitive_from_raw_output_test():
    patient = {
        "resourceType": "Patient",
        "_active": {"extension": [{"url": "u", "valueBoolean": True}]},
    }
    assert evaluate(patient, "Patient.active", options={"returnRawData": True}) == []


def datetime_raw_output_test():
    [result] = evaluate({}, "@2026-12-01 + 1 day", options={"returnRawData": True})
    assert isinstance(result, FP_DateTime)


def convert_quantity_output_to_text_test():
    traced = []

    [text] = evaluate(
        {}, "(5 'mg').trace('dose')", options={"traceFn": lambda _, x: traced.extend(x)}
    )
    assert type(text) is str
    assert isinstance(traced[0], FP_Quantity)

    [raw] = evaluate({}, "5 'mg'", options={"returnRawData": True})
    assert isinstance(raw, FP_Quantity)

    dose = {"amount": FP_Quantity(5, "'mg'")}
    assert evaluate({}, "%dose", {"dose": dose}) == [{"amount": "5 'mg'"}]


@pytest.mark.parametrize(
    ("expression", "message"),
    [
        ("(@2026-12-01 + 1 day) & 'x'", 'Expected string, but got: "2026-12-02"'),
        ("(@2026-12-01 + 1 day).length()", 'Expected string, but got: "2026-12-02"'),
        ("(@2026-12-01 + 1 day).encode('base64')", 'Expected string, but got: "2026-12-02"'),
        ("(@2026-12-01 + 1 day).decode('base64')", 'Expected string, but got: "2026-12-02"'),
        ("('a' | 'b').encode('base64')", 'Expected string, but got: ["a", "b"]'),
        ("'abc'.substring(@2026-12-01 + 1 day)", 'Expected integer, but got: "2026-12-02"'),
        ("(@2026-12-01 + 1 day) + 'x'", "Cannot [2026-12-02] + ['x']"),
        ("(@T10:00 | @2026-01-01).max()", "Invalid comparison of a DateTime with something else"),
        ("7 'min' div 2", "Expected number, got: \"7 'min'\""),
        ("(@2026 | @2027) * 2", 'Unexpected collection["2026", "2027"]'),
    ],
)
def raise_readable_date_time_error_test(expression: str, message: str):
    with pytest.raises(Exception, match=re.escape(message)):
        evaluate({}, expression)


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("(@2026-12-01 + 1 day) in @2026-12-05", [False]),
        ("'abc' in (@2026-12-01 + 1 day)", [False]),
        ("((@2026-12-01T12:00Z + 0 hours) | @2026-12-01T14:00+02:00).count()", [1]),
        ("((@2026-12-01T12:00Z + 0 hours) | (@2026-12-01T12:00:00Z + 0 hours)).count()", [2]),
        ("((@2026-12-01 + 1 day) | @2026-12-03 | @2026-11-30).max()", ["2026-12-03"]),
        ("(@T14:30 | @T09:15 | (@T10:00 + 1 hour)).min()", ["09:15"]),
        ("(@2026-12 | @2026-12-05).max()", ["2026-12"]),
        ("repeat(today()).count()", [1]),
    ],
)
def datetime_collection_test(expression: str, expected: list):
    assert evaluate({}, expression) == expected


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("today() in Patient.birthDate", [False]),
        ("Patient.birthDate in (@1990-05-05 + 0 days)", [True]),
    ],
)
def resource_date_membership_test(expression: str, expected: list):
    patient = {"resourceType": "Patient", "birthDate": "1990-05-05"}
    assert evaluate(patient, expression, {}, models["r4"]) == expected


@pytest.mark.parametrize("server_timezone", ["Asia/Tokyo"], indirect=True)
@pytest.mark.parametrize(
    ("effective", "expected"),
    [("2026-11-30T03:30:00Z", [True]), ("2026-11-30T02:30:00Z", [False])],
)
def now_comparison_with_resource_test(server_timezone, effective: str, expected: list):
    observation = {"resourceType": "Observation", "effectiveDateTime": effective}
    with mock.patch("fhirpathpy.engine.invocations.datetime.systemtime") as datetime_mock:
        datetime_mock.now.return_value = datetime(2026, 12, 1, 12, 0)
        result = evaluate(observation, "Observation.effective > now() - 1 day", {}, models["r4"])
    assert result == expected


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("Observation.issued < Observation.effective", [True]),
        ("Observation.issued + 1 hour < Observation.effective", [True]),
        ("Observation.issued = Observation.component.value.first()", [True]),
        ("Observation.component.value = Observation.issued", [False]),
        ("Observation.component.value.max()", ["2026-12-02T10:00:00Z"]),
        ("Observation.issued.combine(Observation.effective).max()", ["2026-12-01T11:30:00Z"]),
    ],
)
def resource_datetime_comparison_test(expression: str, expected: list):
    observation = {
        "resourceType": "Observation",
        "issued": "2026-12-01T12:00:00.000+02:00",
        "effectiveDateTime": "2026-12-01T11:30:00Z",
        "component": [
            {"valueDateTime": "2026-12-01T10:00:00.000Z"},
            {"valueDateTime": "2026-12-02T10:00:00Z"},
        ],
    }
    assert evaluate(observation, expression, {}, models["r4"]) == expected


@pytest.mark.usefixtures("server_timezone")
@pytest.mark.parametrize(
    "expression",
    [
        "(Observation.effective | Observation.issued).count()",
        "Observation.component.value.distinct().count()",
    ],
)
def keep_same_instant_at_other_precision_test(expression: str):
    observation = {
        "resourceType": "Observation",
        "effectiveDateTime": "2026-12-01T10:00",
        "issued": "2026-12-01T10:00:00Z",
        "component": [
            {"valueDateTime": "2026-12-01T10:00"},
            {"valueDateTime": "2026-12-01T10:00:00Z"},
            {"valueDateTime": "2026-12-01T10:00:00Z"},
        ],
    }
    assert evaluate(observation, expression, {}, models["r4"]) == [2]


def type_expression_binds_tighter_than_comparison_test():
    observation = {"resourceType": "Observation", "effectiveDateTime": "2024-05-01"}
    expression = "@2025-01-01 > Observation.effective as dateTime"
    assert evaluate(observation, expression, {}, models["r4"]) == [True]


@pytest.mark.usefixtures("server_timezone")
def now_function_test():
    with mock.patch("fhirpathpy.engine.invocations.datetime.systemtime") as datetime_mock:
        datetime_mock.now.side_effect = [
            datetime(2020, 8, 20, 17, 52, 15, 123000, tzinfo=timezone.utc),
            datetime(2020, 8, 20, 17, 52, 16, 123000, tzinfo=timezone.utc),
        ]
        old_now_value = evaluate({}, "now()")
        new_now_value = evaluate({}, "now()")

        assert old_now_value != new_now_value
        assert old_now_value == ["2020-08-20T17:52:15.123Z"]
        assert new_now_value == ["2020-08-20T17:52:16.123Z"]


@pytest.mark.parametrize(
    ("resource", "path", "expected"),
    [
        ({"numbers": [1, 2], "booleans": [True]}, "numbers | booleans", [1, 2, True]),
        (
            {"numbers": [1, 2], "booleans": [True, False]},
            "numbers.combine(booleans)",
            [1, 2, True, False],
        ),
    ],
)
def combining_functions_test(resource, path, expected):
    assert evaluate(resource, path) == expected


@pytest.mark.parametrize(
    ("resource", "path", "expected"),
    [
        ({"a": {"b": {"c": [1, 2, 3]}}}, "a.children()", [{"c": [1, 2, 3]}]),
        ({"a": {"b": {"c": [1, 2, 3]}}}, "a.children().children()", [1, 2, 3]),
        ({"a": {"b": [1, 2, 3]}}, "a.descendants()", [1, 2, 3]),
        (
            {"a": {"b": {"c": [1, 2, 3]}}},
            "a.descendants()",
            [{"c": [1, 2, 3]}, 1, 2, 3],
        ),
    ],
)
def path_functions_test(resource, path, expected):
    assert evaluate(resource, path) == expected


@dataclass(eq=True)
class NestedMapping(Mapping):
    d: int
    e: str

    def __iter__(self):
        return iter([field.name for field in fields(self)])

    def __getitem__(self, key: str):
        try:
            return getattr(self, key)
        except AttributeError as exc:
            raise KeyError(key) from exc

    def __len__(self):
        return len(fields(self))


@dataclass(eq=True)
class CustomMapping(Mapping):
    a: int
    b: dict
    c: NestedMapping
    d: tuple[NestedMapping, ...]
    e: list[NestedMapping]

    def __iter__(self):
        return iter([field.name for field in fields(self)])

    def __getitem__(self, key: str):
        try:
            return getattr(self, key)
        except AttributeError as exc:
            raise KeyError(key) from exc

    def __len__(self):
        return len(fields(self))


@pytest.mark.parametrize(
    ("resource", "path", "expected"),
    [
        (
            CustomMapping(
                a=1,
                b={"c": True},
                c=NestedMapping(d=3, e="f"),
                d=(NestedMapping(d=4, e="x"), NestedMapping(d=3, e="y")),
                e=[NestedMapping(d=4, e="z"), NestedMapping(d=5, e="w")],
            ),
            "a",
            [1],
        ),
        (
            CustomMapping(
                a=1,
                b={"c": True},
                c=NestedMapping(d=3, e="f"),
                d=(NestedMapping(d=4, e="x"), NestedMapping(d=3, e="y")),
                e=[NestedMapping(d=4, e="z"), NestedMapping(d=5, e="w")],
            ),
            "b.c",
            [True],
        ),
        (
            CustomMapping(
                a=1,
                b={"c": True},
                c=NestedMapping(d=3, e="f"),
                d=(NestedMapping(d=4, e="x"), NestedMapping(d=3, e="y")),
                e=[NestedMapping(d=4, e="z"), NestedMapping(d=5, e="w")],
            ),
            "c",
            [NestedMapping(d=3, e="f")],
        ),
        (
            CustomMapping(
                a=1,
                b={"c": True},
                c=NestedMapping(d=3, e="f"),
                d=(NestedMapping(d=4, e="x"), NestedMapping(d=3, e="y")),
                e=[NestedMapping(d=4, e="z"), NestedMapping(d=5, e="w")],
            ),
            "c.d",
            [3],
        ),
        (
            CustomMapping(
                a=1,
                b={"c": True},
                c=NestedMapping(d=3, e="f"),
                d=(NestedMapping(d=4, e="x"), NestedMapping(d=3, e="y")),
                e=[NestedMapping(d=4, e="z"), NestedMapping(d=5, e="w")],
            ),
            "e.last()",
            [NestedMapping(d=5, e="w")],
        ),
        (
            CustomMapping(
                a=1,
                b={"c": True},
                c=NestedMapping(d=3, e="f"),
                d=(NestedMapping(d=4, e="x"), NestedMapping(d=3, e="y")),
                e=[NestedMapping(d=4, e="z"), NestedMapping(d=5, e="w")],
            ),
            "e.where(d=5)",
            [NestedMapping(d=5, e="w")],
        ),
    ],
)
def mappings_test(resource, path, expected):
    assert evaluate(resource, path) == expected


@pytest.mark.parametrize(
    ("resource", "path"),
    [
        ({"a": [True, False]}, "a.not()"),
        ({}, "(1 | 2).not()"),
    ],
)
def not_on_multiple_items_fails_test(resource, path):
    with pytest.raises(Exception, match="expected singleton of type Boolean"):
        evaluate(resource, path)


@pytest.mark.parametrize(
    ("resource", "path", "expected"),
    [
        ({"a": []}, "a.not()", []),
        ({"a": [False]}, "a.not()", [True]),
        ({}, "(1).not()", [False]),
    ],
)
def not_on_empty_or_single_item_test(resource, path, expected):
    assert evaluate(resource, path) == expected


def external_constant_test():
    assert evaluate({}, "%var", {"var": "value"}) == ["value"]


def external_constant_fails_on_undefined_var_test():
    with pytest.raises(ValueError):
        evaluate({}, "%var")


def unary_minus_keeps_list_variable_test():
    assert evaluate({}, "-%l + %l", {"l": [3]}) == [0]


def user_invocation_table_test():
    user_invocation_table = {
        "pow": {
            "fn": lambda inputs, exp=2: [i**exp for i in inputs],
            "arity": {0: [], 1: ["Integer"]},
        },
        "pow3": {
            "fn": lambda inputs: [i**3 for i in inputs],
            "arity": {0: [], 1: ["Integer"]},
        },
    }

    result = evaluate(
        {"a": [5, 6, 7]},
        "a.pow()",
        options={"userInvocationTable": user_invocation_table},
    )
    assert result == [5 * 5, 6 * 6, 7 * 7]

    result = evaluate(
        {"a": [5, 6, 7]},
        "a.pow(2)",
        options={"userInvocationTable": user_invocation_table},
    )
    assert result == [5 * 5, 6 * 6, 7 * 7]

    result = evaluate(
        {"a": [5, 6, 7]},
        "a.pow3()",
        options={"userInvocationTable": user_invocation_table},
    )
    assert result == [5 * 5 * 5, 6 * 6 * 6, 7 * 7 * 7]
