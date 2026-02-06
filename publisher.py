import argparse
import time
import struct
import logging
import io
import librosa
import soundfile as sf
import paho.mqtt.client as mqtt

from config import Config

# Logging setup for publisher
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("Publisher")

def tlv(t, v):
    return struct.pack(">BI", t, len(v)) + v

def publish_message(broker, port, topic, text=None, wav_path=None, image_path=None):
    try:
        client = mqtt.Client(client_id="test_publisher")
        client.connect(broker, port, keepalive=60)
        client.loop_start()
        
        # Prepare Payloads
        payloads = []
        
        # Text (0x01)
        if text:
            payloads.append(tlv(0x01, text.encode("utf-8")))
            logger.info(f"Added Text: {text}")

        # Audio (0x02)
        if wav_path:
            try:
                # Normalize to 16kHz Mono
                logger.info(f"Normalizing audio {wav_path} to 16kHz Mono...")
                y, sr = librosa.load(wav_path, sr=Config.AUDIO_SAMPLE_RATE, mono=True)
                
                # Convert back to WAV bytes
                buffer = io.BytesIO()
                sf.write(buffer, y, Config.AUDIO_SAMPLE_RATE, format='WAV')
                audio_bytes = buffer.getvalue()
                
                payloads.append(tlv(0x02, audio_bytes))
                logger.info(f"Added Audio: {wav_path} ({len(audio_bytes)} bytes after normalization)")
            except Exception as e:
                logger.error(f"Failed to process audio file: {e}")
                return

        # Image (0x03)
        if image_path:
            with open(image_path, "rb") as f:
                image_bytes = f.read()
            payloads.append(tlv(0x03, image_bytes))
            logger.info(f"Added Image: {image_path} ({len(image_bytes)} bytes)")

        # Timestamp (0x04)
        timestamp_bytes = struct.pack(">Q", int(time.time()))
        payloads.append(tlv(0x04, timestamp_bytes))

        # Combine
        full_payload = b"".join(payloads)
        
        logger.info(f"Publishing {len(full_payload)} bytes to {topic}...")
        info = client.publish(topic, full_payload, qos=1)
        info.wait_for_publish()
        logger.info("Published successfully.")

        time.sleep(1)
        client.loop_stop()
        client.disconnect()
        
    except Exception as e:
        logger.error(f"Failed to publish: {e}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Multimodal MQTT Publisher")
    parser.add_argument("--broker", default=Config.MQTT_BROKER, help="MQTT Broker URL")
    parser.add_argument("--port", type=int, default=Config.MQTT_PORT, help="MQTT Broker Port")
    parser.add_argument("--topic", default=Config.SUBSCRIBER_TOPIC, help="MQTT Topic")
    parser.add_argument("--text", help="Text to send")
    parser.add_argument("--wav", help="Path to WAV audio file")
    parser.add_argument("--image", help="Path to Image file")

    args = parser.parse_args()
    
    publish_message(args.broker, args.port, args.topic, args.text, args.wav, args.image)
