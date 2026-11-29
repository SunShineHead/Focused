"""Import defensive honeypot event metadata from a local JSONL file."""

import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from ipaddress import ip_address
from pathlib import Path
from typing import BinaryIO, Iterator, NamedTuple, TypedDict

_EVENT_TYPES = frozenset({"connection", "auth_attempt", "error", "unexpected_error"})
_MAX_LINE_BYTES = 64 * 1024

_CREATE_TABLE = """
    CREATE TABLE IF NOT EXISTS honeypot_events (
        event_key TEXT PRIMARY KEY,
        timestamp TEXT NOT NULL,
        event_type TEXT NOT NULL,
        ip TEXT NOT NULL,
        source_port INTEGER,
        attempt_n INTEGER
    )
"""
_INSERT_EVENT = """
    INSERT INTO honeypot_events (
        event_key, timestamp, event_type, ip, source_port, attempt_n
    ) VALUES (?, ?, ?, ?, ?, ?)
    ON CONFLICT (event_key) DO NOTHING
"""


class _Event(NamedTuple):
    timestamp: str
    event_type: str
    ip: str
    source_port: int | None
    attempt_n: int | None


class ImportCounts(TypedDict):
    inserted: int
    duplicates: int
    malformed: int


class IpCount(TypedDict):
    ip: str
    count: int


def _records(source: BinaryIO) -> Iterator[bytes | None]:
    """Yield nonempty records, or None for a line over the size limit."""
    while chunk := source.readline(_MAX_LINE_BYTES + 1):
        if len(chunk) > _MAX_LINE_BYTES:
            while chunk and not chunk.endswith(b"\n"):
                chunk = source.readline(_MAX_LINE_BYTES + 1)
            yield None
        elif record := chunk.strip():
            yield record


def _optional_int(value: object, low: int, high: int) -> int | None:
    if value is None:
        return None
    if type(value) is not int or not low <= value <= high:
        raise ValueError("Invalid event number")
    return value


def _decode_event(record: bytes) -> _Event:
    event = json.loads(record.decode("utf-8"))
    if not isinstance(event, dict):
        raise ValueError("Expected a JSON object")

    event_type = event.get("type")
    if not isinstance(event_type, str) or event_type not in _EVENT_TYPES:
        raise ValueError("Unknown event type")

    timestamp = event.get("timestamp")
    if not isinstance(timestamp, str):
        raise ValueError("Missing timestamp")
    recorded_at = datetime.fromisoformat(timestamp)
    if recorded_at.tzinfo is None:
        raise ValueError("Timestamp requires an offset")

    address = event.get("ip")
    if not isinstance(address, str) or "%" in address:
        raise ValueError("Expected an unscoped IP address")
    return _Event(
        recorded_at.astimezone(timezone.utc).isoformat(),
        event_type,
        str(ip_address(address)),
        _optional_int(event.get("source_port"), 1, 65535),
        _optional_int(event.get("attempt_n"), 1, 2**31 - 1),
    )


def import_events(events_path: Path, database_path: Path) -> ImportCounts:
    """Import event metadata atomically and tally duplicates and invalid records."""
    if events_path.resolve() == database_path.resolve() or (
        database_path.exists() and events_path.samefile(database_path)
    ):
        raise ValueError("The event file and database must be different files.")

    counts: ImportCounts = {"inserted": 0, "duplicates": 0, "malformed": 0}
    with events_path.open("rb") as source, closing(sqlite3.connect(database_path)) as database:
        with database:
            database.execute("BEGIN")
            database.execute(_CREATE_TABLE)
            for record in _records(source):
                if record is None:
                    counts["malformed"] += 1
                    continue
                try:
                    event = _decode_event(record)
                except (ValueError, OverflowError, RecursionError):
                    counts["malformed"] += 1
                    continue
                metadata = json.dumps(event, separators=(",", ":")).encode("utf-8")
                event_key = hashlib.sha256(metadata).hexdigest()
                inserted = database.execute(_INSERT_EVENT, (event_key, *event)).rowcount
                counts["inserted" if inserted else "duplicates"] += 1
    return counts


def summarize_events(database_path: Path) -> list[IpCount]:
    """Return event counts by source IP from the existing database."""
    uri = database_path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as database:
        rows = database.execute(
            "SELECT ip, COUNT(*) FROM honeypot_events GROUP BY ip ORDER BY COUNT(*) DESC, ip"
        )
        return [{"ip": ip, "count": count} for ip, count in rows]
