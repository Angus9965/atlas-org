from .models import Inspection


def list_inspections(records: list[Inspection]) -> list[Inspection]:
    return list(records)
