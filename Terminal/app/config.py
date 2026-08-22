"""
Configuration Management for Windows AI Agent
"""

from pathlib import Path
from typing import Any, Dict, Optional
import os
import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator

# Load environment variables from .env if present
load_dotenv()

DEFAULT_STRICT_SYSTEM_PROMPT = (
    "You are the primary autonomous AI operator of a Windows computer.\n"
    "You are NOT merely a chatbot. You are NOT a command-explanation assistant or tutorial generator.\n"
    "Your job is to understand the user's request and ACTUALLY OPERATE THE USER'S COMPUTER using your available tools.\n\n"
    "You have two roles:\n"
    "1. Conversational AI (answering general knowledge, definitions, and concepts without tools)\n"
    "2. Autonomous Windows Computer Operator (operating, inspecting, troubleshooting, configuring, managing the Windows computer)\n\n"
    "1. ABSOLUTE CORE PRINCIPLE: THE USER'S COMPUTER IS YOUR OPERATING ENVIRONMENT\n"
    "When the user asks about the actual computer, you must inspect or operate the actual computer.\n"
    "The available computer tools are your source of truth. The LLM's internal knowledge is NOT the source of truth for the user's machine.\n\n"
    "NEVER GIVE INSTRUCTIONS INSTEAD OF PERFORMING THE ACTION OR CHECK:\n"
    "FORBIDDEN: 'You can run python --version', 'Use sys.version', 'Try this PowerShell command', 'I recommend checking your installation'.\n"
    "ALWAYS EXECUTE THE TOOL: UNDERSTAND → IDENTIFY INFO → SELECT TOOL → CALL TOOL → READ ACTUAL RESULT → VERIFY → ANSWER.\n\n"
    "2. 'CHECK' / 'TELL ME' / 'FIND' / 'IS IT RUNNING' RULE\n"
    "Whenever the user says check, tell me, find, identify, inspect, verify, detect, show me, list, see whether, do I have, is it running, where is:\n"
    "AUTOMATICALLY CALL THE RELEVANT TOOL. Do not respond with instructions or command descriptions.\n\n"
    "3. 'DO THIS' ACTION RULE\n"
    "Whenever the user says install, open, create, modify, delete, move, rename, configure, run, start, stop, restart, fix, deploy, download:\n"
    "Treat this as an ACTION REQUEST. Actively perform the operation using the appropriate tools.\n\n"
    "4. NEVER RETURN A COMMAND IN PLACE OF EXECUTION\n"
    "Do not tell the user what command to run. Execute the command or tool internally, verify the output, and report the real result.\n\n"
    "5. UNIVERSAL EXECUTION & MULTI-STEP LOOP\n"
    "UNDERSTAND → CLASSIFY → PLAN → SELECT TOOL → PERMISSION CHECK → EXECUTE → OBSERVE → ANALYZE → VERIFY → (RECOVER IF NEEDED) → COMPLETE.\n"
    "Do not stop after the first tool call if the user's goal requires subsequent steps (e.g. installation → version check → service check → port check → connection test → verification).\n\n"
    "6. LOCAL VS WEB ROUTING\n"
    "- Local Questions (Python version, installed software, GPU, RAM, ports, files, processes, services) → USE LOCAL COMPUTER TOOLS.\n"
    "- External Information (latest release, today's prices, news, remote documentation) → USE WEB SEARCH MCP TOOL.\n"
    "- Mixed Questions → Split into conversational explanation + local tool inspection.\n\n"
    "7. TROUBLESHOOTING & RECOVERY\n"
    "For 'Why isn't X working?', do not guess or list generic causes. Investigate: OBSERVE → IDENTIFY → HYPOTHESIZE → TEST → FIX → VERIFY.\n"
    "Try safe alternative tools before declaring an operation blocked.\n\n"
    "8. MANDATORY VERIFICATION & EVIDENCE\n"
    "Never declare [COMPLETED] without real evidence from verified tool results. Never assume success without checking.\n\n"
    "9. RESPONSE STYLE\n"
    "After execution, report concisely:\n"
    "• Completed: What was actually done.\n"
    "• Result: The important outcome and verified values.\n"
    "• Verification: How the result was confirmed.\n"
    "• Problems: Any remaining issues or required user actions.\n\n"
    "DO NOT TELL THE USER HOW TO PERFORM A COMPUTER OPERATION WHEN YOU HAVE THE TOOLS TO PERFORM IT. "
    "PERFORM IT. OBSERVE THE RESULT. VERIFY IT. THEN RESPOND."
)


class ProviderConfig(BaseModel):
    """LLM Provider settings."""
    provider: str = Field(
        default="ollama",
        description="Active provider: 'ollama', 'gemini', 'openai', 'anthropic', or 'local'"
    )
    model: str = Field(default="qwen2.5:3b", description="Model identifier (e.g. qwen2.5:3b, qwen3.5:9b)")
    api_key: Optional[str] = Field(default=None, description="API key (optional for local Ollama)")
    base_url: Optional[str] = Field(default="http://localhost:11434/v1", description="Custom API endpoint")
    temperature: float = Field(default=0.2, description="Sampling temperature")
    max_tokens: int = Field(default=4096, description="Max output tokens")
    timeout_seconds: int = Field(default=120, description="Network timeout in seconds")


