import os
import logging
import numpy as np
import soundfile as sf
from io import BytesIO
from transformers import Wav2Vec2Processor
from openvino import Core

from config import Config

logger = logging.getLogger(__name__)

class AudioProcessor:
    def __init__(self, model_dir: str):
        self.model_dir = model_dir
        self.processor = None
        self.compiled_model = None
        self.infer_request = None
        self.sample_rate = Config.AUDIO_SAMPLE_RATE
        
        try:
            self._load_model()
        except Exception as e:
            logger.error(f"Failed to load OpenVINO model from {model_dir}: {e}")
            raise

    def _load_model(self):
        logger.info(f"Loading Wav2Vec2 model from {self.model_dir}...")
        
        processor_path = os.path.join(self.model_dir, "processor")
        if not os.path.exists(processor_path):
             raise FileNotFoundError(f"Processor directory not found at {processor_path}")

        self.processor = Wav2Vec2Processor.from_pretrained(processor_path)

        xml_file = None
        for f in os.listdir(self.model_dir):
            if f.endswith(".xml"):
                xml_file = os.path.join(self.model_dir, f)
                break
        
        if not xml_file:
            raise FileNotFoundError("OpenVINO .xml model not found in model directory")

        ie = Core()
        model = ie.read_model(model=xml_file)
        self.compiled_model = ie.compile_model(model, "CPU")
        self.infer_request = self.compiled_model.create_infer_request()
        
        self.input_name = model.inputs[0].any_name
        self.output_name = model.outputs[0].any_name
        logger.info("Model loaded successfully.")

    def process(self, audio_bytes: bytes) -> str:
        """
        Transcribes raw WAV audio bytes.
        """
        try:
            audio_io = BytesIO(audio_bytes)
            # soundfile can read from file-like objects
            audio, samplerate = sf.read(audio_io, dtype="float32")
            
            # Resample if necessary (Wav2Vec2 usually expects 16kHz)
            if samplerate != self.sample_rate:
                logger.warning(f"Audio samplerate is {samplerate}, expected {self.sample_rate}. Transcription accuracy may undergo degradation.")
                # implementing resampling here would require scipy or similar, for now just warning
            
            if len(audio.shape) > 1:
                audio = audio.mean(axis=1) # Convert stereo to mono

            return self._infer(audio)
        except Exception as e:
            logger.error(f"Error processing audio: {e}")
            return ""

    def _infer(self, audio: np.ndarray) -> str:
        inputs = self.processor(
            audio,
            sampling_rate=self.sample_rate,
            return_tensors="np",
            padding=True
        )

        self.infer_request.infer(
            inputs={self.input_name: inputs.input_values}
        )

        logits = self.infer_request.get_tensor(self.output_name).data
        predicted_ids = np.argmax(logits, axis=-1)
        transcription = self.processor.batch_decode(predicted_ids)

        text = transcription[0]
        logger.info(f"Transcribed text: {text}")
        return text
