from fhirpathpy.engine import util


def intersect_fn(ctx, list_1, list_2):
    intersection = [obj for obj in list_1 if util.is_in(obj, list_2)]

    unique_intersection = []
    for obj in intersection:
        if not util.is_in(obj, unique_intersection):
            unique_intersection.append(obj)

    return unique_intersection
