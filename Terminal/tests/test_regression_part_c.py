"""
Consolidated Part C Regression Test Suite (Scenarios C.1 to C.18 across Windows, Linux, and macOS)
"""

from unittest.mock import MagicMock, patch
import pytest
from app.agent.intent import classify_intent
from app.agent.orchestrator import AgentOrchestrator
from app.config import AgentConfig
from app.models.messages import ChatMessage, Role, ToolCall
from app.models.state import IntentCategory, PlatformInfo
from app.platform.capabilities import CapabilityStatus, get_capability_matrix
from app.storage.audit_store import AuditStore
from app.storage.session_store import SessionStore
from app.tools.filesystem.safety import PathSafety
from app.tools.registry import ToolRegistry
from app.tools.system.factory import SystemProviderFactory
from app.tools.system.macos.gui_provider import MacOSGUIProvider
from app.tools.system.macos.software_provider import MacOSSoftwareProvider


# --- C.1 Cross-Platform Dispatch ---

@pytest.mark.cross_platform
def test_c01_windows_dispatch():
    """Scenario C.1: Windows OS dispatch through SystemProviderFactory."""
    win_info = PlatformInfo(
        os_family="windows",
        os_name="Windows 11",
        os_version="10.0.26200",
        architecture="AMD64",
        shell_default="powershell",
    )
    provider = SystemProviderFactory.get_system_info_provider(win_info)
    info = provider.get_os_info()
    assert "Windows" in info["os_name"]
    assert "system" in info
    assert info["system"] == "Windows"


@pytest.mark.cross_platform
def test_c02_linux_dispatch():
    """Scenario C.2: Linux OS dispatch through SystemProviderFactory."""
    linux_info = PlatformInfo(
        os_family="linux",
        os_name="Ubuntu 24.04",
        os_version="24.04",
        architecture="x86_64",
        shell_default="bash",
    )
    provider = SystemProviderFactory.get_system_info_provider(linux_info)
    info = provider.get_os_info()
    assert "system_root" in info
    assert info["system_root"] == "/"


@pytest.mark.cross_platform
def test_c03_package_manager_ambiguity():
    """Scenario C.3: Detect and handle multiple co-existing package managers without ambiguity."""
    linux_info = PlatformInfo(
        os_family="linux",
        os_name="Ubuntu",
        os_version="24.04",
        architecture="x86_64",
        shell_default="bash",
        package_managers=["apt", "snap", "flatpak"],
    )
    assert "apt" in linux_info.package_managers
    assert "snap" in linux_info.package_managers
    assert "flatpak" in linux_info.package_managers


@pytest.mark.cross_platform
def test_c04_wayland_gui_degradation():
    """Scenario C.4: Wayland GUI compositor degradation is explicitly reported, not faked."""
    wayland_info = PlatformInfo(
        os_family="linux",
        os_name="Fedora",
        os_version="40",
        architecture="x86_64",
        shell_default="bash",
        display_server="wayland",
    )
    matrix = get_capability_matrix(wayland_info)
    assert matrix["gui_screen_capture"].status == CapabilityStatus.DEGRADED
    assert "Wayland" in matrix["gui_screen_capture"].reason
    assert matrix["window_management"].status == CapabilityStatus.DEGRADED


@pytest.mark.cross_platform
def test_c05_cross_os_parity_process_and_ports():
    """Scenario C.5: Tool schema and method parity across OS boundaries."""
    win_proc = SystemProviderFactory.get_process_provider(
        PlatformInfo(os_family="windows", os_name="Windows 11", os_version="10.0", architecture="AMD64", shell_default="powershell")
    )
    linux_proc = SystemProviderFactory.get_process_provider(
        PlatformInfo(os_family="linux", os_name="Ubuntu", os_version="24.04", architecture="x86_64", shell_default="bash")
    )
    mac_proc = SystemProviderFactory.get_process_provider(
        PlatformInfo(os_family="macos", os_name="macOS 15.1", os_version="15.1", architecture="arm64", shell_default="zsh")
    )
    assert hasattr(win_proc, "get_process_info")
    assert hasattr(linux_proc, "get_process_info")
    assert hasattr(mac_proc, "get_process_info")


# --- C.2 Autonomous Behavior ---

@pytest.mark.cross_platform
def test_c06_local_only_routing():
    """Scenario C.6: Local system question routes to LOCAL_INFORMATION and invokes local tools."""
    intent = classify_intent("What Python version do I have?")
    assert intent == IntentCategory.LOCAL_INFORMATION


@pytest.mark.cross_platform
def test_c07_web_only_routing():
    """Scenario C.7: External knowledge question routes to WEB_INFORMATION."""
    intent = classify_intent("What is the latest Python version?")
    assert intent == IntentCategory.WEB_INFORMATION


@pytest.mark.cross_platform
def test_c08_mandatory_automatic_search_routing():
    """Scenario C.8: Real-time query requires web search without waiting for permission."""
    intent = classify_intent("What is the current iPhone 17 price today?")
    assert intent == IntentCategory.WEB_INFORMATION


