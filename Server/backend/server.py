#!/usr/bin/env python3
"""
IoT Cloud Backend (Flask + PostgreSQL)

Endpoints:
- GET  /health
- POST /ingest
- GET  /records?range=1d|3d|1w|2w|4w[&topic=<topic>]

Data model:
- Stores raw ingested JSON into PostgreSQL (JSONB) plus extracted fields
- Supports querying either raw records (last 1 day) or hourly averages (>= 3 days)
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import psycopg2
import psycopg2.extras
from flask import Flask, jsonify, request

# ---------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------
# NOTE:
# - Defaults are placeholders so the script is safe to publish.
# - You can either edit these constants or override them via environment variables.
#
# Example ENV overrides:
#   DB_HOST=127.0.0.1 DB_NAME=iot DB_USER=iotuser DB_PASS=... python3 app.py

DB_HOST = os.getenv("DB_HOST", "<DB_HOST>")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "<DB_NAME>")
DB_USER = os.getenv("DB_USER", "<DB_USER>")
DB_PASS = os.getenv("DB_PASS", "<DB_PASSWORD>")  # placeholder; set a strong password in production

# CORS (for serving requests from your dashboard)
ALLOW_ORIGIN = os.getenv("ALLOW_ORIGIN", "*")

# Server bind
APP_HOST = os.getenv("APP_HOST", "0.0.0.0")
APP_PORT = int(os.getenv("APP_PORT", "8001"))

# Limits (protect the DB & API from huge responses)
DEFAULT_LIMIT = 20000

app = Flask(__name__)


# ---------------------------------------------------------
# DB HELPERS
# ---------------------------------------------------------

def db_conn():
    """Create a new PostgreSQL connection."""
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASS,
    )


def init_db() -> None:
    """Ensure telemetry table + indexes exist."""
    sql = """
    CREATE TABLE IF NOT EXISTS telemetry (
      id BIGSERIAL PRIMARY KEY,
      topic TEXT NOT NULL,
      sensor TEXT,
      temperature DOUBLE PRECISION,
      humidity DOUBLE PRECISION,
      received_at TIMESTAMPTZ NOT NULL,
      raw JSONB NOT NULL
    );

    CREATE INDEX IF NOT EXISTS idx_telemetry_received_at ON telemetry(received_at);
    CREATE INDEX IF NOT EXISTS idx_telemetry_topic_received_at ON telemetry(topic, received_at);
    """
    with db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()


def parse_iso_utc(dt_str: str) -> datetime:
    """
    Parse ISO-8601 timestamps.
    Accepts "Z" suffix and returns timezone-aware UTC datetime.
    """
    dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


# ---------------------------------------------------------
# CORS
# ---------------------------------------------------------

@app.after_request
def add_cors_headers(resp):
    resp.headers["Access-Control-Allow-Origin"] = ALLOW_ORIGIN
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
    resp.headers["Access-Control-Allow-Methods"] = "GET,POST,OPTIONS"
    return resp


# ---------------------------------------------------------
# ROUTES
# ---------------------------------------------------------

@app.get("/health")
def health():
    return jsonify({"ok": True})


@app.route("/ingest", methods=["POST", "OPTIONS"])
def ingest():
    """
    Ingest telemetry record.

    Expected JSON:
    {
      "topic": "home/room1/telemetry",
      "data": { "sensor": "dht11", "temperature": 23.5, "humidity": 45.2 },
      "received_at": "2026-01-07T12:34:56.789Z"
    }
    """
    if request.method == "OPTIONS":
        return ("", 204)

    payload = request.get_json(silent=True)
    if (
        not payload
        or "topic" not in payload
        or "data" not in payload
        or "received_at" not in payload
    ):
        return jsonify({"error": "Expected JSON with fields: topic, data, received_at"}), 400

    topic = payload["topic"]
    data = payload["data"]

    try:
        received_at = parse_iso_utc(payload["received_at"])
    except Exception:
        return jsonify(
            {"error": "received_at must be ISO-8601, e.g. 2025-11-15T19:12:21.123Z"}
        ), 400

    sensor = data.get("sensor")
    temperature = data.get("temperature")
    humidity = data.get("humidity")

    # Optional type checks
    if temperature is not None and not isinstance(temperature, (int, float)):
        return jsonify({"error": "data.temperature must be number or null"}), 400
    if humidity is not None and not isinstance(humidity, (int, float)):
        return jsonify({"error": "data.humidity must be number or null"}), 400

    # Store full payload as JSONB (raw)
    raw_json = json.dumps(payload)

    with db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO telemetry(topic, sensor, temperature, humidity, received_at, raw)
                VALUES (%s, %s, %s, %s, %s, %s::jsonb)
                """,
                (topic, sensor, temperature, humidity, received_at, raw_json),
            )
        conn.commit()

    return jsonify({"stored": True})


