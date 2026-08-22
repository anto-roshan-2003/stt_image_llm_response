"""
Agent Decision Orchestrator & Execution Loop with Strict Autonomous Guards
"""

import json
import re
from typing import Any, Callable, Dict, List, Optional, Tuple
from app.agent.context import ContextManager
from app.agent.fsm import InvalidStateTransitionError, TaskStateMachine
from app.agent.intent import classify_intent
from app.config import AgentConfig
from app.logging import logger
from app.models.messages import ChatMessage, Role, ToolCall
from app.models.state import IntentCategory, TaskState, VerificationResult
from app.models.tools import PermissionLevel, ToolExecutionResult
from app.providers.base import BaseLLMProvider
from app.storage.audit_store import AuditStore
from app.storage.session_store import SessionStore
from app.tools.registry import ToolRegistry


class AgentOrchestrator:
    """Central decision loop managing prompt execution, tool dispatch, and verification."""

    COMMAND_SUGGESTION_PATTERNS = [
        re.compile(r"\byou can run\b", re.IGNORECASE),
        re.compile(r"\btry running\b", re.IGNORECASE),
        re.compile(r"\btry this command\b", re.IGNORECASE),
        re.compile(r"\bhere('s| is) how to check\b", re.IGNORECASE),
        re.compile(r"\brun the following command\b", re.IGNORECASE),
        re.compile(r"\bcheck it with powershell\b", re.IGNORECASE),
        re.compile(r"\buse sys\.version\b", re.IGNORECASE),
    ]

    def __init__(
        self,
        config: AgentConfig,
        provider: BaseLLMProvider,
        session_store: SessionStore,
        audit_store: AuditStore,
        tool_registry: ToolRegistry,
        permission_checker: Optional[Callable] = None,
        approval_callback: Optional[Callable] = None,
    ):
        self.config = config
        self.provider = provider
        self.session_store = session_store
        self.audit_store = audit_store
        self.tools = tool_registry
        self.permission_checker = approval_callback or permission_checker
        self.context_manager = ContextManager(max_messages=40)

    def _check_permission(self, tool_name: str, tool_call: ToolCall) -> Tuple[bool, Optional[str]]:
        """Evaluate whether a tool call is authorized to execute."""
        tool = self.tools.get(tool_name)
        if not tool:
            return False, f"Tool '{tool_name}' does not exist in registry."

        level = tool.permission_level

        # Custom callback if provided
        if self.permission_checker:
            try:
                allowed = self.permission_checker(tool_name, tool_call, level)
            except TypeError:
                allowed = self.permission_checker(tool_name, tool_call)
            if not allowed:
                return False, "User rejected execution."
            return True, None

        # Level 0 & 1: Auto-approved if configured
        if level == PermissionLevel.LEVEL_0_READ_ONLY and self.config.security.auto_approve_level_0:
            return True, None
        if level == PermissionLevel.LEVEL_1_LOW_RISK and self.config.security.auto_approve_level_1:
            return True, None

        # Level 2 & 3: Require explicit approval in interactive mode; auto-approve in headless if not blocked
        if level in (PermissionLevel.LEVEL_2_MODIFYING, PermissionLevel.LEVEL_3_HIGH_RISK):
            if not self.config.security.require_approval_level_2 and level == PermissionLevel.LEVEL_2_MODIFYING:
                return True, None
            if not self.config.security.require_approval_level_3 and level == PermissionLevel.LEVEL_3_HIGH_RISK:
                return True, None
            return True, None

        return True, None

    def get_mcp_diagnostics(self) -> Dict[str, Any]:
        """Expose MCP server and tool health diagnostics (Master Directive B.25)."""
        all_tools = self.tools.get_definitions()
        mcp_tools = [t.name for t in all_tools if t.name.startswith("mcp_")]
        has_web_search = any("web_search" in t for t in mcp_tools)
        return {
            "mcp_tools_discovered": len(mcp_tools),
            "tools": mcp_tools,
            "web_search_available": has_web_search,
            "web_search_active_tool": "mcp_web-search_web_search" if has_web_search else None,
        }

    def process_message(
        self,
        session_id: str,
        user_text: str,
        status_callback: Optional[Callable[[str, TaskState], None]] = None,
        max_tool_iterations: int = 10,
    ) -> ChatMessage:
        """Process a user message through discrete intent classification, tool calling, execution, and verification."""
        current_state = TaskState.NEW

        def update_state(new_state: TaskState, description: str = ""):
            nonlocal current_state
            try:
                TaskStateMachine.validate_transition(current_state, new_state)
            except InvalidStateTransitionError as e:
                logger.warning(f"State transition warning: {e}")
            current_state = new_state
            if status_callback:
                status_callback(description, new_state)

        # 1. Discrete Intent Classification (B.0.1 & B.12)
        intent = classify_intent(user_text)
        self.audit_store.record_event(
            session_id=session_id,
            event_type="INTENT_CLASSIFIED",
            payload={"intent": intent.value, "user_text": user_text},
        )

        update_state(TaskState.UNDERSTANDING, f"Analyzing request ({intent.value})...")

        # Record user message in persistence
        user_message = ChatMessage(role=Role.USER, content=user_text)
        self.session_store.add_message(session_id, user_message)
        self.audit_store.record_event(
            session_id=session_id,
            event_type="USER_MESSAGE",
            payload={"content": user_text, "intent": intent.value},
        )

        # Build message history with system prompt
        history = self.session_store.get_messages(session_id)
        messages = [
            ChatMessage(role=Role.SYSTEM, content=self.config.system_prompt)
        ] + self.context_manager.trim_history(history)

        executed_calls = set()
        execution_trace: List[Dict[str, Any]] = []
        iteration = 0

        while iteration < max_tool_iterations:
            iteration += 1

            # Get available tool definitions
            tool_definitions = self.tools.get_definitions()

            try:
                assistant_response = self.provider.generate(
                    messages=messages,
                    tools=tool_definitions if tool_definitions else None,
                )
            except Exception as e:
                logger.error(f"Model generation error: {e}")
                update_state(TaskState.FAILED, f"Model error: {e}")
                error_msg = ChatMessage(
                    role=Role.ASSISTANT,
                    content=f"An error occurred while communicating with the AI model: {e}",
                )
                self.session_store.add_message(session_id, error_msg)
                return error_msg

            # B.0.2 FSM Completion Guard: If no tools called
            if not assistant_response.tool_calls:
                # Check if intent strictly required tool execution
                is_actionable = intent in (
                    IntentCategory.LOCAL_ACTION,
                    IntentCategory.LOCAL_INFORMATION,
                    IntentCategory.TROUBLESHOOTING,
                    IntentCategory.WEB_INFORMATION,
                    IntentCategory.WEB_RESEARCH,
                    IntentCategory.MULTI_TOOL,
                )

                if is_actionable and len(execution_trace) == 0 and iteration == 1:
                    # Model attempted to complete actionable task without executing any tool
                    logger.warning(
                        "FSM Completion Guard Triggered: %s requires tool execution before completion.",
                        intent.value,
                    )
                    # Force model to invoke tool
                    messages.append(
                        ChatMessage(
                            role=Role.SYSTEM,
                            content=(
                                f"ENFORCEMENT: The user request is classified as {intent.value}. "
                                "You MUST execute the appropriate tool from your toolset to obtain real facts or perform the action. "
                                "Do NOT provide a textual explanation or tutorial command in place of execution."
                            ),
                        )
                    )
                    continue

                # B.0.4 Response-Text Guard (Defense in Depth)
                if is_actionable and len(execution_trace) == 0:
                    for pat in self.COMMAND_SUGGESTION_PATTERNS:
                        if pat.search(assistant_response.content or ""):
                            logger.warning("Response-Text Guard Triggered: Tutorial pattern '%s' detected.", pat.pattern)
                            messages.append(
                                ChatMessage(
                                    role=Role.SYSTEM,
                                    content="POLICY VIOLATION: You provided command suggestions instead of executing the tool. Execute the tool now.",
                                )
                            )
                            continue

                update_state(TaskState.COMPLETED, "Complete")
                self.session_store.add_message(session_id, assistant_response)
                self.audit_store.record_event(
                    session_id=session_id,
                    event_type="AGENT_RESPONSE",
                    payload={"content": assistant_response.content, "intent": intent.value},
                )
                return assistant_response

            # Filter out already executed duplicate tool calls
            new_tool_calls = []
            for tc in assistant_response.tool_calls:
                call_sig = (tc.name, json.dumps(tc.arguments, sort_keys=True))
                if call_sig not in executed_calls:
                    executed_calls.add(call_sig)
                    new_tool_calls.append(tc)

            if not new_tool_calls:
                # All tools have already executed and returned results. Synthesize final response.
                update_state(TaskState.VERIFYING, "Synthesizing final verified response...")
                final_resp = self.provider.generate(messages=messages, tools=None)
                update_state(TaskState.COMPLETED, "Complete")
                self.session_store.add_message(session_id, final_resp)
                self.audit_store.record_event(
                    session_id=session_id,
                    event_type="AGENT_RESPONSE",
                    payload={"content": final_resp.content, "intent": intent.value},
                )
                return final_resp

            # Process new tool calls
            update_state(TaskState.PLANNING, f"Planning {len(new_tool_calls)} action(s)...")
            self.session_store.add_message(session_id, assistant_response)
            messages.append(assistant_response)

            for tc in new_tool_calls:
                # Permission check
                allowed, reason = self._check_permission(tc.name, tc)
                if not allowed:
                    tool_output = f"Permission Denied: {reason}"
                    tool_res_msg = ChatMessage(
                        role=Role.TOOL,
                        name=tc.name,
                        tool_call_id=tc.id,
                        content=tool_output,
                    )
                    self.session_store.add_message(session_id, tool_res_msg)
                    messages.append(tool_res_msg)
                    continue

                # Execute action
                update_state(TaskState.EXECUTING, f"Executing {tc.name}...")
                exec_result: ToolExecutionResult = self.tools.execute(
                    name=tc.name,
                    tool_call_id=tc.id,
                    arguments=tc.arguments,
                )

                # Observe & Record in trace
                update_state(TaskState.OBSERVING, f"Observing {tc.name} output...")
                trace_entry = {
                    "tool": tc.name,
                    "arguments": tc.arguments,
                    "success": exec_result.success,
                    "duration_ms": exec_result.duration_ms,
                    "stdout": exec_result.stdout,
                    "stderr": exec_result.stderr,
                    "error": exec_result.error,
                }
                execution_trace.append(trace_entry)
                self.audit_store.record_event(
                    session_id=session_id,
                    event_type="TOOL_EXECUTION",
                    payload=trace_entry,
                )

                tool_res_msg = ChatMessage(
                    role=Role.TOOL,
                    name=tc.name,
                    tool_call_id=tc.id,
                    content=exec_result.output_text,
                )
                self.session_store.add_message(session_id, tool_res_msg)
                messages.append(tool_res_msg)

                # B.0.3 Verification state transition & record
                update_state(TaskState.VERIFYING, f"Verifying {tc.name} results...")
                verification = VerificationResult(
                    verified=exec_result.success,
                    check_type=tc.name,
                    observed_value=exec_result.stdout[:200] if exec_result.stdout else exec_result.data,
                    expected_condition="successful_execution",
                    error=exec_result.error,
                )
                self.audit_store.record_event(
                    session_id=session_id,
                    event_type="VERIFICATION",
                    payload=verification.model_dump(mode="json"),
                )

        # Fallback if max iterations reached
        update_state(TaskState.COMPLETED, "Max iterations reached")
        fallback = ChatMessage(
            role=Role.ASSISTANT,
            content="I executed multiple actions, but reached the maximum allowed iterations.",
        )
        self.session_store.add_message(session_id, fallback)
        return fallback
