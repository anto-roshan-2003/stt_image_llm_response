import requests
import json
import logging
import os

logger = logging.getLogger(__name__)

class OllamaClient:
    def __init__(self, base_url: str, model: str):
        self.base_url = base_url
        self.model = model

    def generate(self, prompt: str, model: str = None, images: list = None) -> str:
        """
        Calls the Ollama API to generate a response.
        """
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": model if model else self.model,
            "prompt": prompt,
            "stream": False
        }
        if images:
            payload["images"] = images
        
        try:
            logger.info(f"Sending request to Ollama ({payload['model']})...")
            response = requests.post(url, json=payload, timeout=120)
            response.raise_for_status()
            
            data = response.json()
            response_text = data.get("response", "")
            logger.info("Received response from Ollama.")
            return response_text
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Error communicating with Ollama: {e}")
            return "Error: Could not process request with local LLM."

    def get_embedding(self, text: str) -> list:
        """
        Generates embeddings for the given text using Ollama.
        """
        url = f"{self.base_url}/api/embeddings"
        payload = {
            "model": self.model,
            "prompt": text
        }
        
        try:
            response = requests.post(url, json=payload, timeout=30)
            response.raise_for_status()
            data = response.json()
            return data.get("embedding", [])
        except Exception as e:
            logger.error(f"Error generating embedding: {e}")
            return []
