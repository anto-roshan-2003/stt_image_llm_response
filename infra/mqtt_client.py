import paho.mqtt.client as mqtt
import logging
import time
from typing import Callable, Optional

logger = logging.getLogger(__name__)

class MqttClientWrapper:
    def __init__(self, broker: str, port: int, sub_topic: str, pub_topic: str, on_message_callback: Callable):
        self.broker = broker
        self.port = port
        self.sub_topic = sub_topic
        self.pub_topic = pub_topic
        self.on_message_callback = on_message_callback
        
        self.client = mqtt.Client(protocol=mqtt.MQTTv311)
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        self.client.on_disconnect = self.on_disconnect
        
        self.connected = False

    def on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            logger.info(f"Connected to MQTT Broker at {self.broker}:{self.port}")
            self.connected = True
            client.subscribe(self.sub_topic, qos=1)
            logger.info(f"Subscribed to {self.sub_topic}")
        else:
            logger.error(f"Failed to connect, return code {rc}")

    def on_message(self, client, userdata, msg):
        logger.debug(f"Received message on {msg.topic} with length {len(msg.payload)}")
        try:
            self.on_message_callback(msg.payload)
        except Exception as e:
            logger.error(f"Error in message callback: {e}")

    def on_disconnect(self, client, userdata, rc):
        self.connected = False
        logger.warning(f"Disconnected from MQTT Broker (rc={rc})")
        
    def start(self):
        logger.info("Starting MQTT client loop...")
        try:
            self.client.connect(self.broker, self.port, keepalive=60)
            self.client.loop_start()
        except Exception as e:
            logger.error(f"Failed to connect to MQTT broker: {e}")
            raise

    def stop(self):
        logger.info("Stopping MQTT client...")
        self.client.loop_stop()
        self.client.disconnect()

    def publish(self, message: str):
        if not self.connected:
            logger.warning("Attempted to publish while disconnected.")
            return

        try:
            info = self.client.publish(self.pub_topic, message, qos=1)
            info.wait_for_publish()
            logger.info(f"Published response to {self.pub_topic}")
        except Exception as e:
            logger.error(f"Failed to publish message: {e}")
