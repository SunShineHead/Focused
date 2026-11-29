"""OASIS CLI entry point."""

import argparse
import json
import logging
import sqlite3
import sys
from collections.abc import Sequence
from importlib.metadata import version
from pathlib import Path

from oasis.core import status
from oasis.honeypot import import_events, summarize_events


def main(argv: Sequence[str] | None = None) -> int:
    """Report OASIS status or process offline honeypot event logs."""
    parser = argparse.ArgumentParser(
        prog="oasis", description="Report OASIS status or process offline honeypot events."
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {version('oasis')}")
    commands = parser.add_subparsers(dest="command")
    honeypot = commands.add_parser("honeypot", help="Process local honeypot event logs.")
    actions = honeypot.add_subparsers(dest="action", required=True)

    importer = actions.add_parser("import", help="Import event metadata from JSON Lines.")
    importer.add_argument("events", type=Path, help="Path to the source JSONL file.")
    importer.add_argument("database", type=Path, help="Path to the SQLite database.")

    summary = actions.add_parser("summary", help="Count imported events by source IP.")
    summary.add_argument("database", type=Path, help="Path to the existing SQLite database.")
    args = parser.parse_args(argv)

    if args.command == "honeypot":
        try:
            if args.action == "import":
                result = import_events(args.events, args.database)
            else:
                result = summarize_events(args.database)
        except (OSError, ValueError, sqlite3.Error) as exc:
            print(f"oasis honeypot: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(result))
        return 0

    logging.basicConfig(level=logging.INFO)
    print(status()["status"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
