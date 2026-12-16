from decimal import Decimal
from math import fmod

from fhirpathpy.engine import nodes, util

"""
Adds the math functions to the given FHIRPath engine.
"""


def is_empty(x):
    if util.is_number(x):
        return False
    return util.is_empty(x) or len(x) == 1 and util.get_data(x[0]) is None


def ensure_number_singleton(x):
    data = util.get_data(x)
    if isinstance(data, float):
        data = Decimal(data)

    if not util.is_number(data):
        if not isinstance(data, list) or len(data) != 1:
            raise Exception("Expected list with number, but got " + str(data))

        value = util.get_data(data[0])

        if isinstance(value, float):
            value = Decimal(value)

        if not util.is_number(value):
            raise Exception("Expected number, but got " + str(x))

        return value
    return data


def amp(ctx, x="", y=""):
    if isinstance(x, list) and not x:
        x = ""
    if isinstance(y, list) and not y:
        y = ""
    return x + y


def minus(ctx, xs, ys):
    if len(xs) != 1 or len(ys) != 1:
        raise Exception("Cannot " + str(xs) + " - " + str(ys))

    x = util.get_data(util.val_data_converted(xs[0]))
    y = util.get_data(util.val_data_converted(ys[0]))

    if x is None or y is None:
        return []

    if util.is_number(x) and util.is_number(y):
        return x - y

    if isinstance(x, nodes.FP_TimeBase) and isinstance(y, nodes.FP_Quantity):
        return x.plus(nodes.FP_Quantity(-y.value, y.unit))

    if isinstance(x, str) and isinstance(y, nodes.FP_Quantity):
        x_ = nodes.FP_TimeBase.get_match_data(x)
        if x_ is not None:
            return x_.plus(nodes.FP_Quantity(-y.value, y.unit))

    raise Exception("Cannot " + str(xs) + " - " + str(ys))


def mul(ctx, x, y):
    if isinstance(x, nodes.FP_Quantity) and isinstance(y, nodes.FP_Quantity):
        raise Exception("Cannot multiply " + str(x) + " by " + str(y))
    if isinstance(x, nodes.FP_Quantity):
        return nodes.FP_Quantity(x.value * y, x.unit)
    if isinstance(y, nodes.FP_Quantity):
        return nodes.FP_Quantity(x * y.value, y.unit)
    return x * y


def div(ctx, x, y):
    if isinstance(y, nodes.FP_Quantity):
        raise Exception("Cannot divide " + str(x) + " by " + str(y))
    if y == 0:
        return []
    if isinstance(x, nodes.FP_Quantity):
        return nodes.FP_Quantity(x.value / y, x.unit)
    return x / y


def _is_integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def intdiv(ctx, x, y):
    if y == 0:
        return []
    if _is_integer(x) and _is_integer(y):
        # Exact for any size: x / y goes through a float
        quotient = (-x if x < 0 else x) // (-y if y < 0 else y)
        return quotient if (x < 0) == (y < 0) else -quotient
    return int(x / y)


def mod(ctx, x, y):
    if y == 0:
        return []
    # The remainder of the truncated division (sign of x), as for Decimal,
    # where Python's % on int and float takes the sign of y
    if _is_integer(x) and _is_integer(y):
        remainder = (-x if x < 0 else x) % (-y if y < 0 else y)
        return -remainder if x < 0 else remainder
    if isinstance(x, float) or isinstance(y, float):
        return fmod(x, y)
    return x % y


# HACK: for only polymorphic function
# Actually, "minus" is now also polymorphic
def plus(ctx, xs, ys):
    if len(xs) != 1 or len(ys) != 1:
        raise Exception("Cannot " + str(xs) + " + " + str(ys))

    x = util.get_data(util.val_data_converted(xs[0]))
    y = util.get_data(util.val_data_converted(ys[0]))

    """
    In the future, this and other functions might need to return ResourceNode
    to preserve the type information (integer vs decimal, and maybe decimal
    vs string if decimals are represented as strings), in order to support
    "as" and "is", but that support is deferred for now.
    """
    if x is None or y is None:
        return []

    if isinstance(x, str) and isinstance(y, str):
        return x + y

    if util.is_number(x) and util.is_number(y):
        return x + y

    if isinstance(x, nodes.FP_TimeBase) and isinstance(y, nodes.FP_Quantity):
        return x.plus(y)

    if isinstance(x, str) and isinstance(y, nodes.FP_Quantity):
        x_ = nodes.FP_TimeBase.get_match_data(x)
        if x_ is not None:
            return x_.plus(y)

    raise Exception("Cannot " + str(xs) + " + " + str(ys))


def abs(ctx, x):
    if is_empty(x):
        return []
    num = ensure_number_singleton(x)
    return Decimal(num).copy_abs()


def ceiling(ctx, x):
    if is_empty(x):
        return []
    num = ensure_number_singleton(x)
    return Decimal(num).to_integral_value(rounding="ROUND_CEILING")


def exp(ctx, x):
    if is_empty(x):
        return []
    num = ensure_number_singleton(x)
    return Decimal(num).exp()


def floor(ctx, x):
    if is_empty(x):
        return []
    num = ensure_number_singleton(x)
    return Decimal(num).to_integral_value(rounding="ROUND_FLOOR")


def ln(ctx, x):
    if is_empty(x):
        return []

    num = ensure_number_singleton(x)
    return Decimal(num).ln()


def log(ctx, x, base):
    if is_empty(x) or is_empty(base):
        return []

    num = Decimal(ensure_number_singleton(x))
    num2 = Decimal(ensure_number_singleton(base))

    return (num.ln() / num2.ln()).quantize(Decimal("1.000000000000000"))


def power(ctx, x, degree):
    if is_empty(x) or is_empty(degree):
        return []

    num = Decimal(ensure_number_singleton(x))
    num2 = Decimal(ensure_number_singleton(degree))

    if num < 0 or num2.to_integral_value(rounding="ROUND_FLOOR") != num2:
        return []

    return pow(num, num2)


def rround(ctx, x, acc):
    if is_empty(x):
        return []

    num = Decimal(ensure_number_singleton(x))
    if is_empty(acc):
        return round(num)

    num2 = ensure_number_singleton(acc)
    degree = 10 ** Decimal(num2)

    return round(num * degree) / degree


def sqrt(ctx, x):
    if is_empty(x):
        return []

    num = ensure_number_singleton(x)
    if num < 0:
        return []

    return Decimal(num).sqrt()


def truncate(ctx, x):
    if is_empty(x):
        return []
    num = ensure_number_singleton(x)
    return Decimal(num).to_integral_value(rounding="ROUND_DOWN")
