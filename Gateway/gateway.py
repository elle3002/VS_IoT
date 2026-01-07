#!/usr/bin/env python3
"""
MQTT-to-HTTP Gateway (single-file)

- Subscribes to MQTT topics
- Periodically fetches active subscribers from a registry endpoint
- Forwards matching MQTT messages via HTTP POST to subscriber target URLs
"""

import json
import logging
import threading
import time
from datetime import datetime
from typing import Any, Dict, List

import paho.mqtt.client as mqtt
import requests

# ---------------------------------------------------------
# CONFIGURATION (edit these values before running)
# ---------------------------------------------------------

# Local MQTT broker (e.g. Mosquitto on Raspberry Pi)
MQTT_BROKER_HOST = "localhost"             # e.g. "localhost" or "<MQTT_BROKER_HOST>"
MQTT_BROKER_PORT = 1883
MQTT_CLIENT_ID = "raspi_gateway_1"
MQTT_SUBSCRIBE_TOPIC = "home/#"            # subscribe pattern for incoming data

# Registry server (placeholder)
# Must return a JSON array of subscribers (see README for structure)
REGISTRY_URL = "http://<REGISTRY_HOST>:<REGISTRY_PORT>/api/subscriptions"
REGISTRY_REFRESH_INTERVAL_SECONDS = 300    # how often subscribers are refreshed

# HTTP timeout for requests to registry and subscribers
HTTP_TIMEOUT_SECONDS = 5

# Logging level: DEBUG, INFO, WARNING, ERROR
LOG_LEVEL = logging.INFO

# ---------------------------------------------------------
# LOGGING
# ---------------------------------------------------------

logging.basicConfig(
    level=LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(message)s",
)

logger = logging.getLogger("gateway")

# ---------------------------------------------------------
# GLOBAL SUBSCRIBER LIST
# ---------------------------------------------------------
# Expected registry response: list of dicts with keys:
# - topic_filter: e.g. "home/#" or "home/room1/telemetry"
# - target_url  : e.g. "https://<CLOUD_HOST>/ingest"
SUBSCRIBERS: List[Dict[str, Any]] = []
SUBSCRIBERS_LOCK = threading.Lock()


# ---------------------------------------------------------
# HELPERS
# ---------------------------------------------------------

def match_topic(topic: str, topic_filter: str) -> bool:
    """
    Simple topic matching:
    - Exact match
    - Prefix match when filter ends with '#'
      Example: "home/#" matches "home/room1/telemetry"
    """
    if topic_filter == topic:
        return True

    if topic_filter.endswith("#"):
        prefix = topic_filter[:-1]
        return topic.startswith(prefix)

    return False


def refresh_subscribers_loop() -> None:
    """
    Background thread:
    Periodically fetches active subscribers from the registry.
    If the registry is unreachable, the current subscriber list remains unchanged.
    """
    global SUBSCRIBERS

    while True:
        try:
            logger.info("Fetching subscribers from registry: %s", REGISTRY_URL)
            resp = requests.get(REGISTRY_URL, timeout=HTTP_TIMEOUT_SECONDS)

            if resp.status_code == 200:
                data = resp.json()

                if not isinstance(data, list):
                    logger.warning("Registry response is not a JSON array, ignoring: %s", data)
                else:
                    with SUBSCRIBERS_LOCK:
                        SUBSCRIBERS = data
                    logger.info("Registry updated: %d subscriber(s) loaded.", len(SUBSCRIBERS))
            else:
                logger.warning(
                    "Registry returned HTTP %s, keeping current subscriber list.",
                    resp.status_code,
                )

        except requests.RequestException as exc:
            logger.warning(
                "Registry not reachable (%s), keeping current subscriber list.",
                exc,
            )

        time.sleep(REGISTRY_REFRESH_INTERVAL_SECONDS)


def forward_to_subscribers(topic: str, payload: bytes) -> None:
    """
    Called for each incoming MQTT message.
    Finds matching subscribers and sends HTTP POST to their target_url.
    """
    payload_str = payload.decode("utf-8", errors="replace")
    try:
        payload_json: Any = json.loads(payload_str)
    except json.JSONDecodeError:
        payload_json = {"raw": payload_str}

    body = {
        "topic": topic,
        "data": payload_json,
        "received_at": datetime.utcnow().isoformat() + "Z",
    }

    with SUBSCRIBERS_LOCK:
        subscribers_snapshot = list(SUBSCRIBERS)

    if not subscribers_snapshot:
        logger.info("No subscribers registered; message is dropped locally.")
        return

    for sub in subscribers_snapshot:
        topic_filter = sub.get("topic_filter")
        target_url = sub.get("target_url")

        if not topic_filter or not target_url:
            continue

        if not match_topic(topic, topic_filter):
            continue

        try:
            logger.info("Forwarding message to: %s (filter: %s)", target_url, topic_filter)
            resp = requests.post(
                target_url,
                json=body,
                timeout=HTTP_TIMEOUT_SECONDS,
            )

            if 200 <= resp.status_code < 300:
                logger.info("Successfully sent to %s (HTTP %s).", target_url, resp.status_code)
            else:
                logger.warning("Subscriber %s returned HTTP %s.", target_url, resp.status_code)

        except requests.RequestException as exc:
            logger.warning("Error sending to subscriber %s: %s", target_url, exc)


# ---------------------------------------------------------
# MQTT CALLBACKS
# ---------------------------------------------------------

def on_connect(client: mqtt.Client, userdata: Any, flags: Dict[str, Any], rc: int) -> None:
    if rc == 0:
        logger.info("Connected to MQTT broker (%s:%d).", MQTT_BROKER_HOST, MQTT_BROKER_PORT)
        logger.info("Subscribing to topic: %s", MQTT_SUBSCRIBE_TOPIC)
        client.subscribe(MQTT_SUBSCRIBE_TOPIC)
    else:
        logger.error("MQTT connection failed, rc=%s", rc)


def on_message(client: mqtt.Client, userdata: Any, msg: mqtt.MQTTMessage) -> None:
    # Debug-style log (payload may contain sensitive data):
    # logger.info(
    #     "MQTT message received - Topic: %s Payload: %s",
    #     msg.topic,
    #     msg.payload.decode("utf-8", errors="replace"),
    # )

    forward_to_subscribers(msg.topic, msg.payload)


def on_disconnect(client: mqtt.Client, userdata: Any, rc: int) -> None:
    logger.warning("MQTT disconnected (rc=%s). Client will attempt reconnect internally.", rc)


# ---------------------------------------------------------
# MAIN
# ---------------------------------------------------------

def main() -> None:
    thread = threading.Thread(target=refresh_subscribers_loop, daemon=True)
    thread.start()

    client = mqtt.Client(client_id=MQTT_CLIENT_ID, clean_session=True)
    client.on_connect = on_connect
    client.on_message = on_message
    client.on_disconnect = on_disconnect

    logger.info("Connecting to MQTT broker %s:%d ...", MQTT_BROKER_HOST, MQTT_BROKER_PORT)
    client.connect(MQTT_BROKER_HOST, MQTT_BROKER_PORT, keepalive=60)

    client.loop_forever()


if __name__ == "__main__":
    main()
