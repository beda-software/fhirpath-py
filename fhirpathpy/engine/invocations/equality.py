import json
from collections import abc
from decimal import Decimal

from fhirpathpy.engine import nodes, util

"""
This file holds code to hande the FHIRPath Math functions.
"""
DATETIME_NODES_LIST = (nodes.FP_DateTime, nodes.FP_Date, nodes.FP_Time)


def equality(ctx, x, y):
    if util.is_empty(x) or util.is_empty(y):
        return False

    if len(x) != len(y):
        return False

    result = True
    for a, b in zip(x, y, strict=True):
        item_result = item_equality(ctx, [a], [b])
        if item_result is None:
            result = None
        elif not item_result:
            return False
    return result


def item_equality(ctx, x, y):
    if (
        type(x[0]) in DATETIME_NODES_LIST
        or type(y[0]) in DATETIME_NODES_LIST
        or are_date_time_values(x[0], y[0])
    ):
        return datetime_equality(ctx, x, y)

    a = util.parse_value(x[0])
    b = util.parse_value(y[0])

    # Python compares True == 1; FHIRPath has no Boolean to number conversion here
    if isinstance(util.get_data(a), bool) != isinstance(util.get_data(b), bool):
        return False

    if (
        isinstance(a, nodes.FP_Quantity)
        and isinstance(b, nodes.FP_Quantity)
        and getattr(b, "unit", None) in nodes.FP_Quantity.mapUCUMCodeToTimeUnits.values()
    ):
        return a.deep_equal(b)

    return a == b


def are_date_time_values(x, y):
    return isinstance(get_comparable_data(x), nodes.FP_TimeBase) and isinstance(
        get_comparable_data(y), nodes.FP_TimeBase
    )


def normalize_string(s):
    return " ".join(s.lower().split())


def decimal_places(a):
    d = Decimal(str(a))
    match = f"{d:.{abs(d.as_tuple().exponent)}f}".rstrip("0").rstrip(".").split(".")
    return len(match[1]) if len(match) > 1 else 0


def round_to_decimal_places(a, n):
    rounding_format = Decimal("10") ** -n
    return Decimal(a).quantize(rounding_format)


def is_equivalent(a, b):
    precision = min(decimal_places(a), decimal_places(b))
    if precision == 0:
        return round(a) == round(b)
    else:
        return round_to_decimal_places(a, precision) == round_to_decimal_places(b, precision)


def equivalence(ctx, x, y):
    if util.is_empty(x) and util.is_empty(y):
        return True

    if util.is_empty(x) or util.is_empty(y):
        return False

    if len(x) != len(y):
        return False

    if len(x) == 1:
        return item_equivalence(ctx, x, y)

    unmatched = list(y)
    for a in x:
        for i, b in enumerate(unmatched):
            if item_equivalence(ctx, [a], [b]):
                del unmatched[i]
                break
        else:
            return False
    return True


def item_equivalence(ctx, x, y):
    a = util.get_data(x[0])
    b = util.get_data(y[0])

    if (
        type(a) in DATETIME_NODES_LIST
        or type(b) in DATETIME_NODES_LIST
        or are_date_time_values(x[0], y[0])
    ):
        return datetime_equality(ctx, x, y)

    if isinstance(a, str) and isinstance(b, str):
        return normalize_string(a) == normalize_string(b)

    if a is None or b is None:
        return a is None and b is None

    if isinstance(a, bool) != isinstance(b, bool):
        return False

    if isinstance(a, Decimal) or isinstance(b, Decimal):
        return is_equivalent(a, b)

    x_val = util.parse_value(x[0])
    y_val = util.parse_value(y[0])

    if isinstance(x_val, nodes.FP_Quantity) and isinstance(y_val, nodes.FP_Quantity):
        return x_val.deep_equal(y_val)

    if isinstance(a, abc.Mapping | list) and isinstance(b, abc.Mapping | list):

        def sort_key(item):
            return json.dumps(item, sort_keys=True, default=str)

        def deep_equal(a, b):
            if isinstance(a, abc.Mapping) and isinstance(b, abc.Mapping):
                if a.keys() != b.keys():
                    return False
                return all(deep_equal(a[key], b[key]) for key in a)
            elif isinstance(a, list) and isinstance(b, list):
                return len(a) == len(b) and all(
                    deep_equal(x, y)
                    for x, y in zip(sorted(a, key=sort_key), sorted(b, key=sort_key), strict=True)
                )
            elif isinstance(a, str) and isinstance(b, str):
                return normalize_string(a) == normalize_string(b)
            elif isinstance(a, int | float) and isinstance(b, int | float):
                return abs(a - b) < 0.5
            else:
                return a == b

        return deep_equal(a, b)

    return a == b


def datetime_equality(ctx, x, y):
    if len(x) != len(y):
        return False
    if x[0] is None or y[0] is None:
        return None
    datetime_x = convert_to_date_time(x[0])
    datetime_y = convert_to_date_time(y[0])
    if datetime_x is None or datetime_y is None:
        return False
    return datetime_x.equals(datetime_y)


