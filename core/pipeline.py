import base64
import logging
import time
import os
from core.tlv_decoder import TLVDecoder
from core.types import PipelineOutput
from processors.audio_processor import AudioProcessor
from processors.image_processor import ImageProcessor
from processors.text_processor import TextProcessor
from infra.llm_client import OllamaClient

logger = logging.getLogger(__name__)

class PipelineOrchestrator:
    def __init__(self, model_dir: str, vision_model_path: str, llm_base_url: str, llm_vision_model: str, llm_reasoning_model: str, system_prompt: str):
        self.decoder = TLVDecoder()
        
        # Initialize Processors
        self.audio_processor = AudioProcessor(model_dir)
        self.image_processor = ImageProcessor(vision_model_path)
        self.text_processor = TextProcessor()
        
        # Initialize LLM
        # Default model is the reasoning model, but we can override
        self.llm_client = OllamaClient(base_url=llm_base_url, model=llm_reasoning_model)
        self.vision_llm_model = llm_vision_model
        self.reasoning_llm_model = llm_reasoning_model
        self.system_prompt = system_prompt

    def process_message(self, payload: bytes) -> str:
        """
        Main entry point for processing a raw MQTT payload.
        Returns the final response string to be published.
        """
        start_time = time.time()
        
        # 1. Decode
        inputs = self.decoder.decode(payload)
        logger.info(f"Decoded inputs - Text: {bool(inputs.text)}, Audio: {bool(inputs.audio_bytes)}, Image: {bool(inputs.image_bytes)}")

        # 2. Process Modalities
        transcribed_text = ""
        if inputs.audio_bytes:
            transcribed_text = self.audio_processor.process(inputs.audio_bytes)

        yolo_output = ""
        llava_output = ""
        
        if inputs.image_bytes:
            # A. YOLOv8
            yolo_output = self.image_processor.process(inputs.image_bytes)
            
            # B. LLaVA
            try:
                image_b64 = base64.b64encode(inputs.image_bytes).decode('utf-8')
                logger.info(f"Calling LLaVA ({self.vision_llm_model}) for image description...")
                llava_output = self.llm_client.generate(
                    prompt="Describe this image concisely.", 
                    model=self.vision_llm_model, 
                    images=[image_b64]
                )
                logger.info(f"LLaVA Description: {llava_output}")
            except Exception as e:
                logger.error(f"Failed to run LLaVA: {e}")
                llava_output = "Image description unavailable."
            
        original_text = ""
        if inputs.text:
            original_text = self.text_processor.process(inputs.text)

        # Embeddings Integration
        from config import Config
        if Config.ENABLE_EMBEDDINGS:
            logger.info("Generating embeddings for inputs...")
            if original_text:
                text_emb = self.llm_client.get_embedding(original_text)
                logger.info(f"Generated text embedding (dim: {len(text_emb)})")
            if llava_output:
                img_emb = self.llm_client.get_embedding(llava_output)
                logger.info(f"Generated image description embedding (dim: {len(img_emb)})")
            
        # 3. Construct Prompt
        
        # Check if we have any valid input to process
        if not original_text and not transcribed_text and not yolo_output and not llava_output:
            logger.warning("No valid input content found to prompt LLM.")
            return "Error: No input content detected."

        # Strict Prompt Template
        prompt_template = """You are a conversational AI assistant on smart glasses.

Instructions:
- Respond in natural, spoken language.
- Do NOT use technical terms like “object detection” or “visual observation”.
- Do NOT list facts or bullet points.
- Do NOT mention uncertainty unless it is important.
- Speak as if you are explaining what you see to a person wearing the glasses.
- Be concise, calm, and human.

Internal context (do not mention directly):
- What the user said (speech-to-text): {AUDIO_TEXT}
- Confirmed detections: {YOLO_OUTPUT}
- Image understanding: {LLAVA_OUTPUT}

User request:
{AUDIO_TEXT}

Provide a natural conversational response."""

        # Determine effective user query for the template
        # The template uses {AUDIO_TEXT} for both "What user said" and "User request"
        # We will use transcribed text if available, otherwise original text (typed) to ensure fallback
        effective_user_input = transcribed_text if transcribed_text else (original_text if original_text else "No speech detected.")

        full_prompt = prompt_template.format(
            AUDIO_TEXT=effective_user_input,
            YOLO_OUTPUT=yolo_output if yolo_output else "No detected objects.",
            LLAVA_OUTPUT=llava_output if llava_output else "No visual observation available."
        )
        
        # 4. Call LLM (Reasoning)
        logger.info(f"Calling Reasoning Model ({self.reasoning_llm_model})...")
        llm_response = self.llm_client.generate(full_prompt, model=self.reasoning_llm_model)
        
        # 5. Return Result
        processing_time = (time.time() - start_time) * 1000
        logger.info(f"Pipeline finished in {processing_time:.2f}ms")
        
        return llm_response

