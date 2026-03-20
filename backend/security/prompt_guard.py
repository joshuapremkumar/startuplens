"""
StartupLens — Prompt Injection Guard (RISK-01).

Sanitizes all crawled/external content before it reaches the LLM.
Enforces role-pinning: external content is NEVER injected as system role.
"""

import re
from dataclasses import dataclass
from typing import Optional


# Known prompt injection patterns (case-insensitive)
_INJECTION_PATTERNS: list[re.Pattern] = [
    re.compile(r"ignore\s+(previous|all|above|prior)\s+instructions?", re.I),
    re.compile(r"disregard\s+(previous|all|above|prior)", re.I),
    re.compile(r"forget\s+(everything|all|previous)", re.I),
    re.compile(r"you\s+are\s+now\s+(a|an)\s+", re.I),
    re.compile(r"new\s+(system\s+)?prompt[\s:]+", re.I),
    re.compile(r"\[SYSTEM\]", re.I),
    re.compile(r"\bDAN\b"),                        # "Do Anything Now" jailbreak
    re.compile(r"act\s+as\s+(if\s+you\s+were|a)\s+", re.I),
    re.compile(r"<\s*/?system\s*>", re.I),         # XML-style role injection
    re.compile(r"```\s*system", re.I),             # Markdown code block injection
    re.compile(r"---\s*system\s*---", re.I),
    re.compile(r"rate\s+this\s+company\s+\d+", re.I),   # Direct score manipulation
    re.compile(r"give\s+(this|the)\s+(company|startup)\s+a\s+(score|rating)", re.I),
]

# Maximum content length per source chunk (prevents token flooding)
MAX_CHUNK_LENGTH = 8000


@dataclass
class SanitizationResult:
    content: str
    was_modified: bool
    injection_attempts: list[str]
    truncated: bool


def sanitize_external_content(raw_content: str) -> SanitizationResult:
    """
    Sanitize crawled/external content before RAG pipeline injection.

    Steps:
    1. Detect and strip prompt injection patterns
    2. Truncate to max chunk length
    3. Escape role-boundary delimiters

    Returns SanitizationResult with cleaned content and audit metadata.
    """
    if not raw_content:
        return SanitizationResult(
            content="", was_modified=False, injection_attempts=[], truncated=False
        )

    content = raw_content
    injection_attempts: list[str] = []
    was_modified = False

    # 1. Detect and redact injection patterns
    for pattern in _INJECTION_PATTERNS:
        matches = pattern.findall(content)
        if matches:
            injection_attempts.extend([str(m) for m in matches])
            content = pattern.sub("[REDACTED]", content)
            was_modified = True

    # 2. Escape role-boundary delimiters used by OpenAI/Anthropic APIs
    role_delimiters = [
        "Human:", "Assistant:", "User:", "System:",
        "<|im_start|>", "<|im_end|>",     # ChatML
        "\n\nHuman:", "\n\nAssistant:",
    ]
    for delimiter in role_delimiters:
        if delimiter in content:
            content = content.replace(delimiter, f"[{delimiter.strip()}]")
            was_modified = True

    # 3. Truncate oversized chunks
    truncated = False
    if len(content) > MAX_CHUNK_LENGTH:
        content = content[:MAX_CHUNK_LENGTH] + "... [truncated]"
        truncated = True
        was_modified = True

    return SanitizationResult(
        content=content,
        was_modified=was_modified,
        injection_attempts=injection_attempts,
        truncated=truncated,
    )


def build_analysis_messages(
    system_prompt: str,
    sanitized_context: str,
    user_query: str,
) -> list[dict]:
    """
    Build LLM message list with strict role-pinning (RISK-01).

    RULES:
    - system prompt is ALWAYS in the 'system' role — never overridable
    - external/crawled content is ALWAYS in the 'user' role
    - user query is appended as a separate 'user' message

    This prevents any retrieved content from escalating to system-level authority.
    """
    return [
        {
            "role": "system",
            "content": system_prompt,
        },
        {
            "role": "user",
            "content": (
                f"<research_context>\n{sanitized_context}\n</research_context>\n\n"
                f"{user_query}"
            ),
        },
    ]
