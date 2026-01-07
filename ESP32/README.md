# ESP32 DHT11 MQTT Publisher (send_data.ino)

Dieses Arduino/ESP32-Sketch liest Temperatur & Luftfeuchtigkeit von einem DHT11 aus und published die Daten periodisch als JSON auf ein MQTT Topic.

## Funktionsweise

1. ESP32 verbindet sich mit dem WLAN.
2. ESP32 verbindet sich mit dem MQTT Broker.
3. Alle `PUBLISH_INTERVAL_MS` Millisekunden:
   - Sensorwerte werden gelesen.
   - Wenn ungültig: es wird ein Error-Status JSON gesendet.
   - Wenn gültig: es wird ein JSON mit `temperature` und `humidity` gesendet.

## MQTT Payload

Erfolgsfall:
```json
{"sensor":"dht11","temperature":23.50,"humidity":45.20}
