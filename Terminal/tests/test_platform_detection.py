"""
Tests for Platform Detection Layer and Capability Matrix (Part A.1 & A.7)
"""

import os
from unittest.mock import mock_open, patch
import pytest
from app.models.state import PlatformInfo
from app.platform.capabilities import CapabilityStatus, get_capability_matrix
from app.platform.detect import (
    detect_display_server,
    detect_linux_distro,
    detect_package_managers,
    detect_platform,
    get_platform_info,
    is_wsl,
    reset_platform_cache,
)


def test_platform_info_cached():
    reset_platform_cache()
    info1 = get_platform_info()
    info2 = get_platform_info()
    assert info1 is info2
    assert info1.os_family in ("windows", "linux")
    assert info1.architecture != ""


def test_detect_package_managers():
    mgrs_win = detect_package_managers("windows")
    assert isinstance(mgrs_win, list)

    mgrs_linux = detect_package_managers("linux")
    assert isinstance(mgrs_linux, list)


def test_detect_linux_distro_parsing():
    sample_os_release = """
NAME="Ubuntu"
VERSION="24.04 LTS (Noble Numbat)"
ID=ubuntu
VERSION_ID="24.04"
PRETTY_NAME="Ubuntu 24.04 LTS"
"""
    with patch("os.path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=sample_os_release)):
            name, ver = detect_linux_distro()
            assert name == "Ubuntu 24.04 LTS"
            assert ver == "24.04"


def test_is_wsl_detection():
    with patch("sys.platform", "linux"):
        with patch("os.path.exists", return_value=True):
            with patch("builtins.open", mock_open(read_data="Linux version 5.15.153.1-microsoft-standard-WSL2")):
                assert is_wsl() is True

        with patch("os.path.exists", return_value=True):
            with patch("builtins.open", mock_open(read_data="Linux version 6.8.0-generic")):
                assert is_wsl() is False


def test_detect_display_server():
    with patch("sys.platform", "linux"):
        with patch.dict(os.environ, {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-0"}, clear=True):
            assert detect_display_server() == "wayland"

        with patch.dict(os.environ, {"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0"}, clear=True):
            assert detect_display_server() == "x11"

        with patch.dict(os.environ, {}, clear=True):
            assert detect_display_server() == "none"


def test_capability_matrix_wayland_degradation():
    wayland_platform = PlatformInfo(
        os_family="linux",
        os_name="Ubuntu 24.04",
        os_version="24.04",
        architecture="x86_64",
        shell_default="bash",
        package_managers=["apt"],
        display_server="wayland",
        is_admin_or_root=False,
        is_wsl=False,
    )
    matrix = get_capability_matrix(wayland_platform)
    assert matrix["system_inspection"].status == CapabilityStatus.AVAILABLE
    assert matrix["gui_screen_capture"].status == CapabilityStatus.DEGRADED
    assert "Wayland" in matrix["gui_screen_capture"].reason
    assert matrix["window_management"].status == CapabilityStatus.DEGRADED


def test_capability_matrix_windows():
    win_platform = PlatformInfo(
        os_family="windows",
        os_name="Windows 11",
        os_version="10.0.26200",
        architecture="AMD64",
        shell_default="powershell",
        package_managers=["winget", "pip"],
        display_server=None,
        is_admin_or_root=True,
        is_wsl=False,
    )
    matrix = get_capability_matrix(win_platform)
    assert matrix["system_inspection"].status == CapabilityStatus.AVAILABLE
    assert matrix["gui_screen_capture"].status == CapabilityStatus.AVAILABLE
    assert matrix["service_management"].status == CapabilityStatus.AVAILABLE
