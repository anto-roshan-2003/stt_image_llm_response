import logging
import io
from PIL import Image
from ultralytics import YOLO

logger = logging.getLogger(__name__)

class ImageProcessor:
    def __init__(self, model_path: str):
        self.model_path = model_path
        self.model = None
        try:
            logger.info(f"Loading YOLOv8 model from {model_path}...")
            # 'task=detect' for object detection
            self.model = YOLO(model_path, task='detect') 
            logger.info("YOLOv8 model loaded successfully.")
        except Exception as e:
            logger.error(f"Failed to load YOLOv8 model: {e}")
            self.model = None

    def process(self, image_bytes: bytes) -> str:
        """
        Processes raw image bytes using YOLOv8 and returns a textual description.
        """
        if not image_bytes:
            return ""
        
        if not self.model:
            logger.warning("Image processor called but model is not loaded.")
            return "Image received but processing unavailable."

        try:
            # Load image from bytes
            image = Image.open(io.BytesIO(image_bytes))
            
            # Run inference
            # verbose=False to reduce console noise
            results = self.model(image, verbose=False) 
            
            # Parse results
            detections = []
            result = results[0] # Single image
            
            # Iterate through boxes
            for box in result.boxes:
                class_id = int(box.cls[0])
                class_name = result.names[class_id]
                conf = float(box.conf[0])
                if conf > 0.4: # Confidence threshold
                    detections.append(class_name)
            
            if not detections:
                return "Image analyzed. No specific objects detected."
            
            # Aggregate counts suitable for LLM
            from collections import Counter
            counts = Counter(detections)
            descriptions = [f"{count} {name}{'s' if count > 1 else ''}" for name, count in counts.items()]
            description_text = "Detected objects: " + ", ".join(descriptions)
            
            logger.info(f"Image processing result: {description_text}")
            return description_text
            
        except Exception as e:
            logger.error(f"Error processing image: {e}")
            return "Error processing image."
