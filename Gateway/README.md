# MQTT-to-HTTP Gateway (single script)

Dieses Python-Skript subscribed MQTT Topics und leitet eingehende Nachrichten per HTTP POST an registrierte Subscriber weiter.

## Wie es funktioniert

1. Das Skript verbindet sich mit einem MQTT Broker und subscribed `MQTT_SUBSCRIBE_TOPIC` (z.B. `home/#`).
2. Parallel fragt ein Hintergrund-Thread regelmäßig `REGISTRY_URL` ab und lädt eine Liste von Subscribern.
3. Für jede MQTT Nachricht wird geprüft, welche Subscriber-Filter passen, und an deren `target_url` wird ein HTTP POST gesendet.

## Registry Format

`REGISTRY_URL` muss ein JSON-Array liefern, z.B.:

```json
[
  { "topic_filter": "home/#", "target_url": "https://<CLOUD_HOST>/ingest" },
  { "topic_filter": "home/room1/telemetry", "target_url": "https://<ANOTHER_HOST>/endpoint" }
]
