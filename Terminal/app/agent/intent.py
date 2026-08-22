"""
Discrete Intent Classification Engine (Master Directive B.0.1 & B.12)
"""

import re
from typing import List, Tuple
from app.models.state import IntentCategory


class IntentClassifier:
    """Classifies user requests into actionable/informational/chat taxonomy."""

    # Keywords signaling web information & real-time search
    WEB_SIGNALS = [
        "today", "latest", "current", "recent", "newest", "price", "news",
        "release", "availability", "online", "search web", "look up online",
        "compare with latest", "newest version of", "market price",
    ]

    # Keywords signaling local computer information
    LOCAL_INFO_SIGNALS = [
        "my python", "my os", "my computer", "my laptop", "my ram", "my cpu",
        "my gpu", "my disk", "my storage", "my ip", "my network", "my environment",
        "my path", "my installed", "installed software", "what software do i have",
        "what python version am i using", "what python version do i have",
        "what gpu do i have", "how much ram", "what port is", "which process",
        "is docker running", "is notepad running", "do i have", "am i using",
        "what is my", "check my", "tell me my", "list my", "show my",
        "git status", "git log", "git diff",
    ]

    # Action verbs targeting computer operations
    ACTION_VERBS = [
        "install", "open", "launch", "close", "kill", "terminate", "create",
        "write", "edit", "modify", "delete", "remove", "rename", "move",
        "copy", "clean", "cleanup", "configure", "run", "start", "stop",
        "restart", "fix", "deploy", "build", "format", "wipe", "focus",
        "click", "type", "press", "scroll", "applescript", "screenshot",
    ]

    # Troubleshooting queries
    TROUBLESHOOT_SIGNALS = [
        "why is", "why isn't", "why cannot", "why does not", "not working",
        "failed to", "failing", "error on", "troubleshoot", "diagnose",
        "fix the error", "resolve issue", "crash", "hung",
    ]

    @classmethod
    def classify(cls, message: str) -> IntentCategory:
        """Classify a user message into a discrete IntentCategory."""
        text = message.strip().lower()
        if not text:
            return IntentCategory.NORMAL_CHAT

        has_web = any(sig in text for sig in cls.WEB_SIGNALS)
        has_local_info = any(sig in text for sig in cls.LOCAL_INFO_SIGNALS) or any(
            text.startswith(v) for v in ("check ", "inspect ", "find ", "detect ", "verify ", "list ")
        )
        has_action = any(re.search(rf"\b{verb}\b", text) for verb in cls.ACTION_VERBS)
        has_troubleshoot = any(sig in text for sig in cls.TROUBLESHOOT_SIGNALS)

        # 1. Multi-tool combination (e.g. local inspection + web comparison)
        if (has_local_info or has_action) and has_web:
            return IntentCategory.MULTI_TOOL

        # 2. Troubleshooting
        if has_troubleshoot:
            return IntentCategory.TROUBLESHOOTING

        # 3. Web research vs Web info
        if has_web:
            if any(w in text for w in ("research", "guide", "best practices", "deep dive", "documentation on")):
                return IntentCategory.WEB_RESEARCH
            return IntentCategory.WEB_INFORMATION

        # 4. Local Action vs Local Information
        if has_action:
            return IntentCategory.LOCAL_ACTION

        if has_local_info:
            return IntentCategory.LOCAL_INFORMATION

        # 5. Normal Chat (greetings, general concept explanations)
        # E.g. "hello", "what is docker", "explain operating systems"
        if text in ("hello", "hi", "hey", "help", "who are you"):
            return IntentCategory.NORMAL_CHAT

        if text.startswith("what is ") or text.startswith("explain ") or text.startswith("tell me about "):
            if not any(k in text for k in ("my", "this computer", "local", "pc", "laptop")):
                return IntentCategory.NORMAL_CHAT

        return IntentCategory.NORMAL_CHAT


def classify_intent(user_message: str) -> IntentCategory:
    """Public helper function for discrete intent classification."""
    return IntentClassifier.classify(user_message)
