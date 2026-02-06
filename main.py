import logging
from config import Config
from utils.logging_setup import setup_logging
from infra.mqtt_client import MqttClientWrapper
from core.pipeline import PipelineOrchestrator
import time
from concurrent.futures import ThreadPoolExecutor

# Setup Logging
setup_logging()
logger = logging.getLogger("Main")

def main():
    logger.info("Initializing Multimodal AI Pipeline...")
    
    # Validate Config
    try:
        Config.validate()
    except EnvironmentError as e:
        logger.critical(str(e))
        return

    # Initialize Pipeline
    try:
        pipeline = PipelineOrchestrator(
            model_dir=Config.MODEL_DIR, 
            vision_model_path=Config.VISION_MODEL,
            llm_base_url=Config.OLLAMA_URL,
            llm_vision_model=Config.LLM_VISION_MODEL,
            llm_reasoning_model=Config.LLM_REASONING_MODEL,
            system_prompt=Config.SYSTEM_PROMPT
        )
    except Exception as e:
        logger.critical(f"Failed to initialize pipeline: {e}")
        return

    # Thread Pool for processing
    executor = ThreadPoolExecutor(max_workers=3)

    # Processing Task
    def process_and_publish(payload: bytes):
        try:
            response = pipeline.process_message(payload)
            if response:
                mqtt_client.publish(response)
        except Exception as e:
            logger.error(f"Error in pipeline processing: {e}")

    # Callback Wrapper
    def on_message(payload: bytes):
        # Submit task to executor to keep MQTT loop unblocked
        executor.submit(process_and_publish, payload)

    # Initialize MQTT
    mqtt_client = MqttClientWrapper(
        broker=Config.MQTT_BROKER,
        port=Config.MQTT_PORT,
        sub_topic=Config.SUBSCRIBER_TOPIC,
        pub_topic=Config.PUBLISHER_TOPIC,
        on_message_callback=on_message
    )

    try:
        mqtt_client.start()
        logger.info("System is running. Press Ctrl+C to stop.")
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        mqtt_client.stop()
        executor.shutdown(wait=False)

if __name__ == "__main__":
    main()