def convert_to_date_time(value):
    data = get_comparable_data(value)
    if isinstance(data, nodes.FP_TimeBase):
        return data
    return nodes.FP_DateTime(data) or nodes.FP_Time(data)


def equal(ctx, a, b):
    equality_result = equality(ctx, a, b)
    return util.arraify(equality_result)


def unequal(ctx, a, b):
    equality_result = equality(ctx, a, b)
    unequality_result = None if equality_result is None else not equality_result
    return util.arraify(unequality_result)


def equival(ctx, a, b):
    equivalence_result = equivalence(ctx, a, b)
    return util.arraify(equivalence_result, instead_none=False)


def unequival(ctx, a, b):
    equivalence_result = equivalence(ctx, a, b)
    unequivalence_result = None if equivalence_result is None else not equivalence_result
    return util.arraify(unequivalence_result, instead_none=True)


def check_length(value):
    if len(value) > 1:
        raise Exception(
            "Was expecting no more than one element but got "
            + json.dumps(value, default=lambda item: str(util.get_data(item)))
            + ". Singleton was expected"
        )


def typecheck(a, b):
    """
    Checks that the types of a and b are suitable for comparison in an
    inequality expression.  It is assumed that a check has already been made
    that there is at least one value in a and b.

    Parameters:
    a (list) - the left side of the inequality expression (which should be an array of one value)
    b (list) -  the right side of the inequality expression (which should be an array of one value)

    returns the singleton values of the arrays a, and b.  If one was an FP_Type and the other was convertible, the coverted value will be retureed
    """
    rtn = None

    check_length(a)
    check_length(b)

    a = get_comparable_data(a[0])
    b = get_comparable_data(b[0])

    lClass = a.__class__
    rClass = b.__class__

    areNumbers = util.is_number(a) and util.is_number(b)
    areDateTimes = isinstance(a, nodes.FP_DateTime) and isinstance(b, nodes.FP_DateTime)

    if lClass != rClass and not areNumbers and not areDateTimes:
        d = None

        if lClass is str and (rClass in DATETIME_NODES_LIST):
            d = nodes.FP_DateTime(a) or nodes.FP_Time(a)
            if d is not None:
                rtn = [d, b]
        elif rClass is str and (lClass in DATETIME_NODES_LIST):
            d = nodes.FP_DateTime(b) or nodes.FP_Time(b)
            if d is not None:
                rtn = [a, d]

        if rtn is None:
            raise Exception(
                'Type of "'
                + str(a)
                + '" ('
                + lClass.__name__
                + ') did not match type of "'
                + str(b)
                + '" ('
                + rClass.__name__
                + "). InequalityExpression"
            )

    if rtn is not None:
        return rtn

    return [a, b]


def get_comparable_data(value):
    """Return a resource date, dateTime, instant or time as a typed value, other values as data."""
    if isinstance(value, nodes.ResourceNode) and value.date_time is not None:
        return value.date_time
    return util.get_data(value)


def lt(ctx, a, b):
    if len(a) == 0 or len(b) == 0:
        return []
    if util.get_data(a[0]) is None or util.get_data(b[0]) is None:
        return []

    vals = typecheck(a, b)
    a0 = vals[0]
    b0 = vals[1]

    if isinstance(a0, nodes.FP_Type):
        if isinstance(a0, nodes.FP_TimeBase) and a0.compare(b0) is None:
            return None
        return a0.compare(b0) == -1

    return a0 < b0


def gt(ctx, a, b):
    if len(a) == 0 or len(b) == 0:
        return []
    if util.get_data(a[0]) is None or util.get_data(b[0]) is None:
        return []

    vals = typecheck(a, b)
    a0 = vals[0]
    b0 = vals[1]

    if isinstance(a0, nodes.FP_Type):
        if isinstance(a0, nodes.FP_TimeBase) and a0.compare(b0) is None:
            return None
        return a0.compare(b0) == 1

    return a0 > b0


def lte(ctx, a, b):
    if len(a) == 0 or len(b) == 0:
        return []
    if util.get_data(a[0]) is None or util.get_data(b[0]) is None:
        return []

    vals = typecheck(a, b)
    a0 = vals[0]
    b0 = vals[1]

    if isinstance(a0, nodes.FP_Type):
        if isinstance(a0, nodes.FP_TimeBase) and a0.compare(b0) is None:
            return None
        return a0.compare(b0) <= 0

    return a0 <= b0


def gte(ctx, a, b):
    if len(a) == 0 or len(b) == 0:
        return []
    if util.get_data(a[0]) is None or util.get_data(b[0]) is None:
        return []

    vals = typecheck(a, b)
    a0 = vals[0]
    b0 = vals[1]

    if isinstance(a0, nodes.FP_Type):
        if isinstance(a0, nodes.FP_TimeBase) and a0.compare(b0) is None:
            return None
        return a0.compare(b0) >= 0

    return a0 >= b0
