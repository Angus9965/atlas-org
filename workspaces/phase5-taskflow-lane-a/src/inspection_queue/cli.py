import argparse
import json
from pathlib import Path

from .core import list_inspections
from .models import Inspection, SEVERITIES, STATUSES
from .storage import load_inspections, save_inspections


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(prog="inspection-queue")
    result.add_argument("--file", type=Path, default=Path("inspections.json"))
    commands = result.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add")
    add.add_argument("id")
    add.add_argument("title")
    add.add_argument("--severity", choices=SEVERITIES, required=True)
    add.add_argument("--status", choices=STATUSES, default="open")
    add.add_argument("--note", default="")
    commands.add_parser("list")
    return result


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    records = load_inspections(args.file)
    if args.command == "add":
        record = Inspection(args.id, args.title, args.severity, args.status, args.note)
        if any(item.id == record.id for item in records):
            raise ValueError(f"duplicate inspection id: {record.id}")
        records.append(record)
        save_inspections(args.file, records)
        print(json.dumps(record.to_dict(), ensure_ascii=False))
        return 0
    if args.command == "list":
        for record in list_inspections(records):
            print(json.dumps(record.to_dict(), ensure_ascii=False))
        return 0
    raise ValueError(f"unsupported command: {args.command}")


if __name__ == "__main__":
    main()
