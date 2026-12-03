from fhirpathpy.engine.invocations.constants import constants, systemtime
from fhirpathpy.engine.nodes import FP_Date, FP_DateTime, FP_Time


def now(ctx, data):
    if not constants.now:
        constants.now = FP_DateTime.build_in_local_timezone(systemtime.now(), 7)
    return constants.now


def today(ctx, data):
    if not constants.today:
        now = systemtime.now()
        constants.today = FP_Date(now.date().isoformat())
    return constants.today


def timeOfDay(ctx, data):
    if not constants.timeOfDay:
        now = systemtime.now()
        constants.timeOfDay = FP_Time(now.time().isoformat(timespec="milliseconds"))
    return constants.timeOfDay
