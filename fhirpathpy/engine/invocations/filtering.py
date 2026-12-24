from collections import abc

from fhirpathpy.engine import nodes, util

# Contains the FHIRPath Filtering and Projection functions.
# (Section 5.2 of the FHIRPath 1.0.0 specification).

"""
 Adds the filtering and projection functions to the given FHIRPath engine.
"""


def check_macro_expr(expr, x):
    result = expr(x)
    if len(result) > 0:
        value = util.get_data(result[0])
        return value if isinstance(value, bool) else True

    return False


def where_macro(ctx, data, expr):
    if not isinstance(data, list):
        return []

    result = []

    for i, x in enumerate(data):
        ctx["$index"] = i
        if check_macro_expr(expr, x):
            result.append(x)

    return util.flatten(result)


def select_macro(ctx, data, expr):
    if not isinstance(data, list):
        return []

    result = []

    for i, x in enumerate(data):
        ctx["$index"] = i
        result.append(expr(x))

    return util.flatten(result)


def repeat_macro(ctx, data, expr):
    if not isinstance(data, list):
        return []

    res = []
    items = data

    next_item = None
    lres = None

    uniq = set()

    while len(items) != 0:
        next_item = items[0]
        items = items[1:]
        lres = [elem for elem in expr(next_item) if elem not in uniq]
        if len(lres) > 0:
            for elem in lres:
                uniq.add(elem)
            res = res + lres
            items = items + lres

    return res


# TODO: behavior on object?
def single_fn(ctx, x):
    if len(x) == 1:
        return x

    if len(x) == 0:
        return []

    # TODO: should throw error?
    return {"$status": "error", "$error": "Expected single"}


def first_fn(ctx, x):
    if len(x) == 0:
        return []
    return x[0]


def last_fn(ctx, x):
    if len(x) == 0:
        return []
    return x[-1]


def tail_fn(ctx, x):
    if len(x) == 0:
        return []
    return x[1:]


def take_fn(ctx, x, n):
    if len(x) == 0 or util.is_empty(n):
        return []
    return x[: max(int(n), 0)]


def skip_fn(ctx, x, n):
    if len(x) == 0 or util.is_empty(n):
        return []
    return x[max(int(n), 0) :]


def of_type_fn(ctx, coll, tp):
    nodes.TypeInfo.model = ctx.get("model")
    return [value for value in coll if nodes.TypeInfo.from_value(value).is_(tp)]


def extension(ctx, data, url):
    res = []
    for d in data:
        element = util.get_data(d)
        if isinstance(d, nodes.ResourceNode) and not isinstance(element, abc.Mapping):
            # Extensions of a primitive are stored in its "_" element
            element = d._data
        if isinstance(element, abc.Mapping):
            exts = [e for e in element.get("extension", []) if e["url"] == url]
            if len(exts) > 0:
                res.append(nodes.ResourceNode.create_node(exts[0], "Extension"))
    return res
