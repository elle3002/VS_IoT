# IoT Cloud Dashboard (static HTML)

Dieses Dashboard zeigt IoT-Messwerte (Temperatur/Luftfeuchte) als Charts + Tabelle.
Es ruft dazu Daten von einem Cloud-Backend ab.

## Voraussetzungen

Ein Backend, das folgendes bereitstellt:
- `GET /records?range=1d|3d|1w|2w|4w`

Antwort: JSON-Array von Records, z.B.
```json
[
  {
    "topic": "home/room1/telemetry",
    "received_at": "2026-01-07T12:34:56.789Z",
    "data": { "temperature": 23.5, "humidity": 45.1 }
  }
]