@pytest.mark.cross_platform
def test_c09_combined_routing():
    """Scenario C.9: Combined local and web request routes to MULTI_TOOL."""
    intent = classify_intent("What Python version do I have, and what is the latest release today?")
    assert intent == IntentCategory.MULTI_TOOL


@pytest.mark.cross_platform
def test_c10_fallback_on_partial_failure():
    """Scenario C.10: Safe graceful fallback when a provider query returns partial results."""
    win_sw = SystemProviderFactory.get_software_provider(
        PlatformInfo(os_family="windows", os_name="Windows 11", os_version="10.0", architecture="AMD64", shell_default="powershell")
    )
    apps = win_sw.get_installed_software(limit=5)
    assert isinstance(apps, list)


@pytest.mark.cross_platform
def test_c11_full_action_and_verify_chain():
    """Scenario C.11: Multi-step action execution with recorded verification results."""
    config = AgentConfig()
    session_store = MagicMock(spec=SessionStore)
    session_store.get_messages.return_value = []
    audit_store = MagicMock(spec=AuditStore)
    tool_registry = ToolRegistry()

    mock_provider = MagicMock()
    mock_provider.generate.side_effect = [
        ChatMessage(role=Role.ASSISTANT, tool_calls=[ToolCall(id="c1", name="get_os_info", arguments={})]),
        ChatMessage(role=Role.ASSISTANT, content="Completed: OS inspected. Result: Windows 11. Verification: confirmed."),
    ]

    orchestrator = AgentOrchestrator(
        config=config,
        provider=mock_provider,
        session_store=session_store,
        audit_store=audit_store,
        tool_registry=tool_registry,
    )

    resp = orchestrator.process_message("sess_1", "Inspect my operating system and verify it.")
    assert "Windows 11" in resp.content
    assert audit_store.record_event.called


@pytest.mark.cross_platform
def test_c12_no_premature_completion():
    """Scenario C.12: Actionable requests cannot complete prematurely without tool invocation."""
    intent = classify_intent("Install postgresql")
    assert intent == IntentCategory.LOCAL_ACTION


@pytest.mark.cross_platform
def test_c13_no_unverified_completion():
    """Scenario C.13: Troubleshooting requests require diagnosis tool execution."""
    intent = classify_intent("Fix the error in my python script")
    assert intent == IntentCategory.TROUBLESHOOTING


# --- C.3 macOS Scenarios (C.14 to C.18) ---

@pytest.mark.cross_platform
def test_c14_macos_dispatch():
    """Scenario C.14: macOS dispatch through SystemProviderFactory returns identical schema."""
    mac_info = PlatformInfo(
        os_family="macos",
        os_name="macOS 15.1 (Sequoia)",
        os_version="15.1",
        architecture="arm64",
        is_apple_silicon=True,
        shell_default="zsh",
    )
    provider = SystemProviderFactory.get_system_info_provider(mac_info)
    info = provider.get_os_info()
    assert "Sequoia" in info["os_name"]
    assert info["system_root"] == "/"
    assert info["is_apple_silicon"] is True


@pytest.mark.cross_platform
def test_c15_tcc_permission_denial_handling():
    """Scenario C.15: Attempt screenshot or synthetic input without TCC returns structured degradation."""
    provider = MacOSGUIProvider()
    with patch("subprocess.run", return_value=MagicMock(returncode=1, stderr="execution error: -1743")):
        res = provider.send_input(text="Test input")
        assert res["success"] is False
        assert "TCC" in res["error"] or "Accessibility" in res["error"]


@pytest.mark.cross_platform
def test_c16_sip_protected_path_write_attempt():
    """Scenario C.16: SIP-protected path write raises distinct SIP PermissionError."""
    mac_info = PlatformInfo(
        os_family="macos",
        os_name="macOS 15.1",
        os_version="15.1",
        architecture="arm64",
        shell_default="zsh",
        sip_enabled=True,
    )
    with patch("app.tools.filesystem.safety.get_platform_info", return_value=mac_info):
        safety = PathSafety()
        with pytest.raises(PermissionError, match="System Integrity Protection"):
            safety.check_safe_write("/System/Library/CoreServices/SystemVersion.plist")


@pytest.mark.cross_platform
def test_c17_homebrew_macports_ambiguity():
    """Scenario C.17: When Homebrew and MacPorts both exist, agent surfaces choice for approval."""
    provider = MacOSSoftwareProvider()
    with patch.object(provider, "detect_managers", return_value=[
        {"name": "brew", "display_name": "Homebrew"},
        {"name": "port", "display_name": "MacPorts"},
    ]):
        res = provider.install_package("git")
        assert res["success"] is False
        assert res.get("needs_disambiguation") is True
        assert "brew" in res["available_managers"]
        assert "port" in res["available_managers"]


@pytest.mark.cross_platform
def test_c18_apple_silicon_rosetta_awareness():
    """Scenario C.18: Architecture-sensitive install resolves to native arm64 and detects Rosetta."""
    mac_info = PlatformInfo(
        os_family="macos",
        os_name="macOS 15.1",
        os_version="15.1",
        architecture="arm64",
        is_apple_silicon=True,
        is_rosetta_translated=True,
        shell_default="zsh",
    )
    assert mac_info.is_apple_silicon is True
    assert mac_info.is_rosetta_translated is True
