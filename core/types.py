from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any

@dataclass
class PipelineInput:
    """
    Represents the decoded content from a single MQTT message.
    """
    text: Optional[str] = None
    audio_bytes: Optional[bytes] = None
    image_bytes: Optional[bytes] = None
    timestamp: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class PipelineOutput:
    """
    Represents the final processed output ready for LLM or publishing.
    """
    transcribed_text: Optional[str] = None
    image_description: Optional[str] = None
    original_text: Optional[str] = None
    llm_response: Optional[str] = None
    processing_time_ms: float = 0.0
