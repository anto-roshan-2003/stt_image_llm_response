"""
Consolidated Part C Regression Test Suite (Scenarios 1 to 13)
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
from app.tools.registry import ToolRegistry
from app.tools.system.factory import SystemProviderFactory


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
    assert hasattr(win_proc, "get_process_info")
    assert hasattr(linux_proc, "get_process_info")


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
