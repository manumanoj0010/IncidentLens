"""
Redaction service for IncidentLens.

Strips sensitive data (API keys, passwords, tokens, connection strings)
before sending any content to OpenAI or returning it in AI responses.
"""

import re

# Patterns to redact - each tuple is (pattern, replacement)
REDACTION_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # API keys (generic patterns)
    (re.compile(r"(?i)(api[_-]?key|apikey)[=: ]+['\"]?([a-zA-Z0-9_\-]{20,})['\"]?"), r"\1=***REDACTED***"),
    # Bearer tokens
    (re.compile(r"(?i)(bearer\s+)([a-zA-Z0-9_\-./+=]{20,})"), r"\1***REDACTED***"),
    # Authorization headers
    (re.compile(r"(?i)(authorization)[=: ]+['\"]?([^\s'\"]{20,})['\"]?"), r"\1=***REDACTED***"),
    # AWS keys
    (re.compile(r"(?i)(AKIA[0-9A-Z]{16})"), "***AWS_KEY_REDACTED***"),
    (re.compile(r"(?i)(aws_secret_access_key|aws_secret)[=: ]+['\"]?([a-zA-Z0-9/+=]{30,})['\"]?"), r"\1=***REDACTED***"),
    # Connection strings (postgres, mysql, mongodb, redis)
    (re.compile(r"(?i)((?:postgres|mysql|mongodb|redis)(?:ql)?://)[^\s@]+@"), r"\1***:***@"),
    # Generic password fields
    (re.compile(r"(?i)(password|passwd|pwd|secret)[=: ]+['\"]?([^\s'\"]{4,})['\"]?"), r"\1=***REDACTED***"),
    # JWT tokens (three base64 segments separated by dots)
    (re.compile(r"eyJ[a-zA-Z0-9_-]+\.eyJ[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+"), "***JWT_REDACTED***"),
    # SSH private keys
    (re.compile(r"-----BEGIN[A-Z ]*PRIVATE KEY-----[\s\S]*?-----END[A-Z ]*PRIVATE KEY-----"), "***PRIVATE_KEY_REDACTED***"),
    # GitHub tokens
    (re.compile(r"(?i)(ghp_[a-zA-Z0-9]{36}|github_pat_[a-zA-Z0-9_]{82})"), "***GITHUB_TOKEN_REDACTED***"),
    # Slack tokens
    (re.compile(r"xox[bporas]-[a-zA-Z0-9-]+"), "***SLACK_TOKEN_REDACTED***"),
    # Generic tokens
    (re.compile(r"(?i)(token|access_token|refresh_token)[=: ]+['\"]?([a-zA-Z0-9_\-./+=]{20,})['\"]?"), r"\1=***REDACTED***"),
]


def redact(text: str) -> str:
    """Remove sensitive data from text before sending to LLM."""
    result = text
    for pattern, replacement in REDACTION_PATTERNS:
        result = pattern.sub(replacement, result)
    return result


def redact_events(events: list[dict]) -> list[dict]:
    """Redact sensitive data from a list of event dicts."""
    return [
        {**ev, "message": redact(ev.get("message", ""))}
        for ev in events
    ]


def redact_chunks(chunks: list[dict]) -> list[dict]:
    """Redact sensitive data from a list of chunk dicts."""
    return [
        {**ch, "content": redact(ch.get("content", ""))}
        for ch in chunks
    ]
