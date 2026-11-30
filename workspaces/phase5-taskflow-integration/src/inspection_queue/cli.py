import argparse
import json
import os
from pathlib import Path
import re
import sys
import tempfile

from .core import list_inspections, summarize_inspections
from .models import Inspection, SEVERITIES, STATUSES
from .storage import load_inspections, save_inspections


MIN_SEVERITIES = ("critical", "high", "medium", "low")
HELP_DETAILS = (
    "Filters: --min-severity is inclusive (critical, high, medium, low); "
    "--status is exact; supplied filters combine with AND.\n"
    "Formats: list emits JSON Lines; summary emits one JSON object; "
    "export writes one JSON array.\n"
    "Exits: 0 for success or help; 2 for argument, input, or export errors."
)


class CliError(ValueError):
    pass


class CliArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("allow_abbrev", False)
        kwargs.setdefault("formatter_class", argparse.RawDescriptionHelpFormatter)
        super().__init__(*args, **kwargs)

    def error(self, message):
        if message == "the following arguments are required: command":
            raise CliError("a command is required: list, summary, or export")
        if message == "the following arguments are required: --output":
            raise CliError("export requires --output PATH")

        match = re.fullmatch(r"argument (--[a-z-]+): expected one argument", message)
        if match:
            raise CliError(f"{match.group(1)} requires a value")

        match = re.match(r"argument command: invalid choice: '([^']*)'", message)
        if match:
            raise CliError(f"unknown command: {match.group(1)}")

        if message.startswith("unrecognized arguments: "):
            raise CliError(message)

        raise CliError(message)


class StoreOnce(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        seen = getattr(namespace, "_seen_options", None)
        if seen is None:
            seen = set()
            setattr(namespace, "_seen_options", seen)
        if option_string in seen:
            raise CliError(f"{option_string} may be supplied only once")
        seen.add(option_string)
        setattr(namespace, self.dest, values)


def add_filter_arguments(command):
    command.add_argument(
        "--min-severity",
        action=StoreOnce,
        metavar="SEVERITY",
        help="inclusive minimum: critical, high, medium, or low",
    )
    command.add_argument(
        "--status",
        action=StoreOnce,
        metavar="STATUS",
        help="exact status: open or closed",
    )


def parser() -> argparse.ArgumentParser:
    result = CliArgumentParser(
        prog="inspection-queue",
        allow_abbrev=False,
        description="Inspect and export a synthetic inspection queue.",
        epilog=HELP_DETAILS,
    )
    result.add_argument(
        "--file",
        type=Path,
        default=Path("inspections.json"),
        action=StoreOnce,
    )
    commands = result.add_subparsers(dest="command", required=True)
    add = commands.add_parser(
        "add",
        allow_abbrev=False,
        description="Add an inspection.",
        epilog=HELP_DETAILS,
    )
    add.add_argument("id")
    add.add_argument("title")
    add.add_argument("--severity", choices=SEVERITIES, required=True)
    add.add_argument("--status", choices=STATUSES, default="open")
    add.add_argument("--note", default="")

    list_command = commands.add_parser(
        "list",
        allow_abbrev=False,
        description="List selected inspections as JSON Lines.",
        epilog=HELP_DETAILS,
    )
    add_filter_arguments(list_command)

    summary = commands.add_parser(
        "summary",
        allow_abbrev=False,
        description="Summarize selected inspections as one JSON object.",
        epilog=HELP_DETAILS,
    )
    add_filter_arguments(summary)

    export = commands.add_parser(
        "export",
        allow_abbrev=False,
        description="Export selected inspections as one JSON array.",
        epilog=HELP_DETAILS,
    )
    export.add_argument(
        "--output",
        required=True,
        action=StoreOnce,
        metavar="PATH",
    )
    add_filter_arguments(export)
    return result


def paths_collide(source: Path, destination: Path) -> bool:
    try:
        if source.resolve() == destination.resolve():
            return True
    except OSError:
        pass
    try:
        return os.path.samefile(source, destination)
    except OSError:
        return False


def validate_arguments(args) -> None:
    if args.command == "add":
        return
    if args.command == "export":
        if args.output == "":
            raise CliError("--output PATH must not be empty")
        output = Path(args.output)
        if paths_collide(args.file, output):
            raise CliError("export --output must differ from --file")
        args.output = output
    if args.min_severity is not None and args.min_severity not in MIN_SEVERITIES:
        raise CliError(
            f"invalid --min-severity '{args.min_severity}'; "
            "expected critical, high, medium, or low"
        )
    if args.status is not None and args.status not in STATUSES:
        raise CliError(
            f"invalid --status '{args.status}'; expected open or closed"
        )


def write_export(path: Path, records: list[Inspection]) -> None:
    descriptor = None
    temporary = None
    replaced = False
    operation = "parent creation"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)

        operation = "temporary creation"
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{path.name}.",
            suffix=".tmp",
            dir=path.parent,
        )
        temporary = Path(temporary_name)

        operation = "open"
        stream = os.fdopen(descriptor, "w", encoding="utf-8", newline="\n")
        descriptor = None
        with stream:
            operation = "serialization"
            json.dump(
                [record.to_dict() for record in records],
                stream,
                ensure_ascii=False,
                separators=(",", ":"),
            )
            operation = "write"
            stream.write("\n")
            operation = "flush"
            stream.flush()
            operation = "fsync"
            os.fsync(stream.fileno())
            operation = "close"

        operation = "replace"
        os.replace(temporary, path)
        replaced = True
    except (OSError, TypeError, ValueError) as exc:
        raise CliError(f"export {operation} failed: {exc}") from None
    finally:
        if descriptor is not None:
            try:
                os.close(descriptor)
            except OSError:
                pass
        if temporary is not None and not replaced:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass


def fail(message: str) -> int:
    single_line = str(message).replace("\r", " ").replace("\n", " ")
    sys.stderr.write(f"error: {single_line}\n")
    return 2


def configure_standard_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="strict", newline="\n")


def cli() -> int:
    configure_standard_streams()
    return main()


def main(argv: list[str] | None = None) -> int:
    try:
        args = parser().parse_args(argv)
        validate_arguments(args)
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
            selected = list_inspections(
                records,
                min_severity=args.min_severity,
                status=args.status,
            )
            output = "".join(
                json.dumps(
                    record.to_dict(),
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
                + "\n"
                for record in selected
            )
            sys.stdout.write(output)
            return 0

        if args.command == "summary":
            summary = summarize_inspections(
                records,
                min_severity=args.min_severity,
                status=args.status,
            )
            sys.stdout.write(
                json.dumps(summary, ensure_ascii=False, separators=(",", ":")) + "\n"
            )
            return 0

        if args.command == "export":
            selected = list_inspections(
                records,
                min_severity=args.min_severity,
                status=args.status,
            )
            write_export(args.output, selected)
            return 0

        raise CliError(f"unknown command: {args.command}")
    except CliError as exc:
        return fail(str(exc))
    except (OSError, TypeError, ValueError, KeyError) as exc:
        return fail(str(exc))


if __name__ == "__main__":
    raise SystemExit(cli())
