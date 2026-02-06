import logging

logger = logging.getLogger(__name__)

class TextProcessor:
    def process(self, text: str) -> str:
        """
        Normalizes and prepares text input.
        """
        if not text:
            return ""
        
        cleaned_text = text.strip()
        logger.debug(f"Processed text: {cleaned_text}")
        return cleaned_text
