"""
Filesystem Security, Protected Paths, and Canonical Path Resolution across Windows, Linux, and macOS
"""

import os
from pathlib import Path
from typing import List, Optional
from app.platform.detect import get_platform_info
from app.security.guard import SecurityGuard


class PathSafety:
    """Enforces protected path boundaries across Windows, Linux, and macOS."""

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

    def is_sip_blocked(self, path: Path) -> bool:
        """Check if target path is specifically protected by macOS System Integrity Protection."""
        info = get_platform_info()
        if info.os_family != "macos" or info.sip_enabled is False:
            return False

        norm_str = str(path).replace("\\", "/")
        norm_no_drive = norm_str[2:] if len(norm_str) >= 2 and norm_str[1] == ":" else norm_str

        sip_roots = ["/System", "/bin", "/sbin", "/usr/bin", "/usr/sbin"]
        for sr in sip_roots:
            if (
                norm_str == sr
                or norm_str.startswith(sr + "/")
                or norm_no_drive == sr
                or norm_no_drive.startswith(sr + "/")
            ):
                return True
        return False

    def check_safe_write(self, target_path: str, cwd: Optional[str] = None) -> Path:
        """Validate that a path is safe for modification/deletion."""
        resolved = self.resolve_path(target_path, cwd)
        if self.is_sip_blocked(resolved):
            raise PermissionError(f"Modification of path '{resolved}' is blocked by System Integrity Protection (SIP). Sudo will not override SIP.")
        if self.is_protected(resolved):
            raise PermissionError(f"Modification of protected system path '{resolved}' is blocked by security policy.")
        return resolved
