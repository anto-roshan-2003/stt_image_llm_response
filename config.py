import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Config:
    # MQTT Configuration
    MQTT_BROKER = os.getenv("MQTT_BROKER")
    MQTT_PORT = int(os.getenv("MQTT_PORT", 1883))
    SUBSCRIBER_TOPIC = os.getenv("SUBSCRIBER_TOPIC")
    PUBLISHER_TOPIC = os.getenv("PUBLISHER_TOPIC")
    
    # Audio Processing
    MODEL_DIR = os.getenv("MODEL_DIR", "wav2vec2")
    VISION_MODEL = os.getenv("VISION_MODEL", "yolov8n.pt")
    AUDIO_SAMPLE_RATE = int(os.getenv("AUDIO_SAMPLE_RATE", 16000))
    
    # LLM Configuration

    OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
    LLM_VISION_MODEL = os.getenv("LLM_VISION_MODEL", "llava")
    LLM_REASONING_MODEL = os.getenv("LLM_REASONING_MODEL", "llama2")
    ENABLE_EMBEDDINGS = os.getenv("ENABLE_EMBEDDINGS", "false").lower() == "true"
    
    # System Prompts
    SYSTEM_PROMPT = os.getenv("SYSTEM_PROMPT", "You are an AI assistant on smart glasses. Be concise, helpful, and direct.")

    @classmethod
    def validate(cls):
        """
        Ensure critical environment variables are set.
        """
        required_vars = ["MQTT_BROKER", "SUBSCRIBER_TOPIC", "PUBLISHER_TOPIC"]
        missing = [var for var in required_vars if not getattr(cls, var)]
        if missing:
            raise EnvironmentError(f"Missing required environment variables: {', '.join(missing)}")
