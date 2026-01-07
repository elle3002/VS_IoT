# Registry Server (single script)

Dieser kleine HTTP-Server liefert dem MQTT-Gateway eine Liste von Subscribern.
Das Gateway ruft regelmäßig `GET /api/subscriptions` ab.

## Endpoint

- `GET /api/subscriptions`

Antwort:
- Wenn `subscribers.json` nicht existiert: `[]`
- Sonst: Inhalt der Datei als JSON

## subscribers.json Format

Lege eine Datei `subscribers.json` neben das Script:

```json
[
  { "topic_filter": "home/#", "target_url": "https://<CLOUD_HOST>/ingest" },
  { "topic_filter": "home/room1/telemetry", "target_url": "https://<ANOTHER_HOST>/endpoint" }
]
