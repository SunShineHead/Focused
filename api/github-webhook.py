"""Receive signed GitHub deliveries for SunShineHead/Focused."""

import hmac
import json
import os
from http.server import BaseHTTPRequestHandler


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        self.send_response(self.process_delivery())
        self.end_headers()

    def process_delivery(self):  # noqa: C901
        secret = os.environ.get("GITHUB_WEBHOOK_SECRET")
        if not secret:
            return 503
        try:
            length = int(self.headers["Content-Length"])
        except (ValueError, TypeError):
            return 400
        if not 0 < length <= 4_000_000:
            return 413

        body = self.rfile.read(length)
        expected = b"sha256=" + hmac.digest(secret.encode(), body, "sha256").hex().encode()
        supplied = self.headers.get("X-Hub-Signature-256", "").encode()
        if not hmac.compare_digest(expected, supplied):
            return 403
        try:
            payload = json.loads(body)
        except (ValueError, UnicodeError, RecursionError):
            return 400
        if not isinstance(payload, dict):
            return 400
        repository = payload.get("repository")
        if not isinstance(repository, dict) or repository.get("full_name") != "SunShineHead/Focused":
            return 403

        event = self.headers.get("X-GitHub-Event")
        if event == "push":
            print(json.dumps({"event": "push", "ref": payload.get("ref"), "after": payload.get("after")}), flush=True)
        return 204
