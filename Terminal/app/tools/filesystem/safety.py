"""
Filesystem Security, Protected Paths, and Canonical Path Resolution
"""

import os
from pathlib import Path
from typing import List, Optional
from app.security.guard import SecurityGuard


class PathSafety:
    """Enforces protected path boundaries across Windows and Linux."""

    def __init__(self, protected_paths: Optional[List[str]] = None):
        paths = protected_paths or SecurityGuard.get_protected_paths()
        self.protected_paths = [
            os.path.normpath(p).lower()
            for p in paths
        ]

    def resolve_path(self, target_path: str, cwd: Optional[str] = None) -> Path:
        """Resolve a path to its absolute, canonical form."""
        p = Path(os.path.expanduser(str(target_path)))
        if not p.is_absolute():
            base = Path(cwd) if cwd else Path.cwd()
            p = base / p
        return p.resolve()

    def is_protected(self, path: Path) -> bool:
        """Check if target path falls within protected system directories."""
        norm_str = str(path).lower().replace("\\", "/")
        norm_str_no_drive = norm_str[2:] if len(norm_str) >= 2 and norm_str[1] == ":" else norm_str

        for protected in self.protected_paths:
            prot_norm = protected.replace("\\", "/")
            prot_no_drive = prot_norm[2:] if len(prot_norm) >= 2 and prot_norm[1] == ":" else prot_norm
            if (
                norm_str == prot_norm
                or norm_str.startswith(prot_norm + "/")
                or norm_str_no_drive == prot_no_drive
                or norm_str_no_drive.startswith(prot_no_drive + "/")
            ):
                return True
        return False

    def check_safe_write(self, target_path: str, cwd: Optional[str] = None) -> Path:
        """Validate that a path is safe for modification/deletion."""
        resolved = self.resolve_path(target_path, cwd)
        if self.is_protected(resolved):
            raise PermissionError(f"Modification of protected system path '{resolved}' is blocked by security policy.")
        return resolved
