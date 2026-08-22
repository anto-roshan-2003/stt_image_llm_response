"""
File Writing Tool with Safety Checks and Directory Auto-Creation
"""

from pathlib import Path
from typing import Any, Dict, Optional
from app.models.tools import PermissionLevel
from app.tools.base import BaseTool
from app.tools.filesystem.safety import PathSafety


class WriteFileTool(BaseTool):
    """Tool to create or overwrite text files safely."""

    name = "file_write"
    description = "Create a new text file or overwrite an existing file with provided content."
    category = "filesystem"
    permission_level = PermissionLevel.LEVEL_1_LOW_RISK

    def __init__(self, safety: Optional[PathSafety] = None):
        self.safety = safety or PathSafety()

    def get_parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Absolute or relative path of the file to create or overwrite",
                },
                "content": {
                    "type": "string",
                    "description": "The exact text content to write to the file",
                },
                "overwrite": {
                    "type": "boolean",
                    "description": "Whether to overwrite if file already exists (default: true)",
                    "default": True,
                },
            },
            "required": ["file_path", "content"],
            "additionalProperties": False,
        }

    def _run(
        self,
        file_path: str,
        content: str,
        overwrite: bool = True,
    ) -> Dict[str, Any]:
        resolved = self.safety.check_safe_write(file_path)

        if resolved.exists() and not overwrite:
            raise FileExistsError(f"File '{resolved}' already exists and overwrite is set to False.")

        # Ensure parent directories exist
        resolved.parent.mkdir(parents=True, exist_ok=True)

        with open(resolved, "w", encoding="utf-8") as f:
            f.write(content)

        return {
            "file_path": str(resolved),
            "bytes_written": len(content.encode("utf-8")),
            "lines_written": len(content.splitlines()),
            "status": "success",
        }
