#!/usr/bin/env python3
"""
Registry Server (single-file)

Purpose:
- Serves a list of active subscribers for the MQTT-to-HTTP gateway.
- The gateway periodically calls:
    GET /api/subscriptions
  and receives a JSON array of subscriber objects.

Data source:
- Subscribers are loaded from a local JSON file (SUBSCRIBERS_FILE).

Expected subscriber JSON structure:
[
  { "topic_filter": "home/#", "target_url": "https://<CLOUD_HOST>/ingest" },
  { "topic_filter": "home/room1/telemetry", "target_url": "https://<ANOTHER_HOST>/endpoint" }
]
"""

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any


# ---------------------------------------------------------
# CONFIGURATION (edit these values before running)
# ---------------------------------------------------------

HOST = "0.0.0.0"
PORT = 8000

# Path to the JSON file that contains the subscriber list
SUBSCRIBERS_FILE = "subscribers.json"


# ---------------------------------------------------------
# HTTP HANDLER
# ---------------------------------------------------------

class RegistryHandler(BaseHTTPRequestHandler):
    """HTTP handler for the registry API."""

    def _send_json(self, obj: Any, status: int = 200) -> None:
        data = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        """
        GET /api/subscriptions
        - Returns JSON list from SUBSCRIBERS_FILE
        - If file does not exist -> returns empty list []
        """
        if self.path.startswith("/api/subscriptions"):
            if not os.path.exists(SUBSCRIBERS_FILE):
                # Debug output (commented out by request):
                # print("[Registry] subscribers.json not found, returning empty list.")
                self._send_json([])
                return

            try:
                with open(SUBSCRIBERS_FILE, "r", encoding="utf-8") as f:
                    subscribers = json.load(f)
            except Exception:
                # Debug output (commented out by request):
                # print("[Registry] Error reading subscribers file.")
                self._send_json([], status=500)
                return

            # Debug output (commented out by request):
            # print(f"[Registry] Returning {len(subscribers)} subscriber(s).")

            self._send_json(subscribers)
            return

        self.send_response(404)
        self.end_headers()

    def log_message(self, format: str, *args: Any) -> None:
        """Suppress default request logging to keep terminal output clean."""
        return


# ---------------------------------------------------------
# MAIN
# ---------------------------------------------------------

def main() -> None:
    server_address = (HOST, PORT)
    httpd = HTTPServer(server_address, RegistryHandler)

    # Debug output (commented out by request):
    # print(f"[Registry] Running on http://{HOST}:{PORT}/api/subscriptions")
    # print(f"[Registry] Using file: {os.path.abspath(SUBSCRIBERS_FILE)}")

    httpd.serve_forever()


if __name__ == "__main__":
    main()
