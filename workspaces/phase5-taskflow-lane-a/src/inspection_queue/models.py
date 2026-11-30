from dataclasses import dataclass

SEVERITIES = ("low", "medium", "high", "critical")
STATUSES = ("open", "closed")


@dataclass(frozen=True)
class Inspection:
    id: str
    title: str
    severity: str
    status: str = "open"
    note: str = ""

    def __post_init__(self) -> None:
        if not self.id or not self.id.strip():
            raise ValueError("id is required")
        if not self.title or not self.title.strip():
            raise ValueError("title is required")
        if self.severity not in SEVERITIES:
            raise ValueError(f"severity must be one of {SEVERITIES}")
        if self.status not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}")

    @classmethod
    def from_dict(cls, value: dict) -> "Inspection":
        return cls(
            id=str(value["id"]),
            title=str(value["title"]),
            severity=str(value["severity"]),
            status=str(value.get("status", "open")),
            note=str(value.get("note", "")),
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "severity": self.severity,
            "status": self.status,
            "note": self.note,
        }
