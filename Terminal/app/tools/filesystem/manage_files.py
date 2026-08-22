"""
File Management Tool (Copy, Move, Rename, Delete)
"""

import os
from pathlib import Path
import shutil
from typing import Any, Dict, Optional
from app.models.tools import PermissionLevel, ToolExecutionResult
from app.tools.base import BaseTool
from app.tools.filesystem.safety import PathSafety


class ManageFilesTool(BaseTool):
    """Tool to copy, move, rename, or safely delete files and directories."""

    name = "file_manage"
    description = "Perform file operations: 'copy', 'move', 'rename', or 'delete' on files and directories."
    category = "filesystem"
    permission_level = PermissionLevel.LEVEL_2_APPROVAL_REQUIRED  # Level 2 by default due to deletion/moving

    def __init__(self, safety: Optional[PathSafety] = None):
        self.safety = safety or PathSafety()

    def get_parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "operation": {
                    "type": "string",
                    "description": "Operation to perform: 'copy', 'move', 'rename', or 'delete'",
                    "enum": ["copy", "move", "rename", "delete"],
                },
                "source_path": {
                    "type": "string",
                    "description": "Path to the source file or directory",
                },
                "destination_path": {
                    "type": "string",
                    "description": "Path to the destination (required for copy, move, and rename)",
                },
            },
            "required": ["operation", "source_path"],
            "additionalProperties": False,
        }

    def _run(
        self,
        operation: str,
        source_path: str,
        destination_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        op = operation.lower().strip()
        src = self.safety.check_safe_write(source_path)

        if not src.exists():
            raise FileNotFoundError(f"Source '{src}' does not exist.")

        if op == "delete":
            if src.is_dir():
                shutil.rmtree(src)
            else:
                src.unlink()
            return {"operation": "delete", "target": str(src), "status": "deleted"}

        if not destination_path:
            raise ValueError(f"Destination path is required for operation '{op}'.")

        dst = self.safety.check_safe_write(destination_path)

        if op == "copy":
            if src.is_dir():
                shutil.copytree(src, dst, dirs_exist_ok=True)
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
            return {"operation": "copy", "source": str(src), "destination": str(dst), "status": "copied"}

        elif op in ("move", "rename"):
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(src, dst)
            return {"operation": op, "source": str(src), "destination": str(dst), "status": "moved"}

        else:
            raise ValueError(f"Unsupported operation '{operation}'. Choose from: copy, move, rename, delete.")
