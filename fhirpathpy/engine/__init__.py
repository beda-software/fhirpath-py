import json
import numbers

from fhirpathpy.engine import util
from fhirpathpy.engine.evaluators import evaluators
from fhirpathpy.engine.invocations import (
    invocation_registry as base_invocation_registry,
)
from fhirpathpy.engine.nodes import FP_Quantity, TypeInfo


def check_integer_param(val):
    data = util.get_data(val)
    if not isinstance(data, numbers.Number) or int(data) != data:
        raise Exception("Expected integer, but got: " + util.format_error_value(data))
    return data


def check_number_param(val):
    data = util.get_data(val)
    if not isinstance(data, numbers.Number):
        raise Exception("Expected number, got: " + util.format_error_value(data))
    return data


def check_number_or_quantity_param(val):
    data = util.get_data(util.val_data_converted(val))
    if isinstance(data, FP_Quantity):
        return data
    return check_number_param(data)


def check_boolean_param(val):
    data = util.get_data(val)
    if data is True or data is False:
        return data
    raise Exception("Expected boolean, got: " + util.format_error_value(data))


def check_string_param(val):
    data = util.get_data(val)
    if not isinstance(data, str):
        raise Exception("Expected string, but got: " + util.format_error_value(data))
    return data


def do_eval(ctx, parentData, node):
    node_type = node["type"]

    if node_type in evaluators:
        evaluator = evaluators.get(node_type)
        return evaluator(ctx, parentData, node)

    raise Exception("No " + node_type + " evaluator ")


def doInvoke(ctx, fn_name, data, raw_params):
    invocation_registry = {
        **base_invocation_registry,
        **(ctx["userInvocationTable"] or {}),
    }

    if isinstance(fn_name, list) and len(fn_name) == 1:
        fn_name = fn_name[0]

    if not isinstance(fn_name, str) or fn_name not in invocation_registry:
        raise Exception("Not implemented: " + str(fn_name))

    invocation = invocation_registry[fn_name]

    if "nullable_input" in invocation and (
        util.is_nullable(data) or len(data) == 1 and util.get_data(data[0]) is None
    ):
        return []

    if "variadic" in invocation:
        tp = invocation["variadic"]
        raw_params_list = raw_params if isinstance(raw_params, list) else []
        thisValue = ctx["$this"] if "$this" in ctx else ctx["dataRoot"]
        params = [make_param(ctx, thisValue, tp, pr) for pr in raw_params_list]
        res = invocation["fn"](ctx, util.arraify(data), *params)
        return util.arraify(res)

    if "arity" not in invocation:
        if raw_params is None or util.is_empty(raw_params):
            res = invocation["fn"](ctx, util.arraify(data))
            return util.arraify(res)

        raise Exception(fn_name + " expects no params")

    if invocation["fn"].__name__ == "trace_fn" and raw_params is not None:
        raw_params = raw_params[:1]

    paramsNumber = 0
    if isinstance(raw_params, list):
        paramsNumber = len(raw_params)

    if paramsNumber not in invocation["arity"]:
        raise Exception(fn_name + " wrong arity: got " + str(paramsNumber))

    params = []
    argTypes = invocation["arity"][paramsNumber]

    thisValue = ctx["$this"] if "$this" in ctx else ctx["dataRoot"]
    for i in range(0, paramsNumber):
        tp = argTypes[i]
        pr = raw_params[i]
        params.append(make_param(ctx, thisValue, tp, pr))

    params.insert(0, data)
    params.insert(0, ctx)

    if "nullable" in invocation:
        if any(util.is_nullable(x) for x in params):
            return []

    res = invocation["fn"](*params)

    return util.arraify(res)


def type_specifier(ctx, parent_data, node):
    identifiers = node["text"].replace("`", "").split(".")
    namespace = None
    name = None

    if len(identifiers) == 2:
        namespace, name = identifiers
    elif len(identifiers) == 1:
        (name,) = identifiers
    else:
        raise Exception(f"Expected TypeSpecifier node, got {node}")

    return TypeInfo(name=name, namespace=namespace)


param_check_table = {
    "Integer": check_integer_param,
    "Number": check_number_param,
    "NumberOrQuantity": check_number_or_quantity_param,
    "Boolean": check_boolean_param,
    "String": check_string_param,
}


def make_param(ctx, parentData, node_type, param):
    if node_type == "Expr":

        def func(data):
            ctx["$this"] = util.arraify(data)
            return do_eval(ctx, ctx["$this"], param)

        return func

    if node_type == "AnyAtRoot":
        ctx["$this"] = ctx["$this"] if "$this" in ctx else ctx["dataRoot"]
        return do_eval(ctx, ctx["$this"], param)

    if node_type == "Identifier":
        if param["type"] == "TermExpression":
            return param["text"]

        raise Exception("Expected identifier node, got " + json.dumps(param))

    if node_type == "TypeSpecifier":
        return type_specifier(ctx, parentData, param)

    ctx["$this"] = parentData
    res = do_eval(ctx, parentData, param)

    if node_type == "Any":
        return res

    if isinstance(node_type, list):
        if len(res) == 0:
            return []
        else:
            node_type = node_type[0]

    if len(res) > 1:
        raise Exception(
            "Unexpected collection"
            + util.format_error_value([util.get_data(item) for item in res])
            + "; expected singleton of type "
            + node_type
        )

    if len(res) == 0 or util.get_data(res[0]) is None:
        return []

    if node_type not in param_check_table:
        raise Exception("Implement me for " + node_type)

    check = param_check_table[node_type]

    return check(res[0])


def infix_invoke(ctx, fn_name, data, raw_params):
    invocation_registry = {
        **base_invocation_registry,
        **(ctx["userInvocationTable"] or {}),
    }
    if fn_name not in invocation_registry or "fn" not in invocation_registry[fn_name]:
        raise Exception("Not implemented " + fn_name)

    invocation = invocation_registry[fn_name]
    paramsNumber = len(raw_params)

    if paramsNumber != 2:
        raise Exception("Infix invoke should have arity 2")

    argTypes = invocation["arity"][paramsNumber]

    if argTypes is not None:
        params = [ctx]

        for i in range(0, paramsNumber):
            argType = argTypes[i]
            rawParam = raw_params[i]
            params.append(make_param(ctx, data, argType, rawParam))

        if "nullable" in invocation:
            if any(util.is_nullable(x) for x in params):
                return []

        res = invocation["fn"](*params)
        return util.arraify(res)

    print(fn_name + " wrong arity: got " + paramsNumber)
    return []