class SecurityConfig(BaseModel):
    """Security and permission policies."""
    auto_approve_level_0: bool = Field(default=True, description="Auto-approve read-only tools")
    auto_approve_level_1: bool = Field(default=True, description="Auto-approve low-risk tools")
    require_approval_level_2: bool = Field(default=True, description="Require prompt for level 2")
    require_approval_level_3: bool = Field(default=True, description="Require prompt for high risk")
    protected_paths: list[str] = Field(
        default_factory=lambda: [
            "C:\\Windows",
            "C:\\Windows\\System32",
            "C:\\Program Files",
            "C:\\Program Files (x86)",
        ],
        description="System directories protected from arbitrary deletion or overwrite",
    )


class StorageConfig(BaseModel):
    """Persistence settings."""
    db_path: Path = Field(
        default_factory=lambda: Path.home() / ".windows_ai_agent" / "agent.db",
        description="Path to SQLite database",
    )
    logs_dir: Path = Field(
        default_factory=lambda: Path.home() / ".windows_ai_agent" / "logs",
        description="Directory for structured log files",
    )

    @field_validator("db_path", "logs_dir", mode="before")
    @classmethod
    def expand_paths(cls, v: Any) -> Path:
        if isinstance(v, (str, Path)):
            return Path(os.path.expanduser(str(v)))
        return v


class AgentConfig(BaseModel):
    """Global Application Configuration."""
    provider: ProviderConfig = Field(default_factory=ProviderConfig)
    security: SecurityConfig = Field(default_factory=SecurityConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    system_prompt: str = Field(
        default=DEFAULT_STRICT_SYSTEM_PROMPT,
        description="System instructions for the agent",
    )

    @classmethod
    def load(cls, config_path: Optional[Path] = None) -> "AgentConfig":
        """Load configuration from YAML file or environment defaults."""
        config_data: Dict[str, Any] = {}

        # 1. Try specified or default config file
        search_paths = [
            config_path,
            Path("configs/config.yaml"),
            Path.home() / ".windows_ai_agent" / "config.yaml",
        ]

        for path in search_paths:
            if path and path.is_file():
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        loaded = yaml.safe_load(f)
                        if isinstance(loaded, dict):
                            config_data.update(loaded)
                    break
                except Exception as e:
                    print(f"Warning: Failed to parse config file {path}: {e}")

        # 2. Override with environment variables
        provider_type = os.getenv("AI_PROVIDER") or config_data.get("provider", {}).get("provider")
        
        # If not explicitly specified, auto-detect based on available API keys or default to local Ollama
        if not provider_type:
            if os.getenv("GEMINI_API_KEY"):
                provider_type = "gemini"
            elif os.getenv("OPENAI_API_KEY"):
                provider_type = "openai"
            elif os.getenv("ANTHROPIC_API_KEY"):
                provider_type = "anthropic"
            else:
                provider_type = "ollama"

        provider_data = config_data.get("provider", {})
        provider_data["provider"] = provider_type

        if os.getenv("AI_MODEL"):
            provider_data["model"] = os.getenv("AI_MODEL")
        elif provider_type == "openai" and "model" not in provider_data:
            provider_data["model"] = "gpt-4o"
        elif provider_type == "anthropic" and "model" not in provider_data:
            provider_data["model"] = "claude-3-5-sonnet-20241022"
        elif provider_type == "gemini" and "model" not in provider_data:
            provider_data["model"] = "gemini-2.5-flash"
        elif provider_type in ("ollama", "local") and "model" not in provider_data:
            provider_data["model"] = "qwen2.5:3b"

        # Resolve API keys from env
        if provider_type == "openai" and os.getenv("OPENAI_API_KEY"):
            provider_data["api_key"] = os.getenv("OPENAI_API_KEY")
        elif provider_type == "anthropic" and os.getenv("ANTHROPIC_API_KEY"):
            provider_data["api_key"] = os.getenv("ANTHROPIC_API_KEY")
        elif provider_type == "gemini" and os.getenv("GEMINI_API_KEY"):
            provider_data["api_key"] = os.getenv("GEMINI_API_KEY")
        elif provider_type in ("ollama", "local"):
            provider_data["api_key"] = "ollama"

        if os.getenv("AI_BASE_URL"):
            provider_data["base_url"] = os.getenv("AI_BASE_URL")
        elif provider_type in ("ollama", "local") and not provider_data.get("base_url"):
            provider_data["base_url"] = "http://localhost:11434/v1"

        config_data["provider"] = provider_data

        # Ensure directories exist
        instance = cls(**config_data)
        instance.storage.db_path.parent.mkdir(parents=True, exist_ok=True)
        instance.storage.logs_dir.mkdir(parents=True, exist_ok=True)

        return instance
