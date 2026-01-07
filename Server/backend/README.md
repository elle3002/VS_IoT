# IoT Cloud Backend (Flask + PostgreSQL)

Dieses Backend nimmt Telemetrie über HTTP entgegen und speichert sie in PostgreSQL.
Es stellt außerdem einen Query-Endpunkt bereit, der Rohdaten (1 Tag) oder stündliche
Durchschnittswerte (>= 3 Tage) liefert – passend für das Dashboard.

## Endpoints

- `GET /health`  
  → `{ "ok": true }`

- `POST /ingest`  
  Erwartet JSON:
  ```json
  {
    "topic": "home/room1/telemetry",
    "data": { "sensor": "dht11", "temperature": 23.5, "humidity": 45.2 },
    "received_at": "2026-01-07T12:34:56.789Z"
  }
