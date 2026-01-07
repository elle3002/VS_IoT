#include <WiFi.h>
#include <PubSubClient.h>
#include "DHT.h"

/*
  ESP32 DHT11 MQTT Publisher (single sketch)

  - Connects to WiFi
  - Connects to an MQTT broker
  - Reads temperature/humidity from a DHT11 sensor periodically
  - Publishes JSON payload to an MQTT topic
*/

// ---------------------------------------------------------
// CONFIGURATION (edit these values before flashing)
// ---------------------------------------------------------

// ---------- WiFi ----------
const char* WIFI_SSID     = "<WIFI_SSID>";
const char* WIFI_PASSWORD = "<WIFI_PASSWORD>";

// ---------- MQTT ----------
const char* MQTT_SERVER     = "<MQTT_BROKER_HOST_OR_IP>"; // e.g. "192.168.0.10" or "raspberrypi.local"
const uint16_t MQTT_PORT    = 1883;
const char* MQTT_CLIENT_ID  = "esp32_dht11_1";            // base client id (random suffix is appended)
const char* MQTT_TOPIC      = "home/room1/telemetry";     // publish topic

// ---------- DHT11 ----------
#define DHTPIN  21     // GPIO pin connected to DHT11 DATA
#define DHTTYPE DHT11

// ---------- Publish Interval ----------
const unsigned long PUBLISH_INTERVAL_MS = 120000; // 2 minutes
unsigned long lastPublish = 0;

// ---------------------------------------------------------
// GLOBALS
// ---------------------------------------------------------

DHT dht(DHTPIN, DHTTYPE);

WiFiClient espClient;
PubSubClient mqttClient(espClient);

// ---------------------------------------------------------
// WIFI
// ---------------------------------------------------------

void setupWifi() {
  // Debug logs (commented out by request):
  // Serial.print("Connecting to WiFi: ");
  // Serial.println(WIFI_SSID);

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    // Serial.print(".");
  }

  // Serial.println();
  // Serial.print("WiFi connected, IP: ");
  // Serial.println(WiFi.localIP());
}

// ---------------------------------------------------------
// MQTT
// ---------------------------------------------------------

void reconnectMqtt() {
  while (!mqttClient.connected()) {
    // Serial.print("Connecting to MQTT broker... ");

    // Make client id slightly unique per boot
    String clientId = MQTT_CLIENT_ID;
    clientId += String(random(0xFFFF), HEX);

    if (mqttClient.connect(clientId.c_str())) {
      // Serial.println("connected.");
      // Currently publisher-only; no subscribe required here
    } else {
      // Serial.print("failed, rc=");
      // Serial.print(mqttClient.state());
      // Serial.println(" -> retry in 5 seconds");
      delay(5000);
    }
  }
}

// ---------------------------------------------------------
// SETUP / LOOP
// ---------------------------------------------------------

void setup() {
  Serial.begin(115200);
  delay(2000);

  // Serial.println("Starting DHT11 + MQTT Publisher...");

  dht.begin();
  setupWifi();

  mqttClient.setServer(MQTT_SERVER, MQTT_PORT);

  // Initial connect
  reconnectMqtt();
}

void loop() {
  // Check WiFi connection
  if (WiFi.status() != WL_CONNECTED) {
    // Serial.println("WiFi disconnected, trying to reconnect...");
    setupWifi();
  }

  // Keep MQTT connection
  if (!mqttClient.connected()) {
    reconnectMqtt();
  }
  mqttClient.loop();

  const unsigned long now = millis();
  if (now - lastPublish >= PUBLISH_INTERVAL_MS) {
    lastPublish = now;

    // Read sensor values
    const float humidity = dht.readHumidity();
    const float temperature = dht.readTemperature(); // °C

    if (isnan(humidity) || isnan(temperature)) {
      // Serial.println("Error: invalid DHT11 reading, sending status message...");

      // Send an error status message to still test communication
      char payload[128];
      snprintf(payload, sizeof(payload),
               "{\"status\":\"error\",\"sensor\":\"dht11\",\"message\":\"read_failed\"}");

      const boolean ok = mqttClient.publish(MQTT_TOPIC, payload);

      // Serial.print("MQTT publish (Error-Status): ");
      // Serial.println(ok ? "OK" : "FAILED");
      return;
    }

    // Build JSON payload:
    // { "sensor": "dht11", "temperature": 23.5, "humidity": 45.2 }
    char payload[256];
    snprintf(payload, sizeof(payload),
             "{\"sensor\":\"dht11\",\"temperature\":%.2f,\"humidity\":%.2f}",
             temperature, humidity);

    // Serial.print("Publishing MQTT message: ");
    // Serial.println(payload);

    const boolean ok = mqttClient.publish(MQTT_TOPIC, payload);

    // Serial.print("MQTT publish: ");
    // Serial.println(ok ? "OK" : "FAILED");
  }
}
