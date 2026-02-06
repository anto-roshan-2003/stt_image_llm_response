import struct
import logging
from typing import Optional
from core.types import PipelineInput

logger = logging.getLogger(__name__)

class TLVDecoder:
    """
    Decodes TLV (Type-Length-Value) binary payloads.
    Supported Types:
    - 0x01: Text (UTF-8)
    - 0x02: Audio (Raw Bytes)
    - 0x03: Image (Raw Bytes)
    - 0x04: Metadata (Timestamp - uint64 big endian)
    """

    TYPE_TEXT = 0x01
    TYPE_AUDIO = 0x02
    TYPE_IMAGE = 0x03
    TYPE_TIMESTAMP = 0x04

    def decode(self, payload: bytes) -> PipelineInput:
        """
        Parses a raw byte array into a PipelineInput object.
        """
        result = PipelineInput()
        offset = 0
        total_len = len(payload)

        while offset < total_len:
            # Need at least 1 byte for Type and 4 bytes for Length = 5 bytes
            if offset + 5 > total_len:
                logger.warning(f"Truncated TLV header at offset {offset}. Remaining: {total_len - offset}")
                break

            # Parse Type (1 byte) and Length (4 bytes, Big Endian)
            tlv_type = payload[offset]
            length = struct.unpack(">I", payload[offset + 1 : offset + 5])[0]
            
            offset += 5

            if offset + length > total_len:
                logger.error(f"TLV payload length overflow. Type: {tlv_type}, Length: {length}, Remaining: {total_len - offset}")
                break

            value = payload[offset : offset + length]
            offset += length

            try:
                self._handle_tlv(result, tlv_type, value)
            except Exception as e:
                logger.error(f"Error handling TLV Type {tlv_type}: {e}")

        return result

    def _handle_tlv(self, result: PipelineInput, tlv_type: int, value: bytes):
        if tlv_type == self.TYPE_TEXT:
            result.text = value.decode("utf-8")
        elif tlv_type == self.TYPE_AUDIO:
            result.audio_bytes = value
        elif tlv_type == self.TYPE_IMAGE:
            result.image_bytes = value
        elif tlv_type == self.TYPE_TIMESTAMP:
            # 8 bytes for uint64 timestamp
            if len(value) >= 8:
                 result.timestamp = struct.unpack(">Q", value[:8])[0]
            else:
                logger.warning("Timestamp TLV value too short")
        else:
            logger.debug(f"Unknown TLV type: {tlv_type}")