@app.get("/records")
def records():
    """
    GET /records?range=1d|3d|1w|2w|4w[&topic=<topic>]

    Behavior:
    - range=1d  -> returns raw ingested records (full payloads stored in JSONB)
    - otherwise -> returns hourly averages (AVG grouped by full hour + topic)

    Response:
    - Array of objects like:
      { "topic": "...", "data": {...}, "received_at": "...Z" }
    """
    range_key = request.args.get("range", "2w").strip().lower()
    topic_filter = request.args.get("topic", None)

    ranges = {
        "1d": {"days": 1, "mode": "raw", "limit": DEFAULT_LIMIT},
        "3d": {"days": 3, "mode": "hourly", "limit": DEFAULT_LIMIT},
        "1w": {"days": 7, "mode": "hourly", "limit": DEFAULT_LIMIT},
        "2w": {"days": 14, "mode": "hourly", "limit": DEFAULT_LIMIT},
        "4w": {"days": 28, "mode": "hourly", "limit": DEFAULT_LIMIT},
    }

    if range_key not in ranges:
        return jsonify({"error": "range must be one of: 1d, 3d, 1w, 2w, 4w"}), 400

    cfg = ranges[range_key]
    since = datetime.now(timezone.utc) - timedelta(days=cfg["days"])

    with db_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:

            if cfg["mode"] == "raw":
                # Raw: return stored raw payloads in chronological order
                if topic_filter:
                    cur.execute(
                        """
                        SELECT raw
                        FROM telemetry
                        WHERE received_at >= %s AND topic = %s
                        ORDER BY received_at ASC
                        LIMIT %s
                        """,
                        (since, topic_filter, cfg["limit"]),
                    )
                else:
                    cur.execute(
                        """
                        SELECT raw
                        FROM telemetry
                        WHERE received_at >= %s
                        ORDER BY received_at ASC
                        LIMIT %s
                        """,
                        (since, cfg["limit"]),
                    )

                rows = cur.fetchall()
                out: List[Dict[str, Any]] = []

                # JSONB can be returned as dict or string depending on psycopg2 config
                for r in rows:
                    raw = r["raw"]
                    if isinstance(raw, str):
                        try:
                            raw = json.loads(raw)
                        except Exception:
                            continue
                    if isinstance(raw, dict):
                        out.append(raw)

                return jsonify(out)

            # Hourly AVG: group by hour + topic
            if topic_filter:
                cur.execute(
                    """
                    SELECT
                      date_trunc('hour', received_at) AS hour,
                      topic AS topic,
                      AVG(temperature) AS avg_temp,
                      AVG(humidity) AS avg_hum
                    FROM telemetry
                    WHERE received_at >= %s AND topic = %s
                    GROUP BY hour, topic
                    ORDER BY hour ASC
                    LIMIT %s
                    """,
                    (since, topic_filter, cfg["limit"]),
                )
            else:
                cur.execute(
                    """
                    SELECT
                      date_trunc('hour', received_at) AS hour,
                      topic AS topic,
                      AVG(temperature) AS avg_temp,
                      AVG(humidity) AS avg_hum
                    FROM telemetry
                    WHERE received_at >= %s
                    GROUP BY hour, topic
                    ORDER BY hour ASC
                    LIMIT %s
                    """,
                    (since, cfg["limit"]),
                )

            rows = cur.fetchall()
            out: List[Dict[str, Any]] = []

            for r in rows:
                hour = r["hour"]
                if hour is None:
                    continue

                hour_utc = (
                    hour.astimezone(timezone.utc)
                    .isoformat()
                    .replace("+00:00", "Z")
                )

                out.append(
                    {
                        "topic": r["topic"],
                        "data": {
                            "sensor": "hour_avg",
                            "temperature": float(r["avg_temp"]) if r["avg_temp"] is not None else None,
                            "humidity": float(r["avg_hum"]) if r["avg_hum"] is not None else None,
                            "aggregation": "hour_avg",
                        },
                        "received_at": hour_utc,
                    }
                )

            return jsonify(out)


if __name__ == "__main__":
    init_db()
    app.run(host=APP_HOST, port=APP_PORT)
