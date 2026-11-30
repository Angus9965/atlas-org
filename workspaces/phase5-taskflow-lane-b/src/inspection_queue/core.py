from .models import Inspection, STATUSES


# Explicit severity ranks; names must not be inferred lexically.
SEVERITY_RANKS = {
    "critical": 4,
    "high": 3,
    "medium": 2,
    "low": 1,
}


def _validate_records(records: list[Inspection]) -> None:
    seen_ids = set()
    for record in records:
        if record.severity not in SEVERITY_RANKS:
            raise ValueError(f"unknown inspection severity: {record.severity}")
        if record.status not in STATUSES:
            raise ValueError(f"unknown inspection status: {record.status}")
        if record.id in seen_ids:
            raise ValueError(f"duplicate inspection id: {record.id}")
        seen_ids.add(record.id)


def list_inspections(
    records: list[Inspection],
    min_severity: str | None = None,
    status: str | None = None,
) -> list[Inspection]:
    """Return the validated selection shared by list, summary, and export."""
    if min_severity is not None and min_severity not in SEVERITY_RANKS:
        raise ValueError(f"unknown minimum severity: {min_severity}")
    if status is not None and status not in STATUSES:
        raise ValueError(f"unknown status filter: {status}")

    selected = list(records)
    _validate_records(selected)

    if min_severity is None and status is None:
        return selected

    if min_severity is not None:
        minimum_rank = SEVERITY_RANKS[min_severity]
        selected = [
            record
            for record in selected
            if SEVERITY_RANKS[record.severity] >= minimum_rank
        ]
    if status is not None:
        selected = [record for record in selected if record.status == status]

    return sorted(
        selected,
        key=lambda record: SEVERITY_RANKS[record.severity],
        reverse=True,
    )


def summarize_inspections(
    records: list[Inspection],
    min_severity: str | None = None,
    status: str | None = None,
) -> dict:
    """Summarize the same validated, filtered population returned by list."""
    selected = list_inspections(records, min_severity=min_severity, status=status)
    severity = {name: 0 for name in SEVERITY_RANKS}
    statuses = {name: 0 for name in STATUSES}
    for record in selected:
        severity[record.severity] += 1
        statuses[record.status] += 1
    return {
        "total": len(selected),
        "severity": severity,
        "status": statuses,
    }
