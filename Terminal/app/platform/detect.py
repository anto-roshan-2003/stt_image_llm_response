"""
Cross-Platform Environment Detection Engine
"""

import os
import platform
import shutil
import sys
from typing import List, Optional
from app.models.state import PlatformInfo

_CACHED_PLATFORM_INFO: Optional[PlatformInfo] = None


def is_wsl() -> bool:
    """Detect if running inside Windows Subsystem for Linux (WSL)."""
    if sys.platform != "linux":
        return False
    try:
        if os.path.exists("/proc/version"):
            with open("/proc/version", "r", encoding="utf-8", errors="ignore") as f:
                content = f.read().lower()
                return "microsoft" in content or "wsl" in content
    except Exception:
        pass
    return False


def is_admin_or_root() -> bool:
    """Detect if current execution has root/administrator privileges."""
    if sys.platform == "win32":
        try:
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            return False
    else:
        try:
            return os.geteuid() == 0
        except Exception:
            return False


def detect_display_server() -> Optional[str]:
    """Detect active Linux display server (X11 or Wayland)."""
    if sys.platform == "win32":
        return None
    session_type = os.getenv("XDG_SESSION_TYPE", "").lower()
    if session_type == "wayland" or os.getenv("WAYLAND_DISPLAY"):
        return "wayland"
    if session_type == "x11" or os.getenv("DISPLAY"):
        return "x11"
    return "none"


def detect_package_managers(os_family: str) -> List[str]:
    """Detect available package managers on the host."""
    managers = []
    candidates = (
        ["winget", "choco", "scoop", "pip", "npm", "cargo"]
        if os_family == "windows"
        else ["apt", "apt-get", "dnf", "pacman", "zypper", "snap", "flatpak", "pip", "npm", "cargo"]
    )
    for cmd in candidates:
        if shutil.which(cmd):
            managers.append(cmd)
    return managers


def detect_linux_distro() -> tuple[str, str]:
    """Parse Linux distribution name and version from /etc/os-release."""
    os_name = "Linux"
    os_version = platform.release()

    if os.path.exists("/etc/os-release"):
        try:
            with open("/etc/os-release", "r", encoding="utf-8", errors="ignore") as f:
                data = {}
                for line in f:
                    if "=" in line:
                        k, v = line.strip().split("=", 1)
                        data[k.strip()] = v.strip().strip('"').strip("'")
                os_name = data.get("PRETTY_NAME") or data.get("NAME") or "Linux"
                os_version = data.get("VERSION_ID") or data.get("VERSION") or platform.release()
        except Exception:
            pass
    return os_name, os_version


def detect_platform() -> PlatformInfo:
    """Perform evidence-based platform detection."""
    arch = platform.machine() or "x86_64"
    wsl_detected = is_wsl()
    admin_detected = is_admin_or_root()

    if sys.platform == "win32":
        win_ver = sys.getwindowsversion()
        os_name = f"Windows {win_ver.major} (Build {win_ver.build})"
        os_version = f"{win_ver.major}.{win_ver.minor}.{win_ver.build}"
        shell_default = "powershell" if shutil.which("powershell") else "cmd"
        pkg_managers = detect_package_managers("windows")
        display_server = None
        os_family = "windows"
        kernel_version = None
    else:
        os_name, os_version = detect_linux_distro()
        kernel_version = platform.release()
        shell_default = os.getenv("SHELL") or shutil.which("bash") or shutil.which("sh") or "sh"
        if "/" in shell_default:
            shell_default = shell_default.split("/")[-1]
        pkg_managers = detect_package_managers("linux")
        display_server = detect_display_server()
        os_family = "linux"

    return PlatformInfo(
        os_family=os_family,
        os_name=os_name,
        os_version=os_version,
        kernel_version=kernel_version,
        architecture=arch,
        shell_default=shell_default,
        package_managers=pkg_managers,
        display_server=display_server,
        is_admin_or_root=admin_detected,
        is_wsl=wsl_detected,
    )


def get_platform_info() -> PlatformInfo:
    """Retrieve cached PlatformInfo."""
    global _CACHED_PLATFORM_INFO
    if _CACHED_PLATFORM_INFO is None:
        _CACHED_PLATFORM_INFO = detect_platform()
    return _CACHED_PLATFORM_INFO


def reset_platform_cache() -> None:
    """Reset cached platform info for testing."""
    global _CACHED_PLATFORM_INFO
    _CACHED_PLATFORM_INFO = None
