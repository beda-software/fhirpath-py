from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any, Protocol, TypedDict, TypeVar, cast

from fhirpathpy.engine import do_eval
from fhirpathpy.engine.invocations.constants import constants
from fhirpathpy.engine.nodes import FP_Quantity, FP_Type, ResourceNode
from fhirpathpy.engine.util import (
    arraify,
    get_data,
    get_text,
    process_user_invocation_table,
    set_paths,
)
from fhirpathpy.parser import parse

__title__ = "fhirpathpy"
__version__ = "3.0.1"
__author__ = "beda.software"
__license__ = "MIT"
__copyright__ = "Copyright 2026 beda.software"

# Version synonym
VERSION = __version__

ResourceType = Mapping[str, Any]
ContextType = Mapping[str, Any] | None


class Model(TypedDict):
    choiceTypePaths: dict[str, list[str]]
    pathsDefinedElsewhere: dict[str, str]
    type2Parent: dict[str, str]
    path2Type: dict[str, str]


class Options(TypedDict, total=False):
    userInvocationTable: dict[str, Any]
    traceFn: Callable[[str, list], Any]
    returnRawData: bool


def apply_parsed_path(resource, parsedPath, context=None, model=None, options=None):
    constants.reset()
    dataRoot = arraify(resource)

    """
    do_eval takes a "ctx" object, and we store things in that as we parse, so we
    need to put user-provided variable data in a sub-object, ctx['vars'].
    Set up default standard variables, and allow override from the variables.
    However, we'll keep our own copy of dataRoot for internal processing.
    """
    vars = {"context": resource, "ucum": "http://unitsofmeasure.org"}
    vars.update(context or {})

    ctx = {
        "dataRoot": dataRoot,
        "vars": vars,
        "model": model,
        "userInvocationTable": process_user_invocation_table(
            (options or {}).get("userInvocationTable", {})
        ),
    }

    # Add trace callback if provided in options
    if options and "traceFn" in options:
        ctx["traceFn"] = options["traceFn"]

    node = do_eval(ctx, dataRoot, parsedPath["children"][0])

    # Unless returnRawData is set, unwrap ResourceNode values and return date/time and
    # Quantity values as text.

    if options and options.get("returnRawData", False):
        if isinstance(node, list):
            res = []
            # Filter out intenal representation of primitive extensions
            # even in this raw data mode (as they are not a part of the output)
            for item in node:
                if isinstance(item, ResourceNode):
                    if item.data is None and item._data is not None:
                        continue
                    if isinstance(item.data, dict):
                        keys = list(item.data.keys())
                        if keys == ["extension"]:
                            continue
                res.append(item)
            return res
        return node

    def visit(node):
        data = get_data(node)

        if isinstance(node, list):
            res = []
            for item in data:
                # Filter out intenal representation of primitive extensions
                if isinstance(item, ResourceNode) and item.data is None and item._data is not None:
                    continue
                i = visit(item)
                if isinstance(i, dict):
                    keys = list(i.keys())
                    if keys == ["extension"]:
                        continue
                res.append(i)
            return res

        if isinstance(data, dict) and not isinstance(data, FP_Type):
            return {key: visit(value) for key, value in data.items()}

        if isinstance(data, FP_Quantity):
            return data.asStr

        return get_text(data)

    return visit(node)


def evaluate(
    resource: ResourceType | list,
    path: str | dict,
    context: ContextType = None,
    model: Model | None = None,
    options: Options | None = None,
) -> list:
    """
    Evaluates the "path" FHIRPath expression on the given resource, using data
    from "context" for variables mentioned in the "path" expression.

    Parameters:
    resource (dict|list): FHIR resource, bundle as js object or array of resources This resource will be modified by this function to add type information.
    path (string): fhirpath expression, sample 'Patient.name.given'
    context (dict): a hash of variable name/value pairs.
    model (dict): The "model" data object specific to a domain, e.g. R4.

    Returns:
    int: Description of return value

    """
    if isinstance(path, dict):
        node = parse(path["expression"])
        if "base" in path:
            resource = ResourceNode.create_node(resource, path["base"])
    else:
        node = parse(path)

    return apply_parsed_path(resource, node, context or {}, model, options)


def compile(
    path: str, model: Model | None = None, options: Options | None = None
) -> Callable[[ResourceType, ContextType], list]:
    """
    Returns a function that takes a resource and an optional context hash (see
    "evaluate"), and returns the result of evaluating the given FHIRPath
    expression on that resource.  The advantage of this function over "evaluate"
    is that if you have multiple resources, the given FHIRPath expression will
    only be parsed once.

    Parameters:
    path (string) - the FHIRPath expression to be parsed.
    model (dict) - The "model" data object specific to a domain, e.g. R4.

    For example, you could pass in the result of require("fhirpath/fhir-context/r4")
    """
    return set_paths(apply_parsed_path, parsedPath=parse(path), model=model, options=options)


InputType = TypeVar("InputType")
OutputType = TypeVar("OutputType")
# Contravariant: a callable accepting a wider input type is a valid subtype.
_I_contra = TypeVar("_I_contra", contravariant=True)
# Covariant: a callable returning a narrower output type is a valid subtype.
# Sequence (read-only) is required here because list is invariant and rejects covariant TypeVars.
_O_co = TypeVar("_O_co", covariant=True)


class CompiledFirst(Protocol[_I_contra, _O_co]):
    def __call__(self, resource: _I_contra, context: ContextType = ...) -> _O_co | None: ...


class CompiledArray(Protocol[_I_contra, _O_co]):
    def __call__(self, resource: _I_contra, context: ContextType = ...) -> Sequence[_O_co]: ...


def compile_as_array(
    expression: str, input_type: type[InputType], output_type: type[OutputType]
) -> CompiledArray[InputType, OutputType]:
    path_fn = compile(expression)

    def fn(resource: Any, context: ContextType = None) -> Any:
        return _format_result(
            path_fn(_prepare_data(resource, input_type), context),
            output_type,
            is_array=True,
        )

    return cast(CompiledArray[InputType, OutputType], fn)


def compile_as_first(
    expression: str, input_type: type[InputType], output_type: type[OutputType]
) -> CompiledFirst[InputType, OutputType]:
    path_fn = compile(expression)

    def fn(resource: Any, context: ContextType = None) -> Any:
        return _format_result(
            path_fn(_prepare_data(resource, input_type), context),
            output_type,
            is_array=False,
        )

    return cast(CompiledFirst[InputType, OutputType], fn)


def _prepare_data(resource: Any, input_type: type[InputType]) -> ResourceType:
    if not isinstance(resource, input_type):
        raise Exception(
            f"Resource type is {type(resource).__name__}, expected {input_type.__name__}"
        )

    if isinstance(resource, dict):
        return resource

    if hasattr(resource, "model_dump"):
        return resource.model_dump()

    raise Exception(f"Don't know how to work with type {type(resource).__name__}")


def _format_result(result: list, output_type: type[OutputType], is_array=False) -> Any:
    result = [_format_item(item, output_type) for item in result]

    if is_array:
        return result

    if len(result) == 0:
        return None

    return result[0]


def _format_item(item: Any, output_type: type[OutputType]) -> OutputType:
    if hasattr(output_type, "model_validate"):
        return cast(Any, output_type).model_validate(item)

    if not isinstance(item, output_type):
        raise Exception(
            f"Expected result to be {output_type.__name__}, but got {type(item).__name__}"
        )

    return item
