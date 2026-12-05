"""Tests for the offline honeypot importer."""

import json
import sqlite3
import tempfile
import unittest
from contextlib import closing, redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from oasis.cli import main
from oasis.honeypot import import_events, summarize_events

_CONNECTION = {
    "timestamp": "2026-11-28T08:01:12Z",
    "type": "connection",
    "ip": "203.0.113.5",
    "source_port": 51432,
}


class HoneypotImportTests(unittest.TestCase):
    def setUp(self):
        location = self.enterContext(tempfile.TemporaryDirectory())
        self.events = Path(location) / "events.jsonl"
        self.database = Path(location) / "honey.db"

    def test_normalizes_deduplicates_and_keeps_only_metadata(self):
        attempt = {
            **_CONNECTION,
            "type": "auth_attempt",
            "attempt_n": 1,
            "username": "fixture-user",
            "password": "fixture-input",
            "error": "fixture error message",
            "client_version": "fixture banner",
        }
        rows = [
            _CONNECTION,
            {**_CONNECTION, "timestamp": "2026-11-28T09:01:12+01:00"},
            attempt,
            {**attempt, "password": "another fixture input"},
            {**attempt, "attempt_n": 2},
        ]
        self.events.write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")

        self.assertEqual(
            import_events(self.events, self.database),
            {
                "inserted": 3,
                "duplicates": 2,
                "malformed": 0,
            },
        )
        self.assertEqual(
            import_events(self.events, self.database),
            {
                "inserted": 0,
                "duplicates": 5,
                "malformed": 0,
            },
        )
        self.assertEqual(summarize_events(self.database), [{"ip": "203.0.113.5", "count": 3}])
        with closing(sqlite3.connect(self.database)) as database:
            cursor = database.execute("SELECT * FROM honeypot_events")
            self.assertEqual(
                [column[0] for column in cursor.description],
                [
                    "event_key",
                    "timestamp",
                    "event_type",
                    "ip",
                    "source_port",
                    "attempt_n",
                ],
            )
            self.assertTrue(all(row[1] == "2026-11-28T08:01:12+00:00" for row in cursor))
        self.assertNotIn(b"fixture", self.database.read_bytes())

    def test_skips_malformed_and_oversized_lines_then_resumes(self):
        invalid = [
            b"{",
            b"[]",
            b"\xff",
            json.dumps({**_CONNECTION, "timestamp": "2026-11-28T08:01:12"}).encode(),
            json.dumps({**_CONNECTION, "source_port": True}).encode(),
            json.dumps({**_CONNECTION, "ip": "fe80::1%fixture-input"}).encode(),
            json.dumps({**_CONNECTION, "attempt_n": 2**63}).encode(),
            b"x" * (130 * 1024),
        ]
        self.events.write_bytes(b"\n".join([*invalid, b" ", json.dumps(_CONNECTION).encode()]))
        self.assertEqual(
            import_events(self.events, self.database),
            {
                "inserted": 1,
                "duplicates": 0,
                "malformed": len(invalid),
            },
        )

    def test_cli_imports_and_summarizes_a_new_database(self):
        self.events.write_text(json.dumps(_CONNECTION), encoding="utf-8")
        with redirect_stdout(StringIO()) as output:
            self.assertEqual(main(["honeypot", "import", str(self.events), str(self.database)]), 0)
        self.assertEqual(json.loads(output.getvalue())["inserted"], 1)

        with redirect_stdout(StringIO()) as output:
            self.assertEqual(main(["honeypot", "summary", str(self.database)]), 0)
        self.assertEqual(json.loads(output.getvalue()), [{"ip": "203.0.113.5", "count": 1}])

    def test_rejects_same_file_and_does_not_create_database_when_input_is_missing(self):
        self.events.write_text(json.dumps(_CONNECTION), encoding="utf-8")
        with self.assertRaises(ValueError):
            import_events(self.events, self.events)
        self.assertEqual(json.loads(self.events.read_text(encoding="utf-8")), _CONNECTION)
        with redirect_stderr(StringIO()) as error:
            self.assertEqual(main(["honeypot", "summary", str(self.database)]), 1)
        self.assertIn("oasis honeypot:", error.getvalue())
        with self.assertRaises(FileNotFoundError):
            import_events(self.events.with_name("missing.jsonl"), self.database)
        self.assertFalse(self.database.exists())
