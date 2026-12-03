from fhirpathpy.engine import util
from fhirpathpy.engine.invocations.math import div


def unwrap_values(x):
    """
    Returns the plain values of the input collection.

    Items coming from a resource are ResourceNode instances, so they have to be
    unwrapped (and converted, e.g. a FHIR Quantity to System.Quantity) before
    they can be used in arithmetic or comparison.
    """
    return [util.get_data(util.val_data_converted(item)) for item in x]


def avg_fn(ctx, x):
    values = unwrap_values(x)
    if len(values) == 0 or None in values:
        return []

    return div(ctx, sum(values), len(values))


def sum_fn(ctx, x):
    values = unwrap_values(x)
    if None in values:
        return []

    return sum(values)


def min_fn(ctx, x):
    values = unwrap_values(x)
    if len(values) == 0 or None in values:
        return []

    return min(values)


def max_fn(ctx, x):
    values = unwrap_values(x)
    if len(values) == 0 or None in values:
        return []

    return max(values)


def aggregate_macro(ctx, data, expr, initial_value=None):
    ctx["$total"] = initial_value
    for i, x in enumerate(data):
        ctx["$index"] = i
        ctx["$total"] = expr(x)
    return ctx["$total"]
