# IoT MQTT → Cloud → Dashboard

Dieses Projekt wurde im Rahmen eines Uni-Projekts an der **HTW Berlin** im Kurs **Verteilte Systeme** umgesetzt. Ziel war die exemplarische Umsetzung einer vollständigen IoT-Datenpipeline – vom Mikrocontroller bis zur Web-Visualisierung.

Das Projekt ist bewusst einfach gehalten und auf einen einzelnen Use Case zugeschnitten. Der Fokus lag auf der einmaligen, nachvollziehbaren Darstellung eines verteilten IoT-Systems, nicht auf Skalierbarkeit oder produktivem Einsatz.  
Für eine umfangreichere oder unternehmerische Anwendung wären zusätzliche Architektur-, Sicherheits- und Skalierungsmaßnahmen erforderlich.

## Überblick

Sensordaten werden lokal per MQTT übertragen, über ein Gateway sicher in die Cloud weitergeleitet, dort gespeichert und anschließend in einem Web-Dashboard visualisiert.

## Projektstruktur

```text
esp32-sensor/        ESP32 + DHT11 → MQTT Publisher
registry-server/    Liefert Subscriber-Konfiguration für das Gateway
gateway/             MQTT → HTTP Gateway (z. B. Raspberry Pi)
cloud-backend/       Flask API + PostgreSQL Speicherung & Aggregation
dashboard/           Statisches HTML Dashboard (Chart.js)